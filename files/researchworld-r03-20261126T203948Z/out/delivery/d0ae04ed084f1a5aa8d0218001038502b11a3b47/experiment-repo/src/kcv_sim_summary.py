"""Coverage of the true k_q by the history-only interval (src/kcv_sim.py output) -> CSV.
usage: python -m src.kcv_sim_summary SIM_DIR OUT_DIR   -> OUT_DIR/kcv_sim_coverage.csv (per q, tau, config and pooled), OUT_DIR/kcv_sim_curve_bias.csv
A run covers when lo <= k_true <= hi, with hi = NaN read as +inf and k_true = NaN (never reached on the grid) read as +inf: covered iff hi is NaN.
Wilson 95% interval for the coverage share; 'bounded' = runs whose upper bound is finite (the informative ones); 'open' = share of runs whose upper bound is open (the data do not bound k_q from above)."""
import sys, glob, json, os
import numpy as np, pandas as pd


def wilson(x, n, z=1.96):
    if n == 0: return np.nan, np.nan
    p = x / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def covered(df):
    lo = df.lo.fillna(0).values; hi = df.hi.fillna(np.inf).values; kt = df.k_true.fillna(np.inf).values
    return (lo <= kt) & (kt <= hi)


def main():
    sim, out = sys.argv[1:3]
    D = pd.DataFrame([json.loads(l) for f in sorted(glob.glob(os.path.join(sim, 'kcv_sim_*.jsonl'))) for l in open(f)])
    D = D.drop_duplicates(['kind', 'r', 's2', 'tau', 'rep', 'q'])
    D['cov'] = covered(D); D['open'] = D.hi.isna(); D['true_reached'] = D.k_true.notna(); D['both_reached'] = D.k_true.notna() & D.k_hat.notna()
    D['logratio'] = np.log2(D.k_hat / D.k_true)
    D['cfg'] = D.kind + str('') + D.r.astype(str) + '_s' + D.s2.astype(str)
    rows = []
    for keys, d in list(D.groupby(['q', 'tau', 'cfg'])) + [((q, t, 'all'), d) for (q, t), d in D.groupby(['q', 'tau'])] + [((q, 'all', 'all'), d) for q, d in D.groupby('q')]:
        n = len(d); x = int(d['cov'].sum()); lo, hi = wilson(x, n)
        b = d[~d.open]; xb = int(b['cov'].sum()); lob, hib = wilson(xb, len(b))
        r = d[d.both_reached]; tr = d[d.true_reached]; xr = int(tr['cov'].sum()); lor, hir = wilson(xr, len(tr))
        rows.append(dict(q=keys[0], tau=keys[1], cfg=keys[2], runs=n, coverage=x / n, cov_lo=lo, cov_hi=hi, cov_true_reached=xr / len(tr) if len(tr) else np.nan, cov_true_reached_lo=lor, cov_true_reached_hi=hir, n_true_reached=len(tr), n_bounded=len(b), cov_bounded=xb / len(b) if len(b) else np.nan, cov_bounded_lo=lob, cov_bounded_hi=hib, median_hi_over_lo_bounded=float((b.hi / b.lo).median()) if len(b) else np.nan, open_upper=float(d.open.mean()), true_reached=float(d.true_reached.mean()),
                         median_log2_ratio=float(r.logratio.median()) if len(r) else np.nan, within_factor2=float((r.logratio.abs() <= 1).mean()) if len(r) else np.nan,
                         within_factor2_n=len(r)))
    C = pd.DataFrame(rows); C.to_csv(os.path.join(out, 'kcv_sim_coverage.csv'), index=False)
    # curve bias of the history-only curve against the true curve (z units), per k
    kk = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32]; B = []
    for (tau, cfg), d in D[D.q == 0.5].groupby(['tau', 'cfg']):
        eh = np.array(d.err_hat.tolist()); et = np.array(d.err_true.tolist())
        for j, k in enumerate(kk): B.append(dict(tau=tau, cfg=cfg, k=k, runs=len(d), err_hat=eh[:, j].mean(), err_true=et[:, j].mean(), bias=(eh[:, j] - et[:, j]).mean(), rel_bias=((eh[:, j] - et[:, j]) / et[:, j]).mean()))
    pd.DataFrame(B).to_csv(os.path.join(out, 'kcv_sim_curve_bias.csv'), index=False)
    print(C[C.cfg == 'all'].round(3).to_string())


if __name__ == '__main__':
    main()
