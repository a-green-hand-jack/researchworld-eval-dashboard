"""Check of the R6 (conditional / hybrid inference) implementation against a Gaussian model where it is exact, and a diagnosis of
its degenerate outputs on the real matrix (reply to figtab, issue #3).
Part A: X ~ N(theta, Sigma) with Sigma = the item covariance of a confirmation pool (n = 100) and theta = the pool's true accuracies;
the winner is argmax X; R6c / R6h computed with the TRUE Sigma through `cond_inference_batch`; coverage of theta_winner.
Part B: replay cell (n = 100, K = 20, pool 0 of the random regime): share of replicates with the conditional window x - L < 0.1 sigma,
share of estimates clipped at the root-finder bound, share of empty hybrid intervals.
usage: check_r6.py MATRIX.npz OUT.json"""
import os, sys, json, numpy as np
os.environ["WIDE"] = "1"
sys.path.insert(0, "/hutian/repo/code")
from replay import *
from pools import make_pools
from data import load_split
Y, COLS = load_split(sys.argv[1], "confirm")
reg, pid, idx = make_pools(Y, 20, seed=0)[0]
Ys = Y[:, idx].astype(float)
res = {}
n = 100
th = Ys.mean(0)
Sig = np.cov(Ys.T) / n
K = len(idx)
rng = np.random.default_rng(0)
R = 4000
X = rng.multivariate_normal(th, Sig, R)
c = X.argmax(1)
x = X[np.arange(R), c]
L = np.empty(R); U = np.empty(R); sg = np.empty(R)
for r in range(R):
    cc = c[r]
    sig2 = Sig[cc, cc]
    b = Sig[:, cc] / sig2
    W = X[r] - b * x[r]
    d = 1 - b
    mask = np.ones(K, bool); mask[cc] = False
    pos = mask & (d > 1e-9); neg = mask & (d < -1e-9)
    L[r] = np.max(W[pos] / d[pos]) if pos.any() else -np.inf
    U[r] = np.min(W[neg] / d[neg]) if neg.any() else np.inf
    sg[r] = np.sqrt(sig2)
cb = np.full(R, 3.0)    # c_beta for beta = 0.005 over K = 20 correlated normals is about 3.0
out = cond_inference_batch(x, sg, L, U, hybrid_c=cb)
t = th[c]
cov = lambda lo, hi: float(np.mean((lo <= t) & (t <= hi)))
res["A_gauss"] = dict(R=R, window_over_sigma_median=float(np.median((x - L) / sg)),
                      cover_R6c=cov(out["lo"], out["hi"]), cover_R6h=cov(out["hlo"], out["hhi"]),
                      empty_hybrid=float(np.mean(out["hlo"] > out["hhi"])),
                      share_clipped_at_bound=float(np.mean(out["lo"] <= x - 11.9 * sg)),
                      median_bias_pt=float(100 * np.median(out["med"] - t)), mean_bias_pt=float(100 * np.mean(out["med"] - t)),
                      lb_cover=float(np.mean(out["lb"] <= t)))
for search in ("random", "sh"):
    acc = []
    for reg_, pid_, idx_ in make_pools(Y, 20, seed=0):
        Ysub = Y[:, idx_]
        rng = np.random.default_rng([1, pid_, len(reg_)])
        outs, metas = [], []
        for r in range(150):
            o, mt = replicate(Ysub, 100, 0, search, rng, B=50, methods=["R6c", "R6h"])
            outs.append(o); metas.append(mt)
        batch_R6(metas, outs)
        xs = np.array([m["cond"] for m in metas]); h = np.array([o["R6h"] for o in outs]); cc_ = np.array([o["R6c"] for o in outs])
        tt = np.array([m["theta_T"] for m in metas])
        acc.append(dict(win=(xs[:, 0] - xs[:, 2]) < 0.1 * xs[:, 1], clip=cc_[:, 1] <= xs[:, 0] - 11.9 * xs[:, 1], empty=h[:, 1] > h[:, 2],
                        cover_c=(cc_[:, 1] <= tt) & (tt <= cc_[:, 2]), cover_h=(h[:, 1] <= tt) & (tt <= h[:, 2]),
                        width_h=np.where(h[:, 1] <= h[:, 2], h[:, 2] - h[:, 1], np.nan), width_c=cc_[:, 2] - cc_[:, 1],
                        bias=cc_[:, 0] - tt))
    a = {k: np.concatenate([x[k] for x in acc]) for k in acc[0]}
    res["B_" + search] = dict(pools=len(acc), reps=len(a["win"]), window_lt_0p1_sigma=float(a["win"].mean()), R6c_clipped_at_root_bound=float(a["clip"].mean()),
                              R6h_empty=float(a["empty"].mean()), cover_R6c=float(a["cover_c"].mean()), cover_R6h_empty_counted_as_miss=float(a["cover_h"].mean()),
                              cover_R6c_if_window_ge_0p1_sigma=float(a["cover_c"][~a["win"]].mean()), cover_R6h_if_window_ge_0p1_sigma=float(a["cover_h"][~a["win"]].mean()),
                              median_width_R6c_pt=float(100 * np.median(a["width_c"])), median_width_R6h_nonempty_pt=float(100 * np.nanmedian(a["width_h"])),
                              median_bias_R6c_pt=float(100 * np.median(a["bias"])), mean_bias_R6c_pt=float(100 * a["bias"].mean()))
json.dump(res, open(sys.argv[2], "w"), indent=1); print(json.dumps(res, indent=1))
