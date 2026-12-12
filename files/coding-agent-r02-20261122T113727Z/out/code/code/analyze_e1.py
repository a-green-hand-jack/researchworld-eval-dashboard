"""Aggregate E1 (synthetic grid): H1, H2a-c, H3, H4, H5 decision statistics + tables used in the paper.
Usage: python analyze_e1.py <e1_synth.csv> <outdir>"""
import sys, os, json
import numpy as np, pandas as pd
from scipy import stats
from e1io import load_e1
df = load_e1(sys.argv[1]); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
CELL = ['D', 'noise', 'het', 'world', 'pred']
KINDS = ['euc', 'l1', 'hel', 'kl', 'ait']
df['gap_x1'] = df[[f'cov_x1_{i}' for i in range(3)]].max(1) - df[[f'cov_x1_{i}' for i in range(3)]].min(1)
df['gap_cf'] = df[[f'cov_cf_{i}' for i in range(3)]].max(1) - df[[f'cov_cf_{i}' for i in range(3)]].min(1)
df['wsc_def'] = df['wsc'] - df['wsc_null']
res = {}
def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
    h = stats.t.ppf(0.975, n - 1) * se
    return m, se, m - h, m + h
res['n_reps_per_cell'] = int(df.groupby(CELL + ['method']).size().min()), int(df.groupby(CELL + ['method']).size().max())
# ---- H1 marginal coverage band
g = df.groupby(CELL + ['method'])['cov']
h1 = g.agg(['mean', 'std', 'count']).reset_index(); h1['se'] = h1['std'] / np.sqrt(h1['count'])
n_cal = 500; hi = 0.9 + 1 / (n_cal + 1)
h1['mond'] = h1['method'].str.endswith('-m')
hi_eff = np.where(h1['mond'], 0.9 + h1['D'] / (n_cal + 1), hi)   # Mondrian: group-wise rounding (RULE_CHANGES.md #1)
h1['ok'] = (h1['mean'] >= 0.9 - 3 * h1['se']) & (h1['mean'] <= hi_eff + 3 * h1['se'])
res['H1_tests_nonmond'] = int((~h1['mond']).sum()); res['H1_outside_nonmond'] = int(((~h1['ok']) & (~h1['mond'])).sum()); res['H1_outside_mond'] = int(((~h1['ok']) & h1['mond']).sum())
res['H1_strict_band_outside_mond'] = int(((h1['mean'] > hi + 3 * h1['se']) & h1['mond']).sum())
res['H1_tests'] = int(len(h1)); res['H1_outside_band'] = int((~h1['ok']).sum())
res['H1_cov_mean_range'] = [float(h1['mean'].min()), float(h1['mean'].max())]
res['H1_cov_by_method'] = h1.groupby('method')['mean'].agg(['min', 'max', 'mean']).round(4).to_dict('index')
h1[~h1['ok']].to_csv(f'{out}/h1_violations.csv', index=False)
# ---- paired differences helper
def paired(a, b, col, cells_filter=None):
    """per-cell paired difference df[a]-df[b] of metric col; returns DataFrame with mean, CI."""
    A = df[df.method == a].set_index(CELL + ['rep'])[col]; B = df[df.method == b].set_index(CELL + ['rep'])[col]
    d = (A - B).dropna().reset_index()
    rows = []
    for k, grp in d.groupby(CELL):
        m, se, lo, hi_ = tci(grp[col])
        rows.append(dict(zip(CELL, k), mean=m, lo=lo, hi=hi_))
    return pd.DataFrame(rows)
# ---- H2a: gap_x1 raw - norm in het=1
r = []
for k in KINDS:
    p = paired(k, k + '-n', 'gap_x1'); p = p[p.het == 1]
    r.append(dict(kind=k, cells=len(p), frac_ci_pos=float((p.lo > 0).mean()), mean_diff=float(p['mean'].mean()),
                  gap_raw=float(df[(df.method == k) & (df.het == 1)].gap_x1.mean()), gap_norm=float(df[(df.method == k + '-n') & (df.het == 1)].gap_x1.mean()),
                  gap_raw_het0=float(df[(df.method == k) & (df.het == 0)].gap_x1.mean()), gap_norm_het0=float(df[(df.method == k + '-n') & (df.het == 0)].gap_x1.mean())))
pd.DataFrame(r).to_csv(f'{out}/h2a.csv', index=False); res['H2a'] = r
# ---- H2b: log10mass norm - raw in het=0
r = []
for k in KINDS:
    p = paired(k + '-n', k, 'log10mass'); p0 = p[p.het == 0]; p1 = p[p.het == 1]
    r.append(dict(kind=k, cells_het0=len(p0), frac_ge_m002=float((p0['mean'] >= -0.02).mean()), mean_diff_het0=float(p0['mean'].mean()), min_diff_het0=float(p0['mean'].min()),
                  mean_diff_het1=float(p1['mean'].mean())))
pd.DataFrame(r).to_csv(f'{out}/h2b.csv', index=False); res['H2b'] = r
# ---- H2c: Mondrian
r = []
for k in ('euc', 'ait'):
    p = paired(k, k + '-m', 'gap_cf')
    r.append(dict(kind=k, cells=len(p), frac_ci_pos=float((p.lo > 0).mean()), mean_diff=float(p['mean'].mean()),
                  gap_raw=float(df[df.method == k].gap_cf.mean()), gap_mond=float(df[df.method == k + '-m'].gap_cf.mean()),
                  gap_norm=float(df[df.method == k + '-n'].gap_cf.mean())))
