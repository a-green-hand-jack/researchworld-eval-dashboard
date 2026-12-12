"""Write PROVENANCE.md next to the delivered outputs: sha256 and row count of every result CSV the scripts read, the
commit of experiment-repo they came from (--source-commit, as given by the analysis) and the commit of the scripts."""
import argparse
import glob
import hashlib
import os
import subprocess

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--results", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--source-commit", default="not given")
a = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
try:
    me = subprocess.check_output(["git", "-C", here, "rev-parse", "HEAD"], text=True).strip()
except Exception:
    me = "not a git checkout (copied into paper-repo; see figures/code/SOURCE_COMMIT)"
L = ["# Provenance of the figures and tables", "",
     f"- result files: `experiment-repo` commit `{a.source_commit}`",
     f"- scripts: `figtab-repo` commit `{me}`", "",
     "| result file | rows | sha256 |", "|---|---|---|"]
for p in sorted(glob.glob(os.path.join(a.results, "*.csv"))):
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    L.append(f"| `{os.path.basename(p)}` | {len(pd.read_csv(p))} | `{h}` |")
os.makedirs(a.out, exist_ok=True)
open(os.path.join(a.out, "PROVENANCE.md"), "w").write("\n".join(L) + "\n")
print("wrote", os.path.join(a.out, "PROVENANCE.md"))
