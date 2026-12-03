"""Shared loading for the post-processing scripts: merged result tables + per-target arena features."""
import glob, os, sys
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src import data, rules as R
from src.arena import Arena

SEED = 20261125
BOARDS = {"oll": data.load_oll_leaf, "helm": data.load_helm, "contents": data.load_oll_contents,
          "oll_no_merge": lambda: data.load_oll_subset("no_merge"), "oll_base_only": lambda: data.load_oll_subset("base_only")}
BOARD_KEY = {"helm_mmlu": "helm", "oll_results": "oll", "oll_contents": "contents", "oll_no_merge": "oll_no_merge", "oll_base_only": "oll_base_only"}
_cache = {}


def board(name):
    if name not in _cache:
        _cache[name] = BOARDS[name]()
    return _cache[name]


def arena(name, **kw):
    key = (name, tuple(sorted(kw.items())))
    if key not in _cache:
        _cache[key] = Arena(board(name), **kw)
    return _cache[key]


ROW_KEY = ["board", "target", "sigma_def", "ceiling", "topN", "rule", "gamma", "space", "r"]


def dedupe(d):
    """resumed shards may recompute a target a second time (overlapping resume sets); keep the first copy of each grid cell"""
    return d.drop_duplicates([k for k in ROW_KEY if k in d.columns], keep="first").reset_index(drop=True)


def results(tag="main", board_=None):
    fs = sorted(glob.glob(f"{ROOT}/results/raw/{tag}_{board_ or '*'}_s*.parquet"))
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    d["cost"] = d["cost"].astype(float)
    d = dedupe(d)
    if os.environ.get("COST_BOUND") == "lower":
        # robustness run: every solver row at its proven lower bound (dual bound for the Lagrangian/DP rows,
        # MILP dual bound cost*(1-gap) for the ordinal rows); cost is otherwise the verified feasible cost (upper bound)
        lb = d["cost"].copy()
        g = d["mip_gap"].astype(float).clip(0, 1)
        mi = d["rule"].isin(["borda", "copeland"]) & g.notna()
        lb[mi] = d.cost[mi] * (1 - g[mi])
        cl = d["cost_lo"].astype(float)
        ok = ~mi & cl.notna() & np.isfinite(cl) & np.isfinite(d.cost)
        lb[ok] = np.minimum(cl[ok], d.cost[ok])
        d["cost"] = lb
    return d


def wide(d, **flt):
    """rows = (board,target,r,space,gamma,...), columns = rule -> cost."""
    for k, v in flt.items():
        d = d[d[k] == v]
    idx = ["board", "target", "target_set", "status_rank", "space", "gamma", "r"]
    return d.pivot_table(index=idx, columns="rule", values="cost", aggfunc="first")


def boot_ci(x, fn=np.median, B=2000, seed=SEED, blocks=None):
    """percentile CI of fn(x); if blocks (array of labels) is given, resample whole blocks.
    np.median / np.mean use a vectorised weighted resampling (block counts from a multinomial draw); other statistics resample explicitly."""
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    blk = np.arange(len(x)) if blocks is None else np.unique(np.asarray(blocks), return_inverse=True)[1]
    nb = int(blk.max()) + 1
    if fn in (np.median, np.mean):
        cnt = rng.multinomial(nb, np.full(nb, 1.0 / nb), size=B)          # B x nb: how often each block is drawn
        W = cnt[:, blk].astype(float)                                       # B x n weights
        if fn is np.mean:
            st = (W * x).sum(1) / W.sum(1)
        else:
            o = np.argsort(x, kind="stable"); xs = x[o]; Ws = W[:, o]
            T = Ws.sum(1); cum = Ws.cumsum(1)
            lo = (cum >= T[:, None] / 2).argmax(1); hi = (cum > T[:, None] / 2).argmax(1)
            st = 0.5 * (xs[lo] + xs[hi])
    else:
        groups = [np.where(blk == b)[0] for b in range(nb)]
        st = np.array([fn(x[np.concatenate([groups[i] for i in rng.integers(0, nb, nb)])]) for _ in range(B)])
    return float(fn(x)), float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))


def rank_blocks(status_rank, width=10):
    return (np.asarray(status_rank) - 1) // width
