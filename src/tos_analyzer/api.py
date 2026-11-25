"""FastAPI wrapper exposing POST /analyze.

Run:  uvicorn tos_analyzer.api:app --reload
Docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging

import anthropic
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError

from .extract import analyze_document
from .models import ToSRiskReport

logger = logging.getLogger(__name__)

app = FastAPI(
    title="ToS Risk Analyzer",
    version="0.1.0",
    description=(
        "Schema-guaranteed risk extraction from Terms-of-Service text, with a "
        "grounding check that rejects quotes not found in the source document.\n\n"
        "**Not legal advice.**"
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Guardrails: reject junk before spending a model call on it.
MIN_CHARS = 200
MAX_CHARS = 100_000


class AnalyzeRequest(BaseModel):
    """The API contract for input. FastAPI validates this before our code runs."""

    text: str = Field(
        min_length=MIN_CHARS,
        max_length=MAX_CHARS,
        description="Raw text of a Terms-of-Service or privacy policy.",
    )
    max_retries: int = Field(
        default=2, ge=0, le=3,
        description="How many times to re-prompt when quotes fail the grounding check.",
    )


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness probe. Does not call the model."""
    return {"status": "ok"}


@app.post(
    "/analyze",
    response_model=ToSRiskReport,
    tags=["analysis"],
    summary="Analyze a ToS document for risky clauses",
)
def analyze(req: AnalyzeRequest) -> ToSRiskReport:
    try:
        return analyze_document(req.text, max_retries=req.max_retries)

    except anthropic.RateLimitError as e:
        # Upstream is throttling us. 503 + Retry-After tells the client to back off.
        logger.warning("rate limited by upstream: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Upstream rate limit reached. Please retry shortly.",
            headers={"Retry-After": "10"},
        ) from e

    except anthropic.APIStatusError as e:
        # Provider returned an error. Ours to fix, not the caller's — 502.
        logger.error("upstream API error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream model provider returned an error.",
        ) from e

    except RuntimeError as e:
        msg = str(e)
        if "refused" in msg:
            # The model declined THIS document -> the input is the problem -> 422.
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The model declined to analyze this document.",
            ) from e
        # Truncation is OUR config being too small for their (valid) input -> 500.
        logger.error("extraction failed: %s", msg)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Analysis failed while generating the report.",
        ) from e

    except ValidationError as e:
        # Model output survived the grammar but broke our semantic rules.
        logger.error("model output failed validation: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Model returned a report that failed validation.",
        ) from e