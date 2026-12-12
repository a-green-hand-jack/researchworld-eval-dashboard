"""Ranking (claim E, exploratory; rules fixed in PROTOCOL.md Addendum 2).
Pairwise ordering accuracy by true-gap bin for estimators evaluated on the extrapolation split at n = 50, in two modes:
 shared      the same item set (same draw / seed) scores every target
 independent each target scored on its own independent draw of the same design (same n)
plus the disagreement set (top-n items by source disagreement q(1-q), over bootstrap resamples of the sources).
Output: results/ranking/<bench>.json (per method/mode: bin table, Spearman, Kendall, per-pair accuracies for the contrasts)."""
import sys, os, json, argparse, glob
sys.path.insert(0, "src")
import numpy as np, joblib
from scipy.stats import rankdata, kendalltau
from bpexp import data, stats

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=50); ap.add_argument("--B", type=int, default=2000)
ap.add_argument("--benches", default=",".join(data.BENCHMARKS))
a = ap.parse_args()
EDGES = [0.0, 0.01, 0.02, 0.04, 0.08, 1.01]
KMIN = 30
OURS = ["random", "primary", "source_only", "uniform", "prop_strat"]
REFS = ["aipw_pub", "rasch", "diff_shift", "prop_strat_post"]


def load_est(b):
    """dict method -> (M,R) estimates on the extrapolation split targets (sorted by target index)."""
    out = {}
    f = f"results/outer/{b}_extrapolation_n{a.n}.npz"
    z = np.load(f, allow_pickle=True)
    truth, models = z["truth"], [str(m) for m in z["models"]]
    for m in OURS:
        out[m] = z[f"{m}/est"].astype(np.float64)
    f = f"results/outer_refs/{b}_extrapolation_n{a.n}.npz"
    if os.path.exists(f):
        zr = np.load(f, allow_pickle=True)
        for m in REFS:
            out[m] = zr[f"{m}/est"].astype(np.float64)
    for g in ("fast", "slow", "irt"):
        f = f"results/benchpred_{g}/{b}_extrapolation_n{a.n}.jbl"
        if os.path.exists(f):
            d = joblib.load(f)
            T = d["T"][0]
            tt = d["truth"][T]
            assert len(tt) == len(truth) and np.allclose(tt, truth)   # same split rule -> same targets in the same (ascending) order
            for m in [k for k in d["res"][0] if not k.endswith("__idx") and not k.endswith("__error")]:
                E = np.stack([r[m] for r in d["res"]], 1)            # (M, seeds)
                if not np.isnan(E).any():
                    out["bp:" + m] = E
    return out, truth, models


def disagreement(b, truth, R=200, n=50):
    Y, _ = data.load(b)
    S, T = data.split(Y, "extrapolation")
    rng = np.random.default_rng(12345)
    Yt = Y[T].astype(np.float32); out = np.empty((len(T), R))
    for r in range(R):
        bs = rng.integers(0, len(S), len(S))
        q = (Y[S][bs].sum(0) + 0.5) / (len(S) + 1.0)
        score = q * (1 - q) + 1e-9 * rng.random(Y.shape[1])
        sel = np.argsort(-score)[:n]
        out[:, r] = Yt[:, sel].mean(1)
    return out


def pair_acc(E, truth, mode, rng):
    """per-pair probability that the estimates order (i,j) as the truth; pairs i<j in index order, truth_i != truth_j."""
    M, R = E.shape
    I, J = np.triu_indices(M, 1)
    keep = truth[I] != truth[J]
    I, J = I[keep], J[keep]
    sign = np.sign(truth[I] - truth[J])
    acc = np.empty(len(I))
    if mode == "shared":
        for k in range(len(I)):
            d = (E[I[k]] - E[J[k]]) * sign[k]
            acc[k] = ((d > 0).sum() + 0.5 * (d == 0).sum()) / R
    else:
        srt = np.sort(E, axis=1)
        for k in range(len(I)):
            x, s = E[I[k]], srt[J[k]]
            lt, le = np.searchsorted(s, x, "left"), np.searchsorted(s, x, "right")
            p_gt = ((lt + 0.5 * (le - lt)) / R).mean()               # P(est_i > est_j)
            acc[k] = p_gt if sign[k] > 0 else 1 - p_gt
    return I, J, acc


def rank_corr(E, truth, mode, rng, R=200):
    M, Rr = E.shape
    cols = rng.permutation(Rr)[:R]
    if mode == "indep":
        X = np.stack([E[i, rng.integers(0, Rr, len(cols))] for i in range(M)], 0)
    else:
        X = E[:, cols]
    sp = np.mean([np.corrcoef(rankdata(X[:, r]), rankdata(truth))[0, 1] for r in range(X.shape[1])])
    kt = np.mean([kendalltau(X[:, r], truth)[0] for r in range(min(X.shape[1], 100))])
    return float(sp), float(kt)


os.makedirs("results/ranking", exist_ok=True)
for b in a.benches.split(","):
    if not os.path.exists(f"results/outer/{b}_extrapolation_n{a.n}.npz"):
        continue
    E, truth, models = load_est(b)
    E["disagreement_set"] = disagreement(b, truth, n=a.n)
    rng = np.random.default_rng(7)
    res = dict(bench=b, n=a.n, models=models, truth=truth.tolist(), methods={})
    for m, X in E.items():
        for mode in ("shared", "indep"):
            I, J, acc = pair_acc(X, truth, mode, rng)
            gap = np.abs(truth[I] - truth[J])
            bins = []
            for lo, hi in zip(EDGES[:-1], EDGES[1:]):
                k = (gap >= lo) & (gap < hi)
                bins.append(dict(lo=lo, hi=min(hi, 1.0), pairs=int(k.sum()), acc=float(acc[k].mean()) if k.sum() >= KMIN else None))
            sp, kt = rank_corr(X, truth, mode, rng)
            res["methods"][f"{m}|{mode}"] = dict(bins=bins, spearman=sp, kendall=kt, pair_acc=acc.astype(np.float32).tolist())
    res["pairs"] = dict(I=I.tolist(), J=J.tolist(), gap=np.abs(truth[I] - truth[J]).tolist())
    json.dump(res, open(f"results/ranking/{b}.json", "w"))
    print(b, {k: (round(v["spearman"], 3), [x["acc"] and round(x["acc"], 3) for x in v["bins"]]) for k, v in res["methods"].items() if k.split("|")[0] in ("random", "primary", "disagreement_set")}, flush=True)
