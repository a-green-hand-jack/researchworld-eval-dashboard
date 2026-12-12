"""Loaders for the processed leaderboards (see prepare_data.py)."""
import os
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PROC = os.path.join(ROOT, "data", "processed")
OLB_TASKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]

def load(name):
    """returns dict(S, names, tasks, rules) ; rules maps rule label -> (core rule, weights or None)."""
    if name == "helm":
        H = pd.read_csv(os.path.join(PROC, "helm_mmlu.csv"), index_col=0)
        N = pd.read_csv(os.path.join(PROC, "helm_mmlu_neval.csv"), index_col=0)
        S = H.values.astype(float)
        neval = N.iloc[0].values.astype(float)
        assert (N.values == neval[None, :]).all()
        sd = S.std(0)
        rules = {"mean": ("mean", None), "pooled": ("mean", neval), "zmean": ("mean", 1 / sd),
                 "geo": ("geo", None), "min": ("min", None), "median": ("median", None),
                 "borda": ("borda", None), "wins": ("wins", None), "condorcet": ("condorcet", None)}
        return dict(S=S, names=list(H.index), tasks=list(H.columns), rules=rules, neval=neval)
    if name == "olb":
        o = pd.read_csv(os.path.join(PROC, "olb_v2.csv"))
        S = o[OLB_TASKS].values.astype(float)
        sd = S.std(0)
        rules = {"mean": ("mean", None), "zmean": ("mean", 1 / sd),
                 "geo": ("geo", None), "min": ("min", None), "median": ("median", None),
                 "borda": ("borda", None), "wins": ("wins", None), "condorcet": ("condorcet", None)}
        names = list(o["fullname"] + " [" + o.index.astype(str) + "]")
        return dict(S=S, names=names, tasks=OLB_TASKS, rules=rules, meta=o)
    raise ValueError(name)


def olb_gain_limits(q):
    """per-task empirical limit of a targeted improvement: the q-quantile (q=100: maximum) of the score gain of
    fine-tuned / chat / continued-pretrained models over their listed base model in the Open LLM Leaderboard
    (rows whose `Base Model` is another row of the table; positive gains and losses both enter the quantile)."""
    o = pd.read_csv(os.path.join(PROC, "olb_v2.csv"))
    b = o.drop_duplicates("fullname").set_index("fullname")
    m = o[(o["Base Model"] != o["fullname"]) & o["Base Model"].isin(b.index)]
    g = m[OLB_TASKS].values - b.loc[m["Base Model"], OLB_TASKS].values
    return np.percentile(g, q, axis=0), len(m)