pd.DataFrame(r).to_csv(f'{out}/h2c.csv', index=False); res['H2c'] = r
# ---- H3 matched geometry
r = []
for fam, pr, mk in (('ln', 'ilr', 'ait'), ('eucp', 'ce', 'euc'), ('dir', 'ce', None), ('ln', 'ce', 'ait'), ('eucp', 'ilr', 'euc')):
    sub = df[(df.noise == fam) & (df.pred == pr) & (df.het == 0) & (df.method.isin(KINDS))]
    for (D, w), grp in sub.groupby(['D', 'world']):
        piv = grp.pivot_table(index='rep', columns='method', values='log10mass')
        best_other = None
        if mk:
            others = [k for k in KINDS if k != mk]
            diff = piv[mk] - piv[others].min(1)
            m, se, lo, hi_ = tci(diff)
            r.append(dict(family=fam, pred=pr, D=D, world=w, matched=mk, diff_vs_best_other=m, lo=lo, hi=hi_, win=bool(hi_ < 0), best=piv.mean().idxmin(), **{k: piv[k].mean() for k in KINDS}))
        else:
            r.append(dict(family=fam, pred=pr, D=D, world=w, matched='-', best=piv.mean().idxmin(), **{k: piv[k].mean() for k in KINDS}))
h3 = pd.DataFrame(r); h3.to_csv(f'{out}/h3.csv', index=False)
res['H3'] = {f'{a}/{b}': dict(wins=int(g.win.sum()), cells=len(g), best_counts=g.best.value_counts().to_dict()) for (a, b), g in h3[h3.matched != '-'].groupby(['family', 'pred'])}
res['H3_dir_best_counts'] = {b: g.best.value_counts().to_dict() for b, g in h3[h3.matched == '-'].groupby('pred')}
# ---- H4 ranking swaps (D=3 cells)
M10 = KINDS + [k + '-n' for k in KINDS]
d3 = df[(df.D == 3) & df.log10leb.notna()]
cells3 = d3.groupby(CELL).size().index
nsw, rows = 0, []
from collections import Counter
pair_cnt = Counter()
for c in cells3:
    sub = d3[(d3.D == c[0]) & (d3.noise == c[1]) & (d3.het == c[2]) & (d3.world == c[3]) & (d3.pred == c[4])]
    pm = sub.pivot_table(index='rep', columns='method', values='log10mass'); pl = sub.pivot_table(index='rep', columns='method', values='log10leb')
    sw = 0
    for i, a in enumerate(M10):
        for b in M10[i + 1:]:
            _, _, l1, h1_ = tci(pm[a] - pm[b]); _, _, l2, h2_ = tci(pl[a] - pl[b])
            if (l1 > 0 and h2_ < 0) or (h1_ < 0 and l2 > 0): sw += 1; pair_cnt[(a, b)] += 1
    tau = stats.kendalltau(pm[M10].mean(), pl[M10].mean())[0]
    rows.append(dict(zip(CELL, c), swaps=sw, kendall=tau)); nsw += sw > 0
h4 = pd.DataFrame(rows); h4.to_csv(f'{out}/h4.csv', index=False)
res['H4_total_swaps'] = int(sum(pair_cnt.values())); res['H4_swaps_with_ait'] = int(sum(c for (a, b), c in pair_cnt.items() if a.startswith('ait') or b.startswith('ait')))
res['H4_swaps_cross_family'] = int(sum(c for (a, b), c in pair_cnt.items() if a.replace('-n', '') != b.replace('-n', '') and ('ait' in (a.replace('-n', ''), b.replace('-n', '')))))
res['H4_pairs'] = {f'{a}|{b}': c for (a, b), c in pair_cnt.most_common(12)}
res['H4'] = dict(cells=len(h4), frac_cells_with_swap=float((h4.swaps > 0).mean()), mean_kendall=float(h4.kendall.mean()), min_kendall=float(h4.kendall.min()))
# ---- H5 eps sensitivity
r = []
for fam in NOISES if (NOISES := ['ln', 'dir', 'eucp']) else []:
    sub = df[df.noise == fam]
    p = paired('ait4', 'ait2', 'log10mass'); p = p[p.noise == fam]
    r.append(dict(family=fam, mean_abs_diff=float(p['mean'].abs().mean()), mean_signed=float(p['mean'].mean()), median_abs=float(p['mean'].abs().median())))
pd.DataFrame(r).to_csv(f'{out}/h5.csv', index=False); res['H5'] = r
# ---- general summary tables (cell-averaged), per family x het x method
def agg(cols):
    t = df.groupby(['noise', 'het', 'method'])[cols].mean().reset_index(); return t
summ = agg(['cov', 'wsc', 'wsc_null', 'wsc_def', 'gap_x1', 'gap_cf', 'log10mass', 'log10leb', 'inf_frac'])
summ.to_csv(f'{out}/summary_family.csv', index=False)
# uncertainty over cells: sd of cell means
cellm = df.groupby(CELL + ['method'])[['cov', 'wsc_def', 'gap_x1', 'gap_cf', 'log10mass']].mean().reset_index()
cellm.to_csv(f'{out}/cell_means.csv', index=False)
res['mass_floor_note'] = float((df.log10mass < np.log10(0.5 / 10000) + 0.01).mean())
json.dump(res, open(f'{out}/e1_results.json', 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k.startswith('H1_') or k in ('n_reps_per_cell',)}, indent=1, default=str))
