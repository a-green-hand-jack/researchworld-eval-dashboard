"""LaTeX tables and number macros for the paper, generated from results/ and results/analysis/. Usage: python make_tables.py <results_dir> <paperdir>"""
import sys, os, json
import numpy as np, pandas as pd
from e1io import load_e1
rd, pd_ = sys.argv[1], sys.argv[2]; an = f'{rd}/analysis'; os.makedirs(f'{pd_}/tables', exist_ok=True)
KINDS = ['euc', 'l1', 'hel', 'kl', 'ait']
NUM = {}
import re as _re
def fixminus(t): return _re.sub(r'(?<![\w.$-])-(?=\d)', '$-$', t)
def wtab(path, text):
    """write table body without the trailing row terminator (the paper adds it after \\input; a trailing \\\\ at EOF breaks tabular)"""
    t = text.rstrip()
    assert t.endswith('\\\\'); open(path, 'w').write(fixminus(t[:-2].rstrip()) + '\n')
def put(k, v, fmt='{:.3f}'): NUM[k] = fmt.format(v) if not isinstance(v, str) else v
df = load_e1(f'{rd}/e1_synth.csv')
CELL = ['D', 'noise', 'het', 'world', 'pred']
df['gap_x1'] = df[[f'cov_x1_{i}' for i in range(3)]].max(axis=1) - df[[f'cov_x1_{i}' for i in range(3)]].min(axis=1)
df['gap_cf'] = df[[f'cov_cf_{i}' for i in range(3)]].max(axis=1) - df[[f'cov_cf_{i}' for i in range(3)]].min(axis=1)
df['wsc_def'] = df['wsc'] - df['wsc_null']
cm = df.groupby(CELL + ['method'])[['cov', 'gap_x1', 'gap_cf', 'wsc_def', 'log10mass', 'log10leb']].mean().reset_index()
# ---------- Table: conditional coverage (het=1), averaged over 36 cells; coverage min-max across cells
order = KINDS + [k + '-n' for k in KINDS] + ['euc-m', 'ait-m']
lab = lambda m: '\\texttt{' + m + '}'
rows = []
for m in order:
    a = cm[(cm.method == m)]; h1 = a[a.het == 1]; h0 = a[a.het == 0]
    rows.append(f"{lab(m)} & {a['cov'].min():.3f}--{a['cov'].max():.3f} & {h0.gap_x1.mean():.3f} & {h1.gap_x1.mean():.3f} & {h1.gap_cf.mean():.3f} & {h1.wsc_def.mean():.3f} \\\\")
wtab(f'{pd_}/tables/tab_conditional.tex', '\n'.join(rows[:5]) + '\n\\midrule\n' + '\n'.join(rows[5:10]) + '\n\\midrule\n' + '\n'.join(rows[10:]) + '\n')
# ---------- Table: efficiency log10mass per family (het=0 / het=1), D=3 and 5, 3 worlds, both predictors pooled
rows = []
for m in KINDS + [k + '-n' for k in KINDS] + ['ait4', 'ait2']:
    a = cm[cm.method == m]
    cells = [f"{a[(a.noise == f) & (a.het == h)].log10mass.mean():.2f}" for f in ('ln', 'dir', 'eucp') for h in (0, 1)]
    rows.append(f"{lab(m)} & " + ' & '.join(cells) + ' \\\\')
wtab(f'{pd_}/tables/tab_efficiency.tex', '\n'.join(rows[:5]) + '\n\\midrule\n' + '\n'.join(rows[5:10]) + '\n\\midrule\n' + '\n'.join(rows[10:]) + '\n')
for k in ('euc', 'ait'):
    put('gapMondHetOne' + k, cm[(cm.method == k + '-m') & (cm.het == 1)].gap_x1.mean()); put('gapRawHetOne' + k, cm[(cm.method == k) & (cm.het == 1)].gap_x1.mean())
    put('gapCfMondHetOne' + k, cm[(cm.method == k + '-m') & (cm.het == 1)].gap_cf.mean()); put('gapCfRawHetOne' + k, cm[(cm.method == k) & (cm.het == 1)].gap_cf.mean())
