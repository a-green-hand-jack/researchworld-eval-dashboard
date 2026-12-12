"""Shared experiment helpers: board registry, target selection, per-target requirement rows."""
import os
import numpy as np
import pandas as pd

from .boards import load_helm, load_oll_contents, load_oll_subtasks, top_n, Board
from .rules import RULE_NAMES, rule_scores, zweights
from .solve import solve, ceilings

DATA = os.environ.get("LB_DATA", "/hutian/data")
HELM_DIR = os.path.join(DATA, "helm", "v1.13.0")
OLL_DIR = os.path.join(DATA, "oll", "v2")


def get_board(name, topn=200):
    """Boards used in the paper. OLL boards are the top-`topn` models by arithmetic mean (a 'front page')."""
    if name == "helm":
        return load_helm(HELM_DIR)
    if name in ("oll6", "oll6_raw"):
        b, _ = load_oll_contents(os.path.join(OLL_DIR, "contents.parquet"), normalized=(name == "oll6"))
    elif name == "oll39":
        b, _ = load_oll_subtasks(os.path.join(OLL_DIR, "contents.parquet"), os.path.join(OLL_DIR, "results_compact.jsonl"))
    elif name.endswith("_full"):
        return get_board(name[:-5], topn=10**9)
    else:
        raise ValueError(name)
    if topn and topn < b.M:
        b = top_n(b, topn, b.S.mean(axis=1))
    return b


def target_order(S):
    """Indices by descending arithmetic mean (the reference ranking used to pick and stratify targets)."""
    return np.argsort(-S.mean(axis=1), kind="stable")


def row_for(S, m, rule, delta, w, cap=100.0, p=1.0, lam=0.0, objectives=("breadth", "volume")):
    U = ceilings(S, m, delta, cap)
    sc = rule_scores(rule, S, w)
    thr = np.delete(sc, m).max()
    out = {"rule": rule, "own": float(sc[m]), "threshold": float(thr),
           "rank_under_rule": int(1 + (sc > sc[m] + 1e-12).sum()),
           "headroom_total": float((U - S[m]).sum())}
    for obj in objectives:
        pl = solve(S, m, rule, U, objective=obj, p=p, lam=lam, w=w)
        out[f"{obj}_feasible"] = bool(pl.feasible)
        out[f"{obj}_status"] = pl.status
        if obj == "breadth":
            out["K"] = pl.k if pl.feasible else np.nan
        elif obj == "volume":
            out["V"] = pl.volume if pl.feasible else np.nan
        else:
            out["cost"] = pl.cost if pl.feasible else np.nan
    return out
