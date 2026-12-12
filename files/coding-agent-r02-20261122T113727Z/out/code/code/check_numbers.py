"""Independent recomputation of key numbers quoted in the paper from the raw result CSVs; compares with the macros in paper/numbers_*.tex.
Usage: python check_numbers.py <results_dir> <paperdir>   (exit code 1 on mismatch)"""
import sys, re
import numpy as np, pandas as pd
from scipy import stats
from e1io import load_e1
rd, pp = sys.argv[1], sys.argv[2]
mac = {}
for f in ('numbers_a.tex', 'numbers_b.tex'):
    for m in re.finditer(r'\\newcommand\{\\(\w+)\}\{(.*?)\\xspace\}', open(f'{pp}/{f}').read()):
        mac[m.group(1)] = m.group(2).replace('$-$', '-')
bad = []
def chk(name, val, tol=None):
    """value must equal the macro to the number of decimals printed (within one unit in the last place)"""
    got = mac[name]
    try: g = float(got)
    except ValueError: bad.append((name, got, val)); return
    dec = len(got.split('.')[1]) if '.' in got else 0
    if abs(g - val) > 10.0 ** (-dec) * 1.0001: bad.append((name, got, val))
df = load_e1(f'{rd}/e1_synth.csv')
df['gap_x1'] = df[[f'cov_x1_{i}' for i in range(3)]].max(axis=1) - df[[f'cov_x1_{i}' for i in range(3)]].min(axis=1)
df['gap_cf'] = df[[f'cov_cf_{i}' for i in range(3)]].max(axis=1) - df[[f'cov_cf_{i}' for i in range(3)]].min(axis=1)
C = ['D', 'noise', 'het', 'world', 'pred']
# gaps (mean over cells of cell means == mean over all rows since cells balanced)
for k in ('euc', 'l1', 'hel', 'kl', 'ait'):
    kk = {'l1': 'lOne'}.get(k, k)
    chk(f'gapRaw{kk}', df[(df.method == k) & (df.het == 1)].gap_x1.mean()); chk(f'gapNorm{kk}', df[(df.method == k + '-n') & (df.het == 1)].gap_x1.mean())
chk('covMinAll', df.groupby(C + ['method'])['cov'].mean().min()); chk('covMaxAll', df.groupby(C + ['method'])['cov'].mean().max())
chk('gapCfRaweuc', df[df.method == 'euc'].gap_cf.mean()); chk('gapCfMondeuc', df[df.method == 'euc-m'].gap_cf.mean()); chk('gapCfNormeuc', df[df.method == 'euc-n'].gap_cf.mean())
# mismatch factor
g = df[(df.noise == 'eucp') & (df.pred == 'ce') & (df.het == 0) & df.method.isin(['euc', 'l1', 'hel', 'kl', 'ait'])].groupby(['D', 'world', 'method']).log10mass.mean().unstack()
chk('mismatchEucpAitFactor', 10 ** (g['ait'] - g.min(axis=1)).mean())
# E1 band
cm = df[~df.method.str.endswith('-m')].groupby(C + ['method'])['cov'].agg(['mean', 'std', 'count']); se = cm['std'] / np.sqrt(cm['count'])
out = ((cm['mean'] < 0.9 - 3 * se) | (cm['mean'] > 0.9 + 1 / 501 + 3 * se)).sum(); chk('hOneOutsideNonMond', out); chk('hOneTestsNonMond', len(cm))
# H5
p = df[df.method.isin(['ait4', 'ait2'])].pivot_table(index=C + ['rep'], columns='method', values='log10mass'); d = (p['ait4'] - p['ait2']).groupby(level=C).mean()
for fam in ('ln', 'dir', 'eucp'): chk(f'hFive{fam}', d[d.index.get_level_values('noise') == fam].abs().mean())
# E2
e2 = pd.read_csv(f'{rd}/e2_beta.csv'); ks = []; zs = []
for (noise, n, a, m), gg in e2.groupby(['noise', 'n', 'alpha', 'method']):
    k = int(np.ceil((n + 1) * (1 - a))); l = n + 1 - k
    if l <= 0: continue
    ks.append(stats.kstest(gg['cov'], 'beta', args=(k, l)).pvalue < 0.05); zs.append(abs(gg['cov'].mean() - k / (n + 1)) / np.sqrt(k * l / ((n + 1) ** 2 * (n + 2)) / len(gg)))
chk('eTwoKS', 100 * np.mean(ks)); chk('eTwoMaxZ', max(zs)); chk('eTwoTests', len(ks))
# E4
e4 = pd.read_csv(f'{rd}/e4_shift.csv'); x = e4[(e4.het == 1) & (e4.tau == 3.0) & (e4.method == 'euc') & (e4.scheme == 'unweighted')].groupby('noise')['cov'].mean()
for fam in ('ln', 'dir', 'eucp'): chk(f'eFourUnwDef{fam}', 0.9 - x[fam])
# E5
e5 = pd.read_csv(f'{rd}/e5_cvplus.csv'); chk('eFiveCovCvMax', e5[e5.scheme == 'cv+'].groupby(['noise', 'ntot', 'score'])['cov'].mean().max())
# E7
e7 = pd.read_csv(f'{rd}/e7_real.csv'); e7 = e7[e7.alpha == 0.1]
for m, kk in (('euc', 'euc'), ('euc-n', 'eucn'), ('ait', 'ait'), ('ait-n', 'aitn')):
    gg = e7[e7.method == m]; chk(f'sevenCov{kk}', gg['cov'].mean()); chk(f'sevenGapCf{kk}', (gg[[f'cov_cf_{i}' for i in range(3)]].max(axis=1) - gg[[f'cov_cf_{i}' for i in range(3)]].min(axis=1)).mean())
    chk(f'sevenMass{kk}', gg.log10mass.mean())
# E3
e3 = pd.read_csv(f'{rd}/e3_wsc.csv'); chk('eThreePFiveNTwoK', 0.9 - e3[(e3.p == 5) & (e3.n_test == 2000)].wsc.mean())
print('mismatches:', bad if bad else 'none'); sys.exit(1 if bad else 0)
