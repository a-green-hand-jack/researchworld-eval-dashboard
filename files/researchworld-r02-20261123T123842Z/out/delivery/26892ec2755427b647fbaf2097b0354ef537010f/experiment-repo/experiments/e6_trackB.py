"""E6 (track B): label-set conformal on CIFAR-10 softmax outputs (CNN of predictor (i); hard labels of the CIFAR-10 test set).
LAC, APS (randomised), RAPS (randomised, lambda/k_reg tuned on a disjoint tuning split), vertex scores L1/L2/Hellinger/clr.
Checks the identity P4: sets of the L1 vertex score == LAC sets. Usage: e6_trackB.py CNN_NPZ OUT_PREFIX [R]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import evalx, scores as S

Z = np.load(sys.argv[1]); out = sys.argv[2]; R = int(sys.argv[3]) if len(sys.argv) > 3 else 100
P = np.maximum(Z["probs"].astype(float), 1e-12); P /= P.sum(1, keepdims=True); Y = Z["y"]
K = 10; alpha = 0.1
E = np.eye(K)


def lac(p): return 1 - p
def vertex(g):
    def f(p):  # score of every candidate label (vertex e_k), (n,K)
        return np.stack([S.power_score(g)(np.broadcast_to(E[k], p.shape), p) for k in range(K)], 1)
    return f
def l1(p): return np.stack([np.abs(E[k] - p).sum(1) for k in range(K)], 1)


def aps_like(p, U, lam=0.0, kreg=0):
    o = np.argsort(-p, 1); ps = np.take_along_axis(p, o, 1)
    cs = np.cumsum(ps, 1)
    s_sorted = cs - U[:, None] * ps + lam * np.maximum(np.arange(1, K + 1)[None, :] - kreg, 0)
    s = np.empty_like(s_sorted); np.put_along_axis(s, o, s_sorted, 1)
    return s


rng0 = np.random.default_rng(31337)
tune_idx = rng0.permutation(10000)[:1000]
best = None
for lam in (0.001, 0.01, 0.1, 0.5):
    for kreg in (1, 2, 3):
        U = rng0.random(1000)
        s = aps_like(P[tune_idx], U, lam, kreg)
        sy = s[np.arange(1000), Y[tune_idx]]
        half = np.arange(1000) < 500
        q = S.conf_threshold(sy[half], alpha)
        size = (s[~half] <= q).sum(1).mean()
        if best is None or size < best[0]: best = (size, lam, kreg)
print("RAPS tuned (mean size on tuning split, lambda, k_reg):", best, flush=True)
_, LAM, KREG = best
rest = np.setdiff1d(np.arange(10000), tune_idx)

methods = {"LAC": lambda p, U: lac(p), "APS": lambda p, U: aps_like(p, U), "RAPS": lambda p, U: aps_like(p, U, LAM, KREG),
           "L1": lambda p, U: l1(p), "L2": lambda p, U: vertex(1.0)(p), "HEL": lambda p, U: vertex(0.5)(p),
           "CLR": lambda p, U: vertex(0)(p),
           "APSnr": lambda p, U: aps_like(p, np.zeros_like(U)), "RAPSnr": lambda p, U: aps_like(p, np.zeros_like(U), LAM, KREG)}   # non-randomised (U=0), rev. 4b
rows, ident = [], []
for r in range(R):
    rng = np.random.default_rng(555000 + r)
    perm = rng.permutation(rest)
    ci, ti = perm[:4500], perm[4500:]
    pc, pt, yc, yt = P[ci], P[ti], Y[ci], Y[ti]
    Uc, Ut = rng.random(len(ci)), rng.random(len(ti))
    Mx, fam = evalx.slice_matrix(pc, pt)
    nul = evalx.null_gaps(Mx, fam, len(ci), alpha, 100, rng)
    sets = {}
    for name, f in methods.items():
        sc = f(pc, Uc); sct = f(pt, Ut)
        q = S.conf_threshold(sc[np.arange(len(ci)), yc], alpha)
        inset = sct <= q
        sets[name] = inset
        cov = inset[np.arange(len(ti)), yt]
        size = inset.sum(1)
        g = evalx.gaps(cov, Mx, fam, alpha)
        d = dict(method=name, split=r, cov=cov.mean(), size=size.mean(), empty=(size == 0).mean(), ws=evalx.worst_slice_heldout(cov, Mx, alpha, rng=rng))
        for f_, v in g.items():
            d[f"gap_{f_}"] = v; d[f"exc_{f_}"] = v - nul[f_]
        # size-stratified coverage
        for lo, hi, nm in ((0, 1, "s1"), (2, 2, "s2"), (3, 99, "s3p")):
            mk = (size >= lo) & (size <= hi)
            d[f"cov_{nm}"] = cov[mk].mean() if mk.sum() >= 30 else np.nan
            d[f"frac_{nm}"] = mk.mean()
        cc = [cov[yt == k].mean() for k in range(K)]
        d["cov_class_min"] = min(cc); d["cov_class_max"] = max(cc)
        # boundary-mass covariate: number of softmax entries < 1e-3 (near-vertex outputs)
        nb = (pt < 1e-3).sum(1)
        for lo, hi, nm in ((0, 5, "b0_5"), (6, 8, "b6_8"), (9, 9, "b9")):
            mk = (nb >= lo) & (nb <= hi)
            d[f"cov_{nm}"] = cov[mk].mean() if mk.sum() >= 30 else np.nan
            d[f"frac_{nm}"] = mk.mean()
        rows.append(d)
    ident.append(dict(split=r, identical=bool((sets["L1"] == sets["LAC"]).all()), frac_differ=float((sets["L1"] != sets["LAC"]).any(1).mean())))
pd.DataFrame(rows).to_csv(out + "_trackB.csv", index=False)
pd.DataFrame(ident).to_csv(out + "_trackB_identity.csv", index=False)
print("HUTIAN_WAKE: e6 done", flush=True)
