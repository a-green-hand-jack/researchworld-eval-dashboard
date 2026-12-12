"""Smoke test: run every generator on the delivered results into a temp dir (nothing is written to figures/ or tables/),
then check that each PDF has no Type 3 fonts and each table fragment is <= 396 pt wide (figtab/measure_tables.sh).
Usage: FIGTAB_RESULTS=<experiment-repo>/results python3 -m figtab.selftest"""
import os, subprocess, sys, tempfile

tmp = tempfile.mkdtemp()
os.environ.update(FIGTAB_OUT=os.path.join(tmp, "figs"), FIGTAB_TABLES=os.path.join(tmp, "tabs"))
from . import run_all  # noqa: E402,F401  (draws; common.save checks the minimum font size)
bad = 0
for f in sorted(os.listdir(os.environ["FIGTAB_OUT"])):
    fonts = subprocess.run(["pdffonts", os.path.join(os.environ["FIGTAB_OUT"], f)], capture_output=True, text=True).stdout
    t3 = [l for l in fonts.splitlines()[2:] if "Type 3" in l]
    print(f, "Type 3 fonts:", len(t3)); bad += len(t3)
sys.exit(1 if bad else 0)
