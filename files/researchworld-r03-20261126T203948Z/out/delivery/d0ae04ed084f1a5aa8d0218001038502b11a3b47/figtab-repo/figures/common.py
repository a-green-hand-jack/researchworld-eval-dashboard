"""Shared helpers: reading canonical result files, provenance, preliminary stamp.

Figures read `results/` of experiment-repo (layout: experiment-repo#3). A figure built
from files not marked final carries a visible PRELIMINARY stamp and is not delivered.
"""
import argparse, json, os, re
import numpy as np
import pandas as pd


def parse(desc):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("results", help="directory holding experiment-repo's results/ files")
    p.add_argument("outdir", help="where to write the figure/table")
    p.add_argument("--matrix", default=None)
    p.add_argument("--panels", default="main", help="figure variant (fig3: main | aggregate)")
    p.add_argument("--preliminary", action="store_true",
                   help="inputs are not final: stamp the output, do not deliver it")
    return p.parse_args()


def load(results, name):
    path = os.path.join(results, name)
    if not os.path.exists(path):
        raise SystemExit(f"missing result file {path}: not producing the output")
    return pd.read_csv(path)


def status_of(results, name):
    """'final' / 'corrected' / 'post hoc' / 'partial' / 'not run' from results/README.md status table; None if absent."""
    p = os.path.join(results, "README.md")
    if not os.path.exists(p):
        return None
    for line in open(p):
        if name in line and "|" in line:
            for s in ("final", "corrected", "post hoc", "partial", "not run"):
                if re.search(rf"\b{s}\b", line.split("|")[-2] if line.count("|") >= 2 else line, re.I):
                    return s
    return None


def require_final(results, names, preliminary):
    # `corrected` = a final file whose rows were corrected after delivery; `post hoc` = delivered after the main results, labelled so
    bad = [n for n in names if status_of(results, n) not in ("final", "corrected", "post hoc")]
    if bad and not preliminary:
        raise SystemExit(f"not final per results/README.md: {bad}; rerun with --preliminary to test layout")
    return bool(bad)


def done_rows(df):
    """Every file is `final` since experiment-repo's second delivery: nothing to filter. Kept so scripts need no edit."""
    return df


def stamp(fig, prelim):
    if prelim:
        fig.text(0.5, 0.5, "PRELIMINARY", color="#B00000", alpha=0.25, fontsize=40,
                 rotation=25, ha="center", va="center", zorder=100)


def provenance(results, outdir, item, files):
    """Append which result files (and the run_info) an output came from."""
    rp = os.path.join(results, "run_info.json")
    info = json.load(open(rp)) if os.path.exists(rp) else {}
    path = os.path.join(outdir, "PROVENANCE.json")
    cur = json.load(open(path)) if os.path.exists(path) else {}
    rd = os.path.join(results, "README.md")
    import hashlib
    sha = hashlib.sha256(open(rd, "rb").read()).hexdigest() if os.path.exists(rd) else None
    import subprocess
    try:
        rev = subprocess.run(["git", "-C", results, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    except Exception:
        rev = None
    cur[item] = {"inputs": files, "results_dir_git_head": rev, "results_README_sha256": sha, "run_info": info}
    json.dump(cur, open(path, "w"), indent=1, sort_keys=True)
