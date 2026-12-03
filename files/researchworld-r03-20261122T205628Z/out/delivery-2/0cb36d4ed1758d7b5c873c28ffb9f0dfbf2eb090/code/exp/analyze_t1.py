"""T1 summary: signed relative RMSE gap (forecast - measured)/measured, mean over (rep, fold, split) units of the k-curve (ratio of means per k),
for naive and forecast_fpe, against B (held-out half), the test models, and the in-sample error on A.  python exp/analyze_t1.py -> results/T1/t1_summary.csv"""
import glob
import numpy as np, pandas as pd
D = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob('results/T1/t1_*.parquet'))], ignore_index=True)
rng = np.random.default_rng(0); rows = []
for (st, k), g in D.groupby(['setting', 'k']):
    u = g.groupby(['rep', 'fold']).mean(numeric_only=True)          # unit = (rep, fold): splits averaged
    for tgt in ('insample_A', 'measured_B', 'measured_test'):
        for fc in ('naive', 'fpe'):
            gap = lambda v: (np.sqrt(v[fc].mean()) - np.sqrt(v[tgt].mean())) / np.sqrt(v[tgt].mean())
            bs = [gap(u.iloc[rng.integers(0, len(u), len(u))]) for _ in range(1000)]
            rows.append(dict(setting=st, k=k, target=tgt, forecast=fc, signed_gap=gap(u), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                             rmse_measured=float(np.sqrt(u[tgt].mean())), rmse_forecast=float(np.sqrt(u[fc].mean())), M=float(u.M.mean()), r=float(u.r.mean()), n_units=len(u)))
S = pd.DataFrame(rows); S.to_csv('results/T1/t1_summary.csv', index=False)
pd.set_option('display.width', 200)
print(S.pivot_table(index=['setting', 'k'], columns=['target', 'forecast'], values='signed_gap').round(3).to_string())

# T2 at half history (idea-repo#10): forecast = RMSE of the A-fit on the held-out half B (calibration residuals of rows the fit has not seen), target = RMSE of the same fit on the test models.
rows = []
for (st, k), g in D.groupby(['setting', 'k']):
    u = g.groupby(['rep', 'fold']).mean(numeric_only=True)
    gap = lambda v, fc: (np.sqrt(v[fc].mean()) - np.sqrt(v.measured_test.mean())) / np.sqrt(v.measured_test.mean())
    for fc in ('measured_B', 'fpe', 'naive'):
        bs = [gap(u.iloc[rng.integers(0, len(u), len(u))], fc) for _ in range(1000)]
        rows.append(dict(setting=st, k=k, forecast={'measured_B': 't2_cal_half'}.get(fc, fc), signed_gap=gap(u, fc), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                         rmse_measured=float(np.sqrt(u.measured_test.mean())), rmse_forecast=float(np.sqrt(u[fc].mean())), M=float(u.M.mean()), n_units=len(u)))
H2 = pd.DataFrame(rows); H2.to_csv('results/T1/t2_half.csv', index=False); H2.to_csv('figdata/t2_half_forecast.csv', index=False)
print(H2.pivot_table(index=['setting', 'k'], columns='forecast', values='signed_gap').round(3).to_string())
