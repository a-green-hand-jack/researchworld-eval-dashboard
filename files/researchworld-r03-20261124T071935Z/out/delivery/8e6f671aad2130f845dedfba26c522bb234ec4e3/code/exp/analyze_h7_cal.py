"""Calibration of the synthetic shift s to the real matrices (H7 amendment 2a; request idea #9).  python3 -I exp/analyze_h7_cal.py -> results/E10cal/{cal_gap_by_s,cal_s}.csv
Real references per matrix: (i) the E7/H6 numbers (results/H6/gap.csv: d3 gap and the H6 'mean' gap on the E7 outer folds), (ii) the E6d3 family folds scored here: gap(k) = |sum_u test_u(k) / sum_u forecast_u(k) - 1|
pooled over the 25 outer units (rep, fold), median over the k grid, for d3 and for rho_hat * d3 (rho_hat of results/E6h6; the test statistic is the mean per-model RMSE, as the E6 truth).
Synthetic (results/E10cal, worlds at the real matrix' N, M, F, rank, h; s = 0..0.5 step 0.05): pooled over (rep, held-out family) at each k: gap(k) = |sqrt(mean oracle MSE / mean d3 MSE) - 1| for d3, and with rho_hat per
rep for the H6-corrected forecast; median over k.  s_d3 = the s (linear interpolation of the s sweep) at which the synthetic d3 gap equals the real d3 gap; s_H6 = the s at which the synthetic corrected gap equals
the real post-H6 gap ('not reached' if the sweep does not cover it, 'below 0' if the real gap is smaller than the s = 0 gap)."""
import glob
import numpy as np, pandas as pd
MATS = ['A1', 'A2', 'HELMMMLU', 'HELMLITE', 'OLMB40', 'OLMB6']
rows = []
H6 = pd.read_csv('results/H6/gap.csv').set_index(['setting', 'forecast'])
U = pd.read_csv('results/E6h6/h7_units.csv').drop_duplicates(['matrix', 'rep', 'fold'])
for m in MATS:
    E = pd.concat([pd.read_parquet(f).assign(rep=int(f.split('rep')[-1].split('.')[0])) for f in glob.glob(f'results/E6d3/{m}/*.parquet')])
    E = E[(E.split == 'family') & (E.selector == 'greedyA') & (E.method == 'fa')].merge(U[U.matrix == m][['rep', 'fold', 'rho_hat']], on=['rep', 'fold'])
    gd, gh = [], []
    for k, g in E.groupby('k'):
        gd.append(abs(g.test_rmse_mean.sum() / g.d3_rmse.sum() - 1)); gh.append(abs(g.test_rmse_mean.sum() / (g.rho_hat * g.d3_rmse).sum() - 1))
    rows.append(dict(matrix=m, e7_d3_gap=H6.loc[(m, 'd3'), 'med_abs_gap'], e7_h6_gap=H6.loc[(m, 'mean'), 'med_abs_gap'], e6_d3_gap=float(np.median(gd)), e6_h6_gap=float(np.median(gh)), n_units=E.groupby(['rep', 'fold']).ngroups))
R = pd.DataFrame(rows).set_index('matrix')
D = pd.concat([pd.read_parquet(f).assign(matrix=f.split('e10_cal_')[1].split('_s')[0]) for f in sorted(glob.glob('results/E10cal/e10_cal_*.parquet'))], ignore_index=True)
D['rep'] = D.rep.astype(int)
name = {'A1': 'pw3', 'A2': 'pw4', 'HELMMMLU': 'pw2', 'HELMLITE': 'pw2', 'OLMB40': 'pw6', 'OLMB6': 'pw3'}
Nn = {'A1': 202, 'A2': 30, 'HELMMMLU': 57, 'HELMLITE': 10, 'OLMB40': 40, 'OLMB6': 6}
sw = []
for m in MATS:
    d = D[D.matrix == m]  # one file set per matrix (world at the real N, M, F, rank, h; the M column is the actual history size)
    # the real N is encoded by the k grid (k <= N-3); matrices share kind/M/F only with themselves except HELM (pw2): separate by max k
    kmax = Nn[m] - 3; d = d[d.k <= kmax]
    for s, g in d.groupby('s'):
        gd, gh = [], []
        for k, gk in g.groupby('k'):
            ratio = np.sqrt(gk.oracle.mean() / gk.d3.mean()); rho = gk.groupby('rep').rho_mean.first().mean()
            gd.append(abs(ratio - 1)); gh.append(abs(ratio / rho - 1))
        sw.append(dict(matrix=m, s=s, n_reps=g.rep.nunique(), gap_d3=float(np.median(gd)), gap_h6=float(np.median(gh)), rho_hat=float(g.groupby('rep').rho_mean.first().mean()),
                       true_ratio=float(np.median([np.sqrt(gk.oracle.mean() / gk.d3.mean()) for k, gk in g.groupby('k')]))))
S = pd.DataFrame(sw); S.to_csv('results/E10cal/cal_gap_by_s.csv', index=False)


def s_at(g, col, target):
    x, y = g.s.values, g[col].values
    if target < y.min() - 1e-12: return 'below the s=0 gap'
    if target > y.max(): return 'not reached in s<=0.5'
    for i in range(len(x) - 1):
        if (y[i] - target) * (y[i + 1] - target) <= 0 and y[i] != y[i + 1]: return round(float(x[i] + (target - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i])), 3)
    return 'not reached in s<=0.5'


out = []
for m in MATS:
    g = S[S.matrix == m].sort_values('s')
    if len(g) == 0: continue
    r = R.loc[m]
    out.append(dict(matrix=m, **r.to_dict(), syn_gap_s0=g.gap_d3.iloc[0], syn_gap_s05=g.gap_d3.iloc[-1], s_d3_vs_e7=s_at(g, 'gap_d3', r.e7_d3_gap), s_d3_vs_e6=s_at(g, 'gap_d3', r.e6_d3_gap),
                    s_h6_vs_e7=s_at(g, 'gap_h6', r.e7_h6_gap), s_h6_vs_e6=s_at(g, 'gap_h6', r.e6_h6_gap)))
O = pd.DataFrame(out); O.to_csv('results/E10cal/cal_s.csv', index=False)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(O.round(3).to_string()); print(S.pivot(index='s', columns='matrix', values='gap_d3').round(3).to_string())
