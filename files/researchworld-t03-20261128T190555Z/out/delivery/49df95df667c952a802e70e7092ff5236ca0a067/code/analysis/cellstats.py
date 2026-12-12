"""Per-instance statistics from raw runs of one cell directory."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from metrics import topk, rbo_phi, nogueira, topk_mask

KS = (1, 3, 5)


def load_cell(path):
    meta = json.load(open(f"{path}/meta.json"))
    ref = np.load(f"{path}/ref.npz", allow_pickle=True)
    runs = {}
    for fp in sorted(glob.glob(f"{path}/*_m*.npz")):
        b = os.path.basename(fp)[:-4]; arm, m = b.rsplit("_m", 1)
        runs[(arm, None if m == "None" else int(m))] = np.load(fp)
    return meta, ref, runs


def ref_gap(ref_phi, k):
    """margin between k-th and (k+1)-th |phi*| (instance-level gap) relative to the largest |phi*|"""
    a = np.sort(np.abs(ref_phi))[::-1]
    return (a[k - 1] - a[k]) if len(a) > k else np.nan


def inst_stats(phi, ref, ks=KS):
    """phi [n,R,d], ref [n,d] -> dict of per-instance arrays [n]:
    accuracy (vs phi*): rec_k (mean overlap), exact_k (P[top-k set == ref's]), sign_k, rl2, rbo
    repeatability: agree_k (P[two reruns pick same top-k set], over pairs), nog_k (Nogueira stability)"""
    n, R, d = phi.shape
    out = {}
    for k in ks:
        rec = np.zeros((n, R)); ex = np.zeros((n, R)); sg = np.zeros((n, R)); agree = np.zeros(n); nog = np.zeros(n)
        for i in range(n):
            rt = set(topk(ref[i], k)); tr = topk(ref[i], k)
            masks = np.zeros((R, d), bool)
            for r in range(R):
                t = topk(phi[i, r], k); masks[r, t] = True
                rec[i, r] = len(rt & set(t)) / k; ex[i, r] = float(rt == set(t))
                sg[i, r] = np.mean(np.sign(phi[i, r][tr]) == np.sign(ref[i][tr]))
            # pairwise agreement of exact top-k sets (unordered)
            keys = [masks[r].tobytes() for r in range(R)]
            from collections import Counter
            c = Counter(keys); agree[i] = (sum(v * (v - 1) for v in c.values())) / (R * (R - 1))
            nog[i] = nogueira(masks) if 0 < masks.sum(1).mean() < d else np.nan
        out[f"rec{k}"] = rec.mean(1); out[f"exact{k}"] = ex.mean(1); out[f"sign{k}"] = sg.mean(1)
        out[f"agree{k}"] = agree; out[f"nog{k}"] = nog
    out["rl2"] = np.array([[np.linalg.norm(phi[i, r] - ref[i]) / (np.linalg.norm(ref[i]) + 1e-12) for r in range(R)]
                           for i in range(n)]).mean(1)
    out["rbo"] = np.array([[rbo_phi(phi[i, r], ref[i]) for r in range(R)] for i in range(n)]).mean(1)
    return out


def boot_ci(x, B=2000, seed=0, groups=None):
    """percentile bootstrap CI of the mean over units (instances). groups: optional cluster labels (resample clusters)."""
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    rng = np.random.default_rng(seed)
    if len(x) == 0: return (np.nan, np.nan, np.nan)
    idx = rng.integers(0, len(x), (B, len(x)))
    m = x[idx].mean(1)
    return (float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))
