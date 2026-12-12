"""Extra analyses: (a) slope of signed error vs accuracy gap; (b) oracle item-level R2 by split kind; (c) per-benchmark win counts.
Usage: python extra_analysis.py AGG.pkl GAP.json ORACLE.json OUTDIR"""
import sys, json, pickle
import numpy as np, pandas as pd
agg = pickle.load(open(sys.argv[1], 'rb')); df = agg['df']
gap = {tuple(k.split('|')[:2]) + (int(k.split('|')[2]),): v for k, v in json.load(open(sys.argv[2])).items()}
orc = json.load(open(sys.argv[3])); OUT = sys.argv[4]
df = df[df.method != 'source_mean'].copy()
df['gap'] = [100 * gap[(b, k, r)] for b, k, r in zip(df.bench, df.kind, df.rep)]
df['bias_pts'] = 100 * df.bias
rng = np.random.default_rng(2024)
BENCH = sorted(df.bench.unique()); B = 1000
res = {}
NAME_OK = ['srs', 'mean@strat', 'anchor_resp', 'anchor_irt', 'pirt', 'tinyb', 'info_pirt', 'reg', 'cal', 'same', 'stack_diff', 'sac'] + [m for m in df.method.unique() if m.startswith('rms')]
for n in [20, 50, 200]:
    for m in NAME_OK:
        d = df[(df.method == m) & (df.n == n)]
        if d.empty: continue
        def slope(x):
            xx = x.gap.values; yy = x.bias_pts.values
            return np.polyfit(xx, yy, 1)[0]
        s0 = slope(d)
        groups = {b: d[d.bench == b] for b in BENCH}
        bs = []
        for _ in range(B):
            pick = rng.integers(0, len(BENCH), len(BENCH))
            x = pd.concat([groups[BENCH[i]] for i in pick]); bs.append(slope(x))
        res[f'{m}|{n}'] = [float(s0), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
json.dump(res, open(f'{OUT}/gap_slopes.json', 'w'), indent=1)
# oracle R2
rows = []
for key, v in orc.items():
    b, k, r = key.split('|')
    rows.append(dict(bench=b, kind=k, rep=int(r), r2=np.nanmean(v['r2_all'])))
o = pd.DataFrame(rows)
o = o.groupby(['kind', 'bench']).r2.mean().groupby('kind').agg(['mean', 'min', 'max', 'count'])
o.to_json(f'{OUT}/oracle_r2_summary.json')
print(o)
# slopes table
print({k: np.round(v, 3) for k, v in res.items() if k.endswith('|50')})
