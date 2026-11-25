FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Deps first: this layer caches and won't rebuild when only source changes.
COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
RUN pip install --no-cache-dir -e .

# Don't run as root.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# ANTHROPIC_API_KEY is injected at runtime, never baked into the image:
#   docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 tos-analyzer
CMD ["uvicorn", "tos_analyzer.api:app", "--host", "0.0.0.0", "--port", "8000"]
