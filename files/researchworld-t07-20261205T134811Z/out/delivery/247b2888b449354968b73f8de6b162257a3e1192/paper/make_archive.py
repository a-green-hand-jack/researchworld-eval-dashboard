"""Anonymised code archive (<= 100 MB) from the delivered paths. Run from the repository root:
python3 paper/make_archive.py OUT.zip"""
import sys, zipfile, pathlib
out = sys.argv[1] if len(sys.argv) > 1 else "code_archive.zip"
R = pathlib.Path(".")
dirs = ["code", "figures", "tables", "results/docs", "results/adaptive_raw", "results/sanity_raw"]
files = ["REPRODUCE.md", "paper/make_numbers.py", "paper/numbers.tex", "results/README.md", "results/PROVENANCE.txt",
         "results/build_info.json", "results/freeze.json", "results/targets.parquet", "results/per_case_primary.parquet"]
files += sorted(str(p) for p in R.glob("results/*.csv"))
for d in dirs:
    files += sorted(str(p) for p in (R / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(f)
print(out, len(files), "files,", round(pathlib.Path(out).stat().st_size / 1e6, 1), "MB")
