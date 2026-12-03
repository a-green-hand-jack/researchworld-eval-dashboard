"""Arm S controls for S3 (analysis request #5, Addendum A2 of protocol_frozen.md).
For every cell (benchmark, split, n) and for the full source set (resample 0) and R subsamples of 80% of the source models
(resamples 1..R, test models fixed), for each pseudo-extrapolation cut of select.CUTS:
  s3    the greedy learned subset (select.greedy_s3) -- selection from the (re)sampled source models only
  ctrl  selection-effort-matched control: the best (smallest S3 criterion, same cut, same surrogate) of K uniform random n-subsets of
        the same pool (all N items), K = n N - n (n-1)/2 = the number of partial subsets the greedy path evaluates
Both subsets are then scored as in scripts/18_run_select.py: plug-in with `auto` fitted on the (re)sampled source models.
  python -I code/scripts/20_run_s3_checks.py BENCH PROTO OUTDIR [R] [ns] [split ids]
Writes OUTDIR/BENCH/s3c_PROTO_s{split}_n{n}.npz: est_{s3,ctrl} (R+1,3,T) plug-in estimates (cut index 1), crit_{s3,ctrl} (R+1,3)
pseudo-validation criterion (MSE) of the chosen subsets, sets_{s3,ctrl} (R+1,3,n), K, theta, src, tst."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import data, splits, core, predict as P, select as S

bench, proto, outdir = sys.argv[1:4]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 10
ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [50, 100]
only = [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else None
X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
os.makedirs(f"{outdir}/{bench}", exist_ok=True)
if proto == "extrap":
    plans = [(0, *splits.extrap_topk(acc))]
elif proto in ("interp_family", "interp_family2"):
    g = data.groups(names)
    if g is None:
        print("no model names for", bench); sys.exit(0)
    base = 7000 if proto == "interp_family" else 7100
    plans = [(r, *splits.interp_family(g, np.random.default_rng(base + r))) for r in range(4)]
else:
    raise SystemExit("unknown proto")

for (r, src, tst) in plans:
    if only is not None and r not in only: continue
    Aall = X[src]; Y = X[tst]; Ms = len(src)
    for n in ns:
        f = f"{outdir}/{bench}/s3c_{proto}_s{r}_n{n}.npz"
        if os.path.exists(f): continue
        t0 = time.time()
        K = S.n_candidates(N, n)
        est = {a: np.full((R + 1, 3, len(tst)), np.nan, np.float32) for a in ("s3", "ctrl")}
        crit = {a: np.full((R + 1, 3), np.nan) for a in ("s3", "ctrl")}
        sets = {a: np.zeros((R + 1, 3, n), np.int32) for a in ("s3", "ctrl")}
        for q in range(R + 1):
            if q == 0:
                A = Aall
            else:
                rs = np.random.default_rng([5000 + q, r, n])
                A = Aall[np.sort(rs.permutation(Ms)[: int(round(0.8 * Ms))])]
            cv_rng = np.random.default_rng([10000 * (r + 1) + n, 999, q])
            predictor = P.AutoPred(A, P.make_folds(len(A), 10, cv_rng))
            for c, cut in enumerate(S.CUTS):
                sur = S.Surrogate(A, cut)
                s3 = np.sort(S.greedy_s3(A, n, cut))
                ctl, cl = S.best_of_k(sur, n, K, np.random.default_rng([6000 + q, r, n, c]))
                for a, Sn in (("s3", s3), ("ctrl", ctl)):
                    G, cv, h = core.fit_g(predictor, Y, Sn)
                    est[a][q, c] = core.plugin(Y, G, Sn, N)
                    crit[a][q, c] = float(sur.loss(Sn[None])[0]); sets[a][q, c] = Sn
            print(f"  {bench} {proto} s{r} n={n} resample {q}/{R} {time.time()-t0:.0f}s", flush=True)
        np.savez_compressed(f, src=src, tst=tst, N=N, n=n, K=K, R=R, theta=Y.mean(1).astype(np.float32),
                            **{f"est_{a}": est[a] for a in est}, **{f"crit_{a}": crit[a] for a in crit}, **{f"sets_{a}": sets[a] for a in sets})
        print(f"{bench} {proto} split{r} n={n} K={K} T={len(tst)} Ms={Ms} {time.time()-t0:.0f}s", flush=True)
