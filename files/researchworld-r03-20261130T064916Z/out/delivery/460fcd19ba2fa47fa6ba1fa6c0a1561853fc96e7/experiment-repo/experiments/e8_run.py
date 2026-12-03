"""E8: stopping rules.  Per split (history H, held-out test models), for a fixed greedy order (aopt_comp) and for random sets, record per k:
  pred   model-based predicted RMSE = sqrt(mean over targets of the FA posterior variance), history only
  cal    per-history-model RMSE from 5-fold cross-fitting inside the history (FA refit without the fold, rank fixed to the full-fit rank, same S_k)
         -> split-conformal upper bound = ceil(0.9 (n+1))-th smallest calibration RMSE
  test   per-test-model RMSE with the full-history fit
Rules (applied in analyze_e8.py): model-based k(tau) = min{k : pred_k <= tau}; conformal k(tau) = min{k : q90_k <= tau}.
usage: python3 experiments/e8_run.py <block> <first_split> <last_split> <out.parquet>"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
from blocks import get_block
from infer import Preproc, FAInfer
from fa import FA
import bsel

blk, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
B = get_block(blk); Braw, cost, cover = B["X"], B["cost"], B["cover"]
M, N = Braw.shape
kgrid = [k for k in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40] if k <= N // 2]
rows = []
for sid in range(s0, s1):
    rng = np.random.default_rng(1000 + sid)
    p = rng.permutation(M); nt = int(round(0.2 * M)); te, hi = p[:nt], p[nt:]
    pre = Preproc("none").fit(Braw[hi]); Xh = pre.forward(Braw[hi]); Xt = pre.forward(Braw[te])
    fi = FAInfer(seed=1000 + sid).prepare(Xh); fa = fi.fa
    ctx = dict(Xh=Xh, fa=fa, rng=rng, cover=cover, cost=cost, cand=None, targets=None)
    order = list(bsel.greedy_aopt_sel(ctx, max(kgrid), "comp"))
    folds = np.array_split(rng.permutation(len(Xh)), 5)
    fa_f = [FA(fi.r_).fit(np.delete(Xh, f, 0)) for f in folds]
    for sel in ["aopt_comp", "random"]:
        for k in kgrid:
            S = order[:k] if sel == "aopt_comp" else list(rng.choice(N, k, replace=False))
            T = np.setdiff1d(np.arange(N), S)
            var = fa.predict(Xh[:1, S], S, return_var=True)[1][T]
            rows.append((sid, sel, k, "pred", -1, np.sqrt(var.mean())))
            for f, ff in zip(folds, fa_f):
                P = ff.predict(Xh[f][:, S], S)
                for i, e in zip(f, np.sqrt(((P[:, T] - Xh[f][:, T]) ** 2).mean(1))): rows.append((sid, sel, k, "cal", int(i), e))
            P = fa.predict(Xt[:, S], S)
            for i, e in zip(te, np.sqrt(((P[:, T] - Xt[:, T]) ** 2).mean(1))): rows.append((sid, sel, k, "test", int(i), e))
    print("split", sid, flush=True)
    pd.DataFrame(rows, columns=["split", "selector", "k", "kind", "model", "rmse"]).to_parquet(out)
print("done")
