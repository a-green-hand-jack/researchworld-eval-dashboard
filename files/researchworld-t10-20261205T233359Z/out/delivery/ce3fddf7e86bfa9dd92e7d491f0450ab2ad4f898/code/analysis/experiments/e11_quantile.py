"""E11 for quantiles (results/e11_quantile.csv): is the calibration gap estimable from L alone?
For every finished (dataset, q, n, N) cell of paired.csv (CalPPI vs PPI++, primary interval rule), the first R repetitions of the grid are redrawn
(same seeds as the grid: seed 0, repetition index = the grid's) and, from the labelled sample only, the plug-in floor ratio
    sqrt((1 - kappa * eta2_hat) / (1 - kappa * r2_hat)),  kappa = N / (n + N),
is computed at t_hat = the empirical q-quantile of Y on L:  r2_hat = squared correlation of 1{Y<=t_hat} with 1{f<=t_hat},
eta2_hat = max(r2_hat, 5-fold cross-fitted R^2 of 1{Y<=t_hat} on f by monotone (isotonic) regression, direction from the sign of corr(Y, f) on L).
The distribution of that per-draw estimate (mean, sd, 5-95%) is reported next to the realised CalPPI/PPI++ ratio of mean widths of the cell (paired.csv)
and the pool/population value (floor.csv predicted_ratio). Also writes e11_quantile_perdraw.csv (one row per draw, cell and q: the L-only estimate of that single draw; repetition index = the grid's).
usage: [E11_PROCS=p] e11_quantile.py [R=500]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from calppi.paths import RESULTS
from calppi.pools import get_source
from calppi.sim import cell_seed

R = int(sys.argv[1]) if len(sys.argv) > 1 else 500
P = pd.read_csv(f"{RESULTS}/paired.csv")
P = P[(P.estimand == "quantile") & (P.method == "calppi") & (P.ref_method == "ppi++") & (P.interval == "inversion_rearranged_nullvar") & (P.status == "run")]
F = pd.read_csv(f"{RESULTS}/floor.csv")
F = F[F.estimand == "quantile"].set_index(["dataset", "q_or_t", "n", "N"]).predicted_ratio
def do_cell(args):
    ds, n, N, g = args
    src = get_source(ds)
    reps = min(R, int(g.n_reps.min()))
    qs = sorted(g.q_or_t.unique())
    kap = N / (n + N)
    est = {q: [] for q in qs}
    per = []  # (dataset, q, n, N, rep, floor_hat): the per-draw estimate a practitioner would see
    for r in range(reps):
        rng = np.random.default_rng([0, cell_seed(src.name, n, N), r])
        fL, YL, fU = src.draw(rng, n, N)
        c = np.corrcoef(fL, YL)[0, 1]
        sgn = 1 if (c >= 0 or not np.isfinite(c)) else -1
        fold = np.random.default_rng([13, r]).permutation(n) % 5
        for q in qs:
            t = np.quantile(YL, q, method="inverted_cdf")
            psi, b = (YL <= t).astype(float), (fL <= t).astype(float)
            if psi.std() == 0:
                continue
            r2 = 0.0 if b.std() == 0 else np.corrcoef(psi, b)[0, 1] ** 2  # constant 1{f<=t}: PPI++ has no usable control, r2 = 0
            pred = np.empty(n)
            for k in range(5):
                tr = fold != k
                ir = IsotonicRegression(increasing=(sgn < 0), out_of_bounds="clip").fit(fL[tr], psi[tr])  # P(Y<=t|f) decreases with f if corr > 0
                pred[~tr] = ir.predict(fL[~tr])
            eta2 = max(r2, 1 - ((psi - pred) ** 2).sum() / ((psi - psi.mean()) ** 2).sum())
            v = np.sqrt((1 - kap * eta2) / (1 - kap * r2))
            est[q].append(v)
            per.append((ds, q, n, N, r, v))
    rows = []
    for q in qs:
        e = np.array(est[q])
        if len(e) < 2:
            print('skipped (no valid draws):', ds, q, n, N, flush=True)
            continue
        m = g[np.isclose(g.q_or_t, q)].iloc[0]
        rows.append(dict(dataset=ds, q=q, n=n, N=N, kappa=kap, floor_hat_mean=e.mean(), floor_hat_sd=e.std(ddof=1), floor_hat_p05=np.quantile(e, .05),
                         floor_hat_p95=np.quantile(e, .95), floor_hat_reps=len(e), pool_predicted_ratio=F.get((ds, q, n, N), np.nan),
                         realised_width_ratio=m.ratio_of_means, realised_lo=m.ratio_lo, realised_hi=m.ratio_hi, realised_reps=m.n_reps))
    print(ds, n, N, flush=True)
    return rows, per


if __name__ == "__main__":
    import multiprocessing as mp
    jobs = [(ds, n, N, g) for (ds, n, N), g in P.groupby(["dataset", "n", "N"]) if not (ds.startswith("plankton") or g.n_reps.min() < 250)]
    with mp.Pool(int(os.environ.get("E11_PROCS", 1))) as pool:
        res = pool.map(do_cell, jobs, chunksize=1)
    df = pd.DataFrame([r for rows, _ in res for r in rows])
    df.to_csv(f"{RESULTS}/e11_quantile.csv", index=False)
    pd.DataFrame([p for _, per in res for p in per], columns=["dataset", "q", "n", "N", "rep", "floor_hat"]).to_csv(f"{RESULTS}/e11_quantile_perdraw.csv", index=False)
    print(len(df), "rows")
    print("corr(floor_hat_mean, realised):", np.corrcoef(df.floor_hat_mean, df.realised_width_ratio)[0, 1])