from scipy import stats as _st
put('betaSdHundred', _st.beta.std(91, 11), '{:.3f}')
# mismatch costs (log10 mass above the best raw geometry in homoscedastic cells)
def mismatch(fam, pr, kind):
    g = cm[(cm.noise == fam) & (cm.pred == pr) & (cm.het == 0) & cm.method.isin(KINDS)].pivot_table(index=['D', 'world'], columns='method', values='log10mass')
    return (g[kind] - g.min(axis=1)).mean()
put('mismatchLnEuc', mismatch('ln', 'ilr', 'euc')); put('mismatchEucpAit', mismatch('eucp', 'ce', 'ait'))
put('mismatchEucpAitFactor', 10 ** mismatch('eucp', 'ce', 'ait'), '{:.1f}'); put('mismatchLnEucFactor', 10 ** mismatch('ln', 'ilr', 'euc'), '{:.1f}')
put('mismatchDirAit', mismatch('dir', 'ce', 'ait')); put('mismatchDirAitFactor', 10 ** mismatch('dir', 'ce', 'ait'), '{:.1f}')
a4 = cm[(cm.method == 'ait4') & (cm.noise == 'eucp')].log10mass.mean(); put('aitFourEucpMass', a4); put('aitFourEucpFrac', 10 ** a4, '{:.2f}')
hi = df[(df.het == 1) & df.method.isin(KINDS)].groupby('method')['cov_x1_2'].mean()
put('highTercileMin', hi.min(), '{:.2f}'); put('highTercileMax', hi.max(), '{:.2f}')
nz = df[(df.het == 1) & df.method.isin([k + '-n' for k in KINDS])].groupby('method')['gap_x1'].mean(); put('gapNormMin', nz.min()); put('gapNormMax', nz.max())
wr = cm[(cm.het == 1) & cm.method.isin(KINDS)].groupby('method').wsc_def.mean(); put('wscDefRawMin', wr.min()); put('wscDefRawMax', wr.max())
put('eOneFloorFrac', float((df.log10mass < np.log10(0.5 / 10000) + 0.01).mean()), '{:.3f}')
put('eOneMondInf', float(df[df.method.str.endswith('-m')].inf_frac.mean()), '{:.4f}')
# ---------- numbers from E1 analysis
r = json.load(open(f'{an}/e1_results.json'))
put('eOneRepsMin', r['n_reps_per_cell'][0], '{:d}'); put('eOneCells', int(df.groupby(CELL).ngroups), '{:d}')
put('hOneTestsNonMond', r['H1_tests_nonmond'], '{:d}'); put('hOneOutsideNonMond', r['H1_outside_nonmond'], '{:d}')
put('hOneStrictMond', r['H1_strict_band_outside_mond'], '{:d}'); put('hOneMondTests', r['H1_tests'] - r['H1_tests_nonmond'], '{:d}')
put('covMinAll', r['H1_cov_mean_range'][0]); put('covMaxAll', r['H1_cov_mean_range'][1])
for x in r['H2a']:
    put('hTwoA' + x['kind'] + 'Frac', x['frac_ci_pos'], '{:.2f}'); put('gapRaw' + x['kind'], x['gap_raw']); put('gapNorm' + x['kind'], x['gap_norm'])
    put('gapRawHomo' + x['kind'], x['gap_raw_het0']); put('gapNormHomo' + x['kind'], x['gap_norm_het0'])
for x in r['H2b']:
    put('hTwoB' + x['kind'] + 'Frac', x['frac_ge_m002'], '{:.2f}'); put('hTwoB' + x['kind'] + 'DiffHomo', x['mean_diff_het0']); put('hTwoB' + x['kind'] + 'DiffHet', x['mean_diff_het1'])
for x in r['H2c']:
    put('hTwoC' + x['kind'] + 'Frac', x['frac_ci_pos'], '{:.2f}'); put('gapCfRaw' + x['kind'], x['gap_raw']); put('gapCfMond' + x['kind'], x['gap_mond']); put('gapCfNorm' + x['kind'], x['gap_norm'])
