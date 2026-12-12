"""Board construction: score matrix S (points), steps, official aggregate, dedup, contenders, cap families."""
import numpy as np, pandas as pd
from load_data import load_helm, load_ollb, OLLB_TASKS

import os
EPS = float(os.environ.get("EPS", 0.1))  # points; env EPS overrides for the sensitivity runs


class Board:
    pass


def helm_board(dedup=True):
    sc, ne, off = load_helm()
    b = Board(); b.name = "HELM"
    S = sc.values * 100.0
    b.models = list(sc.index); b.tasks = list(sc.columns)
    b.step = 100.0 / ne.iloc[0].values
    b.n_eval = ne.iloc[0].values.astype(float)
    b.official = S.mean(1)  # HELM MMLU 'EM' column == macro mean of subject EM (checked, E0)
    b.meta = pd.DataFrame(index=sc.index)
    keep = np.arange(len(S))
    if dedup:  # identical score vectors
        _, first = np.unique(S, axis=0, return_index=True); keep = np.sort(first)
    b.S = S[keep]; b.models = [b.models[i] for i in keep]; b.official = b.official[keep]
    b.n_before = len(S)
    return finish(b)


def ollb_board(dedup=True, raw=False):
    d = load_ollb()
    b = Board(); b.name = "OLLB-raw" if raw else "OLLB"
    cols = [t + " Raw" for t in OLLB_TASKS] if raw else OLLB_TASKS
    d = d.reset_index(drop=True)
    d["_off"] = d["Average ⬆️"] if not raw else (d[cols].mean(axis=1) * 100)
    X = d[cols].values * (100.0 if raw else 1.0)
    b.n_before = len(d)
    mask = np.ones(len(d), bool)
    if dedup:
        mask &= ~d["Flagged"].values
        mask &= ~d["Merged"].values
    d2 = d[mask]
    if dedup:  # identical vectors, then best model per Base Model
        d2 = d2.assign(_k=[tuple(np.round(r, 9)) for r in d2[cols].values])
        d2 = d2.sort_values("_off", ascending=False).drop_duplicates("_k")
        d2 = d2.sort_values("_off", ascending=False).drop_duplicates("Base Model")
    b.meta = d2.reset_index(drop=True)
    b.S = d2[cols].values * (100.0 if raw else 1.0); b.official = d2["_off"].values
    b.models = list(d2["fullname"]); b.tasks = OLLB_TASKS
    b.step = np.full(len(OLLB_TASKS), 0.01)
    b.n_eval = None
    b.full_meta = d; b.full_S = X
    return finish(b)


def finish(b):
    b.n, b.m = b.S.shape
    b.sd = b.S.std(0, ddof=0)
    b.best = b.S.max(0)
    order = np.argsort(-b.official, kind="stable")
    b.rank_official = np.empty(b.n, int); b.rank_official[order] = np.arange(b.n)
    return b


def contenders(b, K=20):
    return list(np.argsort(-b.official, kind="stable")[:K])


def caps_for(b, t, family, gain_q=None):
    """Per-task max gain c_j for target t."""
    s = b.S[t]
    if family == "A":
        return 100.0 - s
    if family == "B":
        return np.maximum(0, b.best + EPS - s)
    if family == "Bp":
        return np.maximum(0, b.best - s)
    if family == "D":
        return np.minimum(gain_q, 100.0 - s)
    if family == "C":  # size/type-matched best (OLLB only)
        mt = b.meta; typ = mt["Type"].values; par = mt["#Params (B)"].values
        same = (typ == typ[t]) & (par <= par[t] * 1.5 + 1e-9) & (par >= par[t] / 1.5 - 1e-9)
        return np.maximum(0, b.S[same].max(0) + EPS - s)
    raise ValueError(family)


def ollb_gain_quantile(q=0.9):
    """Observed per-task base->fine-tune gains (OLLB, rows whose Base Model is another board row)."""
    d = load_ollb().reset_index(drop=True)
    idx = {n: i for i, n in enumerate(d["fullname"])}
    pairs = [(i, idx[bm]) for i, bm in enumerate(d["Base Model"]) if bm in idx and bm != d["fullname"][i]]
    X = d[OLLB_TASKS].values
    G = np.array([X[i] - X[j] for i, j in pairs])
    return np.quantile(np.maximum(G, 0), q, axis=0), len(pairs), G
