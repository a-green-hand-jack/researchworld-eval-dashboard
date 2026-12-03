"""E8s (post hoc, requested after E8/E9): model-based stopping with the shrunk forecast.  Replays the E8 split / history / selector / random-set
stream exactly (same seeds, same rng draws, same FA with the rank chosen by FAInfer), and adds, per (split, selector, k):
  pred_shr_d1  Gavish-Donoho-shrunk plug-in posterior variance x (1 + k_e/(M-k_e-1)), k_e = min(k, r_shrink)   (the forecast of E9 that passes H1), history only
  pred_shr     the shrunk plug-in without the d1 factor
  test         per-test-model RMSE of the E8 FA (must equal e8_<block>.parquet 'test' rows: reproduction check)
  test_shr     per-test-model RMSE of the shrunk FA at the same S
make_shr / gd_shrink are copied verbatim from e9_h1.py.
usage: python3 experiments/e8s_run.py <block> <first_split> <last_split> <out.parquet>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from infer import Preproc, FAInfer
from fa import FA
import bsel


def gd_shrink(y, beta):  # Gavish-Donoho 2017 Frobenius-optimal shrinker of the (normalised) singular value y; 0 below the bulk edge
    out = np.zeros_like(y); ok = y > 1 + np.sqrt(beta)
    out[ok] = np.sqrt((y[ok] ** 2 - beta - 1) ** 2 - 4 * beta) / y[ok]
    return out


def make_shr(Xh, fa):
    M, Nn = Xh.shape; Xt = (Xh - fa.mu) / np.sqrt(fa.psi)
    U, s, Vt = np.linalg.svd(Xt, full_matrices=False); n = max(M, Nn); beta = min(M, Nn) / n; y = s / np.sqrt(n)
    ell = gd_shrink(y, beta); keep = ell > 0; rho = (ell[keep] * np.sqrt(n)) ** 2 / M
    out = FA(int(keep.sum()), psi_floor=fa.psi_floor); out.mu = fa.mu.copy(); out.psi = fa.psi.copy()
    out.L = np.sqrt(fa.psi)[:, None] * (Vt[keep].T * np.sqrt(rho)); out.r = int(keep.sum())
    return out


blk, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
B = get_block(blk); Braw, cost, cover = B["X"], B["cost"], B["cover"]
M0, N = Braw.shape
kgrid = [k for k in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40] if k <= N // 2]
rows = []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M0); nt = int(round(0.2 * M0)); te, hi = p[:nt], p[nt:]
    pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te]); M = len(hi)
    fi = FAInfer(seed=1000 + sid).prepare(Xh); fa = fi.fa; shr = make_shr(Xh, fa)
    ctx = dict(Xh=Xh, fa=fa, rng=rng, cover=cover, cost=cost, cand=None, targets=None)
    order = list(bsel.greedy_aopt_sel(ctx, max(kgrid), "comp"))
    rng.permutation(len(Xh))  # the E8 fold permutation: keeps the random-set stream identical
    for sel in ["aopt_comp", "random"]:
        for k in kgrid:
            S = order[:k] if sel == "aopt_comp" else list(rng.choice(N, k, replace=False))
            T = np.setdiff1d(np.arange(N), S)
            v = shr.predict(Xh[:1, S], S, return_var=True)[1][T].mean(); ke = min(k, shr.r)
            rows.append((sid, sel, k, "pred", -1, np.sqrt(fa.predict(Xh[:1, S], S, return_var=True)[1][T].mean())))
            rows.append((sid, sel, k, "pred_shr", -1, np.sqrt(v)))
            rows.append((sid, sel, k, "pred_shr_d1", -1, np.sqrt(v * (1 + ke / (M - ke - 1)))))
            for kind, f in [("test", fa), ("test_shr", shr)]:
                P = f.predict(Xt[:, S], S)
                for i, e in zip(te, np.sqrt(((P[:, T] - Xt[:, T]) ** 2).mean(1))): rows.append((sid, sel, k, kind, int(i), e))
    print("split", sid, "r", fi.r_, "r_shr", shr.r, flush=True)
    pd.DataFrame(rows, columns=["split", "selector", "k", "kind", "model", "rmse"]).to_parquet(out)
print("done")
