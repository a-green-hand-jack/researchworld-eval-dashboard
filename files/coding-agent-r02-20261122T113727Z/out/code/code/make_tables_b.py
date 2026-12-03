"""Numbers and tables for E4, E5, E7 -> paper/numbers_b.tex, paper/tables/*. Usage: python make_tables_b.py <results_dir> <paperdir>"""
import sys, os, json, re
import numpy as np, pandas as pd
rd, pd_ = sys.argv[1], sys.argv[2]; an = f'{rd}/analysis'; NUM = {}
import re as _re
def fixminus(t): return _re.sub(r'(?<![\w.$-])-(?=\d)', '$-$', t)
def wtab(path, text):
    """write table body without the trailing row terminator (the paper adds it after \\input; a trailing \\\\ at EOF breaks tabular)"""
    t = text.rstrip()
    assert t.endswith('\\\\'); open(path, 'w').write(fixminus(t[:-2].rstrip()) + '\n')

def put(k, v, fmt='{:.3f}'): NUM[k] = fmt.format(v) if not isinstance(v, str) else v
m = json.load(open(f'{an}/misc_results.json'))
e4 = m['E4']
for noise, v in e4['het1_tau3_euc_unweighted_deficit'].items(): put(f'eFourUnwDef{noise}', v)
for noise, v in e4['het1_tau3_euc_weighted_cov_minus_target_in_se'].items(): put(f'eFourWZ{noise}', v, '{:.1f}')
put('eFourHomoMax', e4['het0_max_abs_deficit']); put('eFourHomoExceed', e4['het0_n_exceed_001'], '{:d}'); put('eFourHomoTotal', e4['het0_n_total'], '{:d}')
for meth in ('euc', 'ait', 'euc-n', 'ait-n'):
    key = meth.replace('-n', 'N')
    put(f'eFourUnw{key}', e4[f'het1_tau3_{meth}_unweighted_deficit_mean']); put(f'eFourW{key}', e4[f'het1_tau3_{meth}_weighted_deficit_mean'])
    put(f'eFourHigh{key}', e4['het1_tau3_cov_high_x1'][meth]); put(f'eFourHomoTau{key}', e4['het0_mean_deficit_tau3'][meth])
put('eFourEssThree', e4['ess_by_tau']['3.0'], '{:.0f}'); put('eFourEssOne', e4['ess_by_tau']['1.0'], '{:.0f}')
# E5
t = pd.read_csv(f'{an}/e5_table.csv')
rows = []
for (noise, sc), g in t.groupby(['noise', 'score']):
    for r in g.itertuples():
        rows.append(f"{'logistic-normal' if noise == 'ln' else 'Dirichlet'} & \\texttt{{{sc}}} & {r.ntot} & {r.cov_split:.3f} / {r.cov_cv:.3f} & {r.sd_split:.3f} / {r.sd_cv:.3f} & {r.q05_split:.3f} / {r.q05_cv:.3f} & {r.dmass:+.3f} [{r.dmass_lo:+.3f}, {r.dmass_hi:+.3f}] \\\\")
