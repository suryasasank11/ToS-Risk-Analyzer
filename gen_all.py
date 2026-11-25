"""
gen_all.py  — generate every <doc>.model.json by calling the pipeline directly.
Bypasses the CLI / PowerShell --out entirely, so nothing can get mangled.

Put this file in the PROJECT ROOT:  C:\\Users\\koush\\Documents\\ToS-Risk-Analyzer\\
Run (venv active):
    python gen_all.py
"""
import pathlib, sys, traceback

ROOT = pathlib.Path(__file__).resolve().parent
# make `import tos_analyzer` work without needing PYTHONPATH set
sys.path.insert(0, str(ROOT / "src"))

from tos_analyzer.extract import analyze_document  # your real pipeline

kit = ROOT / "tos-eval-kit"
srcdir = kit / "corpus" if (kit / "corpus").exists() else kit
outdir = kit / "model_out" if (kit / "model_out").exists() else kit
outdir.mkdir(parents=True, exist_ok=True)

txts = sorted(srcdir.glob("*.txt"))
# skip readme-type files if any slipped in
txts = [t for t in txts if "readme" not in t.name.lower()]

print(f"Found {len(txts)} .txt in {srcdir}")
print(f"Writing .model.json to {outdir}\n")

ok = 0
for t in txts:
    name = t.stem
    out = outdir / f"{name}.model.json"
    print(f"generating {name} ...", end=" ", flush=True)
    try:
        text = t.read_text(encoding="utf-8")
        report = analyze_document(text)
        out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f"OK -> {out.name}")
        ok += 1
    except Exception as e:
        print("FAILED")
        traceback.print_exc()

print(f"\nDone. {ok}/{len(txts)} written.")
for f in sorted(outdir.glob("*.model.json")):
    print(f"  {f.name}")
