"""E2 analysis: compare the realised coverage (given calibration set) with Beta(k, l), k=ceil((n+1)(1-a)), l=n+1-k."""
import sys, json
import numpy as np, pandas as pd
from scipy import stats
df = pd.read_csv(sys.argv[1]); out = sys.argv[2]
rows = []
for (noise, n, a, m), g in df.groupby(['noise', 'n', 'alpha', 'method']):
    k = int(np.ceil((n + 1) * (1 - a))); l = n + 1 - k
    if l <= 0: continue
    x = g['cov'].values; R = len(x)
    mean_th = k / (n + 1); var_th = k * l / ((n + 1) ** 2 * (n + 2))
    se = np.sqrt(var_th / R)
    ks = stats.kstest(x, 'beta', args=(k, l))
    rows.append(dict(noise=noise, n=n, alpha=a, method=m, mean=x.mean(), mean_th=mean_th, z=(x.mean() - mean_th) / se,
                     var_ratio=x.var(ddof=1) / var_th, ks_p=ks.pvalue, q05=np.quantile(x, .05), q05_th=stats.beta.ppf(.05, k, l)))
t = pd.DataFrame(rows); t.to_csv(f'{out}/e2_tests.csv', index=False)
res = dict(tests=len(t), mean_within_3se=float((t.z.abs() <= 3).mean()), var_ratio_in_band=float(t.var_ratio.between(0.8, 1.25).mean()),
           ks_p_lt_05=float((t.ks_p < 0.05).mean()), var_ratio_range=[float(t.var_ratio.min()), float(t.var_ratio.max())],
           max_abs_z=float(t.z.abs().max()), mean_abs_dev=float((t['mean'] - t.mean_th).abs().max()))
by_n = t.groupby('n')[['var_ratio', 'ks_p']].agg(['mean', 'min', 'max']).round(3)
res['by_n'] = {str(n): {f'{a}_{b}': float(v) for (a, b), v in r.items()} for n, r in by_n.to_dict('index').items()}
res['ks_p_lt_05_by_method'] = t.groupby('method').apply(lambda d: float((d.ks_p < .05).mean())).round(3).to_dict()
json.dump(res, open(f'{out}/e2_results.json', 'w'), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
