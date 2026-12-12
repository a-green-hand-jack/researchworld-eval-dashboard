"""Read analysis result files (schema: experiment-repo#2); computes no statistic."""
import hashlib
import subprocess
from pathlib import Path

import pandas as pd

CELL_KEY = ["dataset", "model", "explainer", "m", "is_default", "instance_set", "table"]
CELLS_COLS = CELL_KEY + [
    "model_class", "d", "regime", "frac_random_budget", "N", "R",
    "p_agree", "ci_lo", "ci_hi", "chance_uniform", "chance_perm", "verdict", "wilson_lo", "wilson_hi"]
SWEEP_COLS = CELL_KEY + ["eps", "threshold", "p_agree", "ci_lo", "ci_hi", "verdict"]


def read(results_dir, name, required):
    """Read `<results_dir>/<name>.csv`; fail loudly if a documented column is missing."""
    path = Path(results_dir) / f"{name}.csv"
    df = pd.read_csv(path)
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise KeyError(f"{path}: missing columns {missing}")
    return df


def provenance(results_dir, names):
    """One-line record of the files read: name, sha256 prefix, and the commit of results_dir's repo."""
    parts = []
    for n in names:
        h = hashlib.sha256((Path(results_dir) / f"{n}.csv").read_bytes()).hexdigest()[:12]
        parts.append(f"{n}.csv sha256:{h}")
    try:
        def git(*a):
            return subprocess.run(["git", "-C", str(results_dir), *a], capture_output=True, text=True, check=True).stdout.strip()
        repo = Path(git("config", "--get", "remote.origin.url")).stem
        parts.append(f"{repo} commit {git('rev-parse', '--short=12', 'HEAD')}")
    except Exception:
        parts.append("commit unknown")
    return "; ".join(parts)


def headline(cells):
    """Black-box headline rows: random test sample, default budget (Outline: never pooled with grid rows)."""
    return cells[(cells.table == "headline") & (cells.model_class == "blackbox")].copy()


EXPLAINER_LABEL = {"kernel_dflt": "KernelSHAP (default call)", "kernel": "KernelSHAP (plain)",
                   "perm": "Permutation sampling"}


def name(e):
    """Display name of an explainer id (the names of the design); an unknown id is printed as is."""
    return EXPLAINER_LABEL.get(e, e)
