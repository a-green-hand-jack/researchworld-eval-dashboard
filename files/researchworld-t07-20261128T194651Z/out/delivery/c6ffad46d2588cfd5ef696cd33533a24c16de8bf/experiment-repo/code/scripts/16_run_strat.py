"""Stratified-by-source-difficulty single-phase baselines (plan: "stratified sample with post-stratified estimator").
Items are cut into H = 5 equal-size strata by source difficulty d_i = mean source-model score of item i (rank-based), n items are
allocated to strata (proportional, or Neyman with sigma_h^2 = mean_i d_i (1 - d_i) over the stratum, minimum 2 per stratum),
sampled uniformly within strata, and the estimate is the stratified mean sum_h (N_h / N) ybar_h (unbiased for any allocation).
  strat_prop    proportional allocation
  strat_neyman  allocation proportional to N_h sigma_h (source-derived)
Variance estimate (Wald): sum_h W_h^2 (1 - f_h) s_h^2 / n_h.
  python -I code/scripts/16_run_strat.py BENCH PROTO OUTDIR [D] [ns]      (same splits and cell seeds as 10_run.py)
Writes OUTDIR/BENCH/sp_PROTO_s{split}_n{n}.npz"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from bpred import data, splits

H = 5


def allocate(w, n, Nh):
    """integer allocation proportional to w, each stratum between 2 and N_h, total n (largest remainder, then trim/fill)"""
    a = np.maximum(2, np.floor(n * w / w.sum()).astype(int)); a = np.minimum(a, Nh)
    while a.sum() < n:
        room = Nh - a
        k = np.argmax(np.where(room > 0, n * w / w.sum() - a, -np.inf)); a[k] += 1
    while a.sum() > n:
        k = np.argmax(np.where(a > 2, a - n * w / w.sum(), -np.inf)); a[k] -= 1
    return a


def run(A, Y, n, D, seed):
    Ms, N = A.shape; T = Y.shape[0]
    d_src = A.mean(0)
    strata = np.argsort(np.argsort(d_src, kind="stable"), kind="stable") * H // N        # rank-based equal-size strata
    idx = [np.where(strata == h)[0] for h in range(H)]; Nh = np.array([len(i) for i in idx]); W = Nh / N
    sig = np.sqrt(np.array([(d_src[i] * (1 - d_src[i])).mean() for i in idx])) + 1e-6
    alloc = {"strat_prop": allocate(Nh.astype(float), n, Nh), "strat_neyman": allocate(Nh * sig, n, Nh)}
    out = {}
    for k in alloc:
        out[k] = np.full((D, T), np.nan, np.float32); out[k + "_var"] = np.full((D, T), np.nan, np.float32)
    for d in range(D):
        rng = np.random.default_rng([seed, d, 2])
        for k, a in alloc.items():
            th = np.zeros(T); var = np.zeros(T)
            for h in range(H):
                s = rng.choice(idx[h], a[h], replace=False); y = Y[:, s]
                th += W[h] * y.mean(1)
                var += W[h] ** 2 * (1 - a[h] / Nh[h]) * y.var(1, ddof=1) / a[h]
            out[k][d] = th; out[k + "_var"][d] = var
    out["theta"] = Y.mean(1).astype(np.float32)
    return out


if __name__ == "__main__":
    bench, proto, outdir = sys.argv[1:4]
    D = int(sys.argv[4]) if len(sys.argv) > 4 else 200
    ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
    X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
    os.makedirs(f"{outdir}/{bench}", exist_ok=True)
    if proto == "extrap":
        plans = [(0, *splits.extrap_topk(acc), D)]
    elif proto == "bp_extrap":
        plans = [(0, *splits.bp_extrap(acc), D)]
    elif proto in ("interp_family", "interp_family2", "bp_interp"):
        if proto != "bp_interp":
            g = data.groups(names)
            if g is None:
                print("no model names for", bench); sys.exit(0)
        plans = []
        for r in range(4):
            s, t = (splits.interp_family(g, np.random.default_rng((7000 if proto == "interp_family" else 7100) + r)) if proto != "bp_interp"
                    else splits.bp_interp(M, np.random.default_rng(8000 + r)))
            plans.append((r, s, t, D // 4))
    else:
        raise SystemExit("unknown proto")
    for (r, src, tst, Dr) in plans:
        for n in ns:
            f = f"{outdir}/{bench}/sp_{proto}_s{r}_n{n}.npz"
            if os.path.exists(f): continue
            t0 = time.time()
            out = run(X[src], X[tst], n, Dr, seed=10000 * (r + 1) + n)
            np.savez_compressed(f, src=src, tst=tst, N=N, n=n, **out)
            print(f"{bench} {proto} split{r} n={n} D={Dr} T={len(tst)} {time.time()-t0:.0f}s", flush=True)