wtab(f'{pd_}/tables/tab_cvplus.tex', '\n'.join(rows) + '\n')
t['ok'] = (t.dmass_hi < 0) & (t.sd_cv < t.sd_split)
put('eFiveOk', int(t.ok.sum()), '{:d}'); put('eFiveTotal', len(t), '{:d}')
put('eFiveCovCvMin', t.cov_cv.min()); put('eFiveCovCvMax', t.cov_cv.max()); put('eFiveCovSplitMin', t.cov_split.min()); put('eFiveCovSplitMax', t.cov_split.max())
put('eFiveSdRatioMin', (t.sd_cv / t.sd_split).min(), '{:.2f}'); put('eFiveSdRatioMax', (t.sd_cv / t.sd_split).max(), '{:.2f}')
put('eFiveDmassMin', t.dmass.min()); put('eFiveDmassMax', t.dmass.max())
# E7
if os.path.exists(f'{an}/e7_table.csv'):
    r7 = pd.read_csv(f'{an}/e7_table.csv'); r7a = r7[r7.alpha == 0.1].set_index('method')
    def w(x): return re.sub(r'\d', lambda mm: ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'][int(mm.group())], x).replace('-', '')
    for mth in r7a.index:
        k = w(mth)
        put(f'sevenCov{k}', r7a.loc[mth, 'cov']); put(f'sevenCovSd{k}', r7a.loc[mth, 'cov_sd'], '{:.4f}'); put(f'sevenMass{k}', r7a.loc[mth, 'log10mass'], '{:.2f}')
        put(f'sevenGapCf{k}', r7a.loc[mth, 'gap_cf']); put(f'sevenGapEnt{k}', r7a.loc[mth, 'gap_ent']); put(f'sevenWsc{k}', r7a.loc[mth, 'wsc_def'])
        put(f'sevenClassMin{k}', r7a.loc[mth, 'cov_class_min']); put(f'sevenThr{k}', r7a.loc[mth, 'thr_med'], '{:.3g}'); put(f'sevenFloor{k}', r7a.loc[mth, 'floor_frac'], '{:.3f}')
        put(f'sevenLow{k}', r7a.loc[mth, 'cov_cf_0']); put(f'sevenHigh{k}', r7a.loc[mth, 'cov_cf_2'])
    put('sevenFloorMaxMean', r7a['floor_frac'].max(), '{:.3f}')
    e7 = m['E7']; put('sevenBetaSd', e7['beta_sd_cal1000'], '{:.4f}'); put('sevenOk', e7['mean_cov_ok'], '{:d}'); put('sevenMethods', e7['methods'], '{:d}')
    put('sevenCovMin', e7['cov_range'][0], '{:.3f}'); put('sevenCovMax', e7['cov_range'][1], '{:.3f}')
    put('sevenSdLo', e7['sd_cov_range'][0], '{:.4f}'); put('sevenSdHi', e7['sd_cov_range'][1], '{:.4f}')
    order = ['euc', 'l1', 'hel', 'kl', 'ait', 'euc-n', 'l1-n', 'hel-n', 'kl-n', 'ait-n', 'euc-m', 'ait-m', 'ait4', 'ait2']
    rows = []
    for mth in order:
        x = r7a.loc[mth]
        rows.append(f"\\texttt{{{mth}}} & {x['cov']:.3f} & {x.cov_cf_0:.3f} / {x.cov_cf_2:.3f} & {x.gap_ent:.3f} & {x.cov_class_min:.3f} & {x.wsc_def:.3f} & {x.log10mass:.2f} \\\\")
    wtab(f'{pd_}/tables/tab_real.tex', '\n'.join(rows[:5]) + '\n\\midrule\n' + '\n'.join(rows[5:10]) + '\n\\midrule\n' + '\n'.join(rows[10:]) + '\n')
    a2 = r7[r7.alpha != 0.1]
    for al in (0.05, 0.2):
        g = a2[a2.alpha == al]; put(f'sevenAlpha{"Zerofive" if al == 0.05 else "Two"}CovMin', g['cov'].min()); put(f'sevenAlpha{"Zerofive" if al == 0.05 else "Two"}CovMax', g['cov'].max())
if os.path.exists(f'{rd}/dgp_stats.csv'):
    d = pd.read_csv(f'{rd}/dgp_stats.csv'); z = d[d.noise == 'eucp'].groupby('D').zero_frac.mean()
    put('dgpZeroThree', 100 * z[3], '{:.1f}'); put('dgpZeroFive', 100 * z[5], '{:.1f}')
put('eTwoOffsetSd', np.sqrt(0.09 / 20000), '{:.4f}')
W = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine']
san = lambda k: re.sub(r'\d', lambda mm: W[int(mm.group())], k)
open(f'{pd_}/numbers_b.tex', 'w').write('\n'.join(f'\\newcommand{{\\{san(k)}}}{{{fixminus(str(v))}\\xspace}}' for k, v in sorted(NUM.items())) + '\n')
print(len(NUM), 'macros')