for k, v in r['H3'].items():
    fam, pr = k.split('/'); put(f'hThree{fam}{pr}Wins', v['wins'], '{:d}'); put(f'hThree{fam}{pr}Cells', v['cells'], '{:d}')
put('hFourSwaps', r['H4_total_swaps'], '{:d}'); put('hFourSwapsAit', r['H4_swaps_with_ait'], '{:d}'); put('hFourFracPct', 100 * r['H4']['frac_cells_with_swap'], '{:.0f}'); put('hFourCellsWithSwap', int(round(r['H4']['frac_cells_with_swap'] * r['H4']['cells'])), '{:d}'); put('hFourCells', r['H4']['cells'], '{:d}')
put('hFourFrac', r['H4']['frac_cells_with_swap'], '{:.2f}'); put('hFourKendall', r['H4']['mean_kendall'], '{:.2f}'); put('hFourKendallMin', r['H4']['min_kendall'], '{:.2f}')
for x in r['H5']: put('hFive' + x['family'], x['mean_abs_diff'], '{:.2f}')
# E3 / E2 / E8
if os.path.exists(f'{an}/e2_results.json'):
    e2 = json.load(open(f'{an}/e2_results.json')); e2a = json.load(open(f'{an}/e2_results_run1_test20k.json'))
    put('eTwoTests', e2['tests'], '{:d}'); put('eTwoKS', 100 * e2['ks_p_lt_05'], '{:.1f}'); put('eTwoMaxZ', e2['max_abs_z'], '{:.1f}')
    put('eTwoVarLo', e2['var_ratio_range'][0], '{:.2f}'); put('eTwoVarHi', e2['var_ratio_range'][1], '{:.2f}')
    put('eTwoWithin', 100 * e2['mean_within_3se'], '{:.0f}')
    put('eTwoRunOneKS', 100 * e2a['ks_p_lt_05'], '{:.0f}'); put('eTwoRunOneMaxZ', e2a['max_abs_z'], '{:.1f}'); put('eTwoRunOneWithin', 100 * e2a['mean_within_3se'], '{:.0f}')
if os.path.exists(f'{an}/misc_results.json'):
    m = json.load(open(f'{an}/misc_results.json'))
    NN = {200: 'TwoH', 500: 'FiveH', 1000: 'OneK', 2000: 'TwoK', 5000: 'FiveK', 20000: 'TwentyK'}
    for key, v in m.get('E3', {}).items():
        p_, n_ = key[1:].split('_n'); put('eThreeP' + {'1': 'One', '5': 'Five'}[p_] + 'N' + NN[int(n_)], v['deficit'], '{:.3f}')
    if 'E8' in m:
        put('eEightJac', m['E8']['jacobian_max_err'], '{:.1e}'); put('eEightLebMax', 100 * m['E8']['leb_ait_ball_median_rel_err_max'], '{:.1f}')
e8 = pd.read_csv(f'{rd}/e8_prop2.csv')
for lab_ in ('interior', 'touches_edge', 'touches_vertex'):
    for M in (10**4, 10**6):
        v = e8[(e8.part == 'aitvol_euc_ball_' + lab_) & (e8.r == M)].value.iloc[0]; put(f'eEight{lab_.replace("_", "")}M{"Lo" if M == 10**4 else "Hi"}', v, '{:.2f}')
def tex(NUM):
    def name(k): return k
    import re
    W = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine']
    san = lambda k: re.sub(r'\d', lambda m: W[int(m.group())], k)
    return '\n'.join(f'\\newcommand{{\\{san(k)}}}{{{fixminus(str(v))}\\xspace}}' for k, v in sorted(NUM.items())) + '\n'
# E4/E5/E7 tables appended by make_tables_b.py
json.dump(NUM, open(f'{an}/numbers_a.json', 'w'), indent=1)
open(f'{pd_}/numbers_a.tex', 'w').write(tex(NUM))
print(len(NUM), 'macros')
