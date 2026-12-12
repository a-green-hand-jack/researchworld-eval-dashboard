"""Score matrices used in the study (all built by code/get_data.sh from public snapshots)."""
import pathlib
import numpy as np, pandas as pd
D = pathlib.Path(__file__).resolve().parent.parent / "data"
T6 = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]

def load(name, N=None, official_only=False, clean=False):
    """Return (DataFrame models x tasks in [0,1], sorted by mean score descending; top-N kept)."""
    if name == "helm57":
        df = pd.read_csv(D / "helm_mmlu_v1.13.0.csv", index_col=0)
    elif name in ("oll6raw", "oll6norm"):
        c = pd.read_csv(D / ("oll_coarse_%s.csv" % name[4:]), index_col=0)
        if official_only: c = c[c["Official Providers"]]
        df = c[T6]
    elif name in ("ollbbh24", "ollfine"):
        f = pd.read_csv(D / "oll_fine.csv", index_col=0).drop(columns="file")
        f = f.drop(columns="leaderboard_math_hard")     # aggregate of the 7 MATH sub-tasks: not a task of its own
        if name == "ollbbh24": f = f[[c for c in f.columns if c.startswith("leaderboard_bbh_")]]
        if official_only:
            c = pd.read_csv(D / "oll_coarse_raw.csv", index_col=0); f = f.loc[f.index.intersection(c.index[c["Official Providers"]])]
        df = f
    else:
        raise ValueError(name)
    if clean and name != "helm57":     # main slice of the study: drop merged and flagged models
        c = pd.read_csv(D / "oll_coarse_raw.csv", index_col=0)
        ok = c.index[~c["Merged"].astype(bool) & ~c["Flagged"].astype(bool)]
        df = df.loc[df.index.intersection(ok)]
    df = df.astype(float)
    df = df.loc[df.mean(axis=1).sort_values(ascending=False, kind="stable").index]
    return df if N is None else df.iloc[:N]
