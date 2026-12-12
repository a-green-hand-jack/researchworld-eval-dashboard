"""C5: classifier conformal (LAC/APS/RAPS) and one-hot versions of the simplex scores on a softmax predictor; same protocol (S1-S3, size-stratified coverage).
usage: python code/experiments/run_bridge.py LOGITS.npy LABELS.npy OUTPREFIX [--R 200] [--alpha 0.1]"""
import argparse, sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.simplex import softmax
from cpc.classif import class_scores, simplex_vertex_scores, conformal_sets, ece
from cpc.evalm import slice_labels
ap = argparse.ArgumentParser(); ap.add_argument("logits"); ap.add_argument("labels"); ap.add_argument("out")
ap.add_argument("--R", type=int, default=200); ap.add_argument("--alpha", type=float, default=0.1); ap.add_argument("--n_fit", type=int, default=1000); ap.add_argument("--n_cal", type=int, default=2000)
a = ap.parse_args()
P = softmax(np.load(a.logits).astype(float)); y = np.load(a.labels); n, D = P.shape; lab = slice_labels(P)
names = ["LAC", "APS", "RAPS", "L2", "TV", "Hel", "KL", "Ait"]
cover = {k: np.zeros(n) for k in names}; times = np.zeros(n); size_sum = {k: 0.0 for k in names}; rows = []; sz_rows = []
sizebins = lambda s: np.minimum(s, 4)      # strata: 1,2,3,>=4 (size 0 -> 0)
lac_eq = {k: [] for k in names}
for r in range(a.R):
    rng = np.random.default_rng(np.random.SeedSequence([5, r])); perm = rng.permutation(n)
    ifit, ical, ite = perm[:a.n_fit], perm[a.n_fit:a.n_fit + a.n_cal], perm[a.n_fit + a.n_cal:]
    U = rng.random(n)
    # RAPS regularisation tuned on the fit set (halves): minimise mean set size at the target coverage
    best = None; h = len(ifit) // 2; A, Bf = ifit[:h], ifit[h:]
    for lam in (0.001, 0.01, 0.1, 0.5):
        for kreg in (1, 2, 3, 5):
            sc = class_scores(P, "RAPS", U, lam, kreg); q = np.quantile(sc[A, y[A]], min(1, np.ceil((len(A) + 1) * (1 - a.alpha)) / len(A)))
            size = (sc[Bf] <= q).sum(1).mean()
            if best is None or size < best[0]: best = (size, lam, kreg)
    _, lam, kreg = best
    sets_lac = None
    for k in names:
        sc = class_scores(P, k, U, lam, kreg) if k in ("LAC", "APS", "RAPS") else simplex_vertex_scores(P, k)
        sets = conformal_sets(sc[ical, y[ical]], sc[ite], a.alpha)
        c = sets[np.arange(len(ite)), y[ite]]; size = sets.sum(1)
        cover[k][ite] += c; size_sum[k] += size.sum()
        if k == "LAC": sets_lac = sets
        lac_eq[k].append(float((sets == sets_lac).all(1).mean()))
        rows.append(dict(split=r, method=k, cov=float(c.mean()), size=float(size.mean()), empty=float((size == 0).mean())))
        for sb in np.unique(sizebins(size)):
            m = sizebins(size) == sb; sz_rows.append(dict(split=r, method=k, size_bin=int(sb), n=int(m.sum()), cov=float(c[m].mean())))
    times[ite] += 1
np.savez(a.out + "_chat.npz", **{f"chat::{k}": v / np.maximum(times, 1) for k, v in cover.items()}, **{f"lab::{k}": v for k, v in lab.items()}, times=times)
pd.DataFrame(rows).to_parquet(a.out + "_splits.parquet"); pd.DataFrame(sz_rows).to_parquet(a.out + "_sizestrata.parquet")
json.dump(dict(R=a.R, alpha=a.alpha, n=n, n_fit=a.n_fit, n_cal=a.n_cal, ece=ece(P, y), accuracy=float((P.argmax(1) == y).mean()),
               frac_set_equals_LAC_set={k: float(np.mean(v)) for k, v in lac_eq.items()}), open(a.out + "_cfg.json", "w"), indent=1)
print(open(a.out + "_cfg.json").read())
