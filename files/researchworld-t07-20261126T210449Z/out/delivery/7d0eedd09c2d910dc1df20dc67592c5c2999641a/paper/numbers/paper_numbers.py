"""Print every number quoted in the paper from the released result files.

Usage: python3 -I paper_numbers.py DATA_DIR
DATA_DIR holds the files of release data-v0.3 of experiment-repo (CSV files only; no parquet is read).

Conventions (as stated in the paper): n=100, pooled over the seven benchmarks with equal weight, non-degenerate
test models, unless a section title says otherwise. Intervals: nested bootstrap (organisations x draws) for
bootstrap_summary / family_contrasts / regime_contrasts / coverage / signed_bias; organisation-only elsewhere
(mechanism_*, margin_curve, account_summary, bias_variance, ablation, diagnostic, pairwise).
Each block is labelled by the paper section / paragraph that quotes it. Blocks that need a file that is not in
the release say so ("NOT AVAILABLE").
"""
import os
import sys
import numpy as np
import pandas as pd

D = sys.argv[1].rstrip('/') + '/'
pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 600,
              'display.max_colwidth', 48)
POOL = 'pooled (equal weight per benchmark)'
R1, R0 = 'R1 top-10%', 'R0 random'
ALLP = 'All regimes and controls pooled (cells)'

# estimator names as in the files
ANCH, IRTA, IRTR, TINY = 'Anchor points', 'IRT + residual correction', 'IRT (random items)', 'Anchors + IRT'
DIFF, REGS, REGSF, REGPC = ('Difference est. (raw source accuracy)', 'Regression (source solve rate)',
                            'Regression (solve rate + frontier solve rate)', 'Regression (5 source PCs)')
POST, POSTI, PRES, PRESF = ('Post-stratified (solve rate)', 'Post-stratified + isotonic',
                            'Stratified design (solve rate)', 'Stratified design (frontier solve rate)')
CORR = [IRTA, DIFF, REGS, REGSF, REGPC, POST, POSTI, PRES, PRESF]   # the nine corrected rows of Table 1
PRED = [IRTR, ANCH, TINY]
CORR8 = [DIFF, REGS, REGSF, REGPC, POST, PRES, PRESF, IRTA]          # members of the "corrected" family mean (code: CORRECTED)


def rd(f):
    p = D + f
    if not os.path.exists(p):
        print('\n### NOT AVAILABLE: file', f, 'is not in', D)
        return None
    return pd.read_csv(p, comment='#')


def show(title, df, nd=3):
    print('\n###', title)
    if df is None or len(df) == 0:
        print('(empty)')
        return
    print(df.round(nd).to_string(index=False))


def sel(df, **kw):
    for k, v in kw.items():
        df = df[df[k].isin(v)] if isinstance(v, (list, tuple, set)) else df[df[k] == v]
    return df


# ----------------------------------------------------------------------------------------------------------------
# Setting and data (setting.tex, intro.tex, experiments.tex first paragraph)
inv = rd('data_inventory.csv')
show('setting.tex Data: items, models, organisations, accuracy, degenerate models per benchmark',
     inv[['benchmark', 'n_items', 'n_models', 'n_families', 'mean_accuracy', 'n_models_below_5pct', 'n_models_above_95pct']])
print('\n### setting.tex / intro.tex ranges: models %d-%d, organisations %d-%d, items %d-%d' % (
    inv.n_models.min(), inv.n_models.max(), inv.n_families.min(), inv.n_families.max(), inv.n_items.min(), inv.n_items.max()))
show('setting.tex: test models per fold of each regime (mean per fold; R1 and thin_top are one fold), all models incl. degenerate, summed over benchmarks; '
     'thin_top sources are half of ALL models of the benchmark (compare sources_R1_10.0 = all others)',
     inv[['test_R1_10.0', 'test_control_10.0_thin_top', 'sources_R1_10.0', 'sources_control_10.0_thin_top', 'sources_R0',
          'sources_control_thin_rand']].sum().to_frame('sum over benchmarks').T)
show('setting.tex: ratio sources(thin_top)/n_models and sources(thin_rand)/sources(R0) per benchmark',
     pd.DataFrame(dict(benchmark=inv.benchmark, n_models=inv.n_models, thin_top_sources=inv['sources_control_10.0_thin_top'],
                       thin_top_over_all=inv['sources_control_10.0_thin_top'] / inv.n_models,
                       thin_top_over_R1_sources=inv['sources_control_10.0_thin_top'] / inv['sources_R1_10.0'],
                       thin_rand_over_R0=inv.sources_control_thin_rand / inv.sources_R0)))

bs = rd('bootstrap_summary.csv')
P = bs[(bs.benchmark == POOL) & (bs.deployable != False)]
B = bs[(bs.benchmark != POOL) & (bs.deployable != False)]
ntest = B.groupby(['regime']).apply(lambda g: g[g.method == 'Random sample mean'].groupby('benchmark').n_test_models.first().sum(),
                                    include_groups=False)
show('experiments.tex line 4 / Table 1 caption / setting.tex: non-degenerate test models per regime (sum over benchmarks); '
     'weakest block "233 test models" (MATH excluded)', ntest.rename('n_test_models').reset_index())
show('n_test_models per benchmark, R1 top-10% and R0, weakest block (non-degenerate; setting.tex: MATH drops out of weakest block)',
     B[(B.method == 'Random sample mean') & (B.n == 100) & B.regime.isin([R1, R0, 'Control: bottom-10% (r2_0)'])]
     [['regime', 'benchmark', 'n_test_models', 'n_orgs', 'n_boot']].sort_values(['regime', 'benchmark']))

# ----------------------------------------------------------------------------------------------------------------
# Experiments: Corrected and prediction-only estimators at the frontier (Table 1, abstract, intro)
cols = ['method', 'n', 'mae', 'mae_ci_lo', 'mae_ci_hi', 'ratio_to_random', 'ratio_ci_lo', 'ratio_ci_hi', 'verdict_margin_0.95',
        'items_saved_frac', 'items_saved_frac_lo', 'items_saved_frac_hi', 'n_eff_over_n', 'min_detectable_r_80pct_power']
for reg in [R1, R0]:
    show('Table 1 / experiments.tex para 1: headline ' + reg + ' (nested bootstrap)',
         P[(P.regime == reg) & P.n.isin([50, 100])].sort_values(['n', 'method'])[cols])

# range of r over corrected rows (Table 1: nine corrected rows) and minimal detectable ratio by family
rows = []
for reg in [R1, R0]:
    for n in [50, 100]:
        for fam, ms in [('corrected (9 rows of Table 1)', CORR), ('prediction-only', PRED)]:
            x = sel(P, regime=reg, n=n, method=ms)
            rows.append(dict(regime=reg, n=n, family=fam, r_min=x.ratio_to_random.min(), r_max=x.ratio_to_random.max(),
                             mdr80_min=x.min_detectable_r_80pct_power.min(), mdr80_max=x.min_detectable_r_80pct_power.max(),
                             mdr50_min=x.min_detectable_r_50pct_power.min(), mdr50_max=x.min_detectable_r_50pct_power.max(),
                             n_gain=(x['verdict_margin_0.95'] == 'relevant gain').sum(), n_methods=len(x)))
show('experiments.tex para 1 / Table 1 footnote: range of r and of minimal detectable ratio (80% and 50% power) by family; '
     'n_gain = rows with verdict relevant gain', pd.DataFrame(rows))
x = sel(P, regime=R1, method=CORR, n=[50, 100])
show('experiments.tex para 1: corrected rows with relevant gain at both budgets (count of budgets with gain; 2 = both)',
     x.groupby('method')['verdict_margin_0.95'].apply(lambda s: (s == 'relevant gain').sum()).reset_index())
x = sel(P, regime=R1, method=CORR, n=[50, 100])
x = x[x.method != POST]
print('\n### experiments.tex para 1: r range over the 8 rows with gain at both budgets: n=50 %.3f-%.3f, n=100 %.3f-%.3f' % (
    x[x.n == 50].ratio_to_random.min(), x[x.n == 50].ratio_to_random.max(), x[x.n == 100].ratio_to_random.min(), x[x.n == 100].ratio_to_random.max()))

# ----------------------------------------------------------------------------------------------------------------
# Matched pair, family contrasts, same-model contrast (experiments.tex para 2; intro; appendix Table A3)
fc = rd('family_contrasts.csv')
q = fc[(fc.benchmark == POOL) & (fc.n == 100)].copy()
q['quantity'] = q.quantity.str.replace(' [regime minus regime_b]', ' [a-b]', regex=False).str[:46]
show('experiments.tex para 2 + Table A3 + abstract: family means and contrasts, n=100 (nested bootstrap): regime level',
     q[q.regime_b.isna()][['regime', 'quantity', 'value', 'ci_lo', 'ci_hi']].sort_values(['regime', 'quantity']))
show('Table A3 lower block / experiments.tex controls: change between regimes (different test models), n=100',
     q[q.regime_b.notna()][['regime', 'regime_b', 'quantity', 'value', 'ci_lo', 'ci_hi']].sort_values(['regime', 'regime_b', 'quantity']))
q50 = fc[(fc.benchmark == POOL) & (fc.n == 50) & fc.regime.isin([R1, R0]) & fc.regime_b.isna()]
show('(n=50 for reference) family contrasts R1/R0', q50[['regime', 'quantity', 'value', 'ci_lo', 'ci_hi']])

sm = rd('mechanism_same_model_contrast.csv')
sm1 = sm[(sm.n == 100) & (sm.models_subset == 'non-degenerate')]
show('experiments.tex para 2 / intro: same-model contrast, frontier test models also evaluated in R0 (own regime minus R0), n=100, '
     'organisation-only CI (mechanism_same_model_contrast.csv)',
     sel(sm1, models='top-10% (R1)')[['method_name', 'ratio_own_regime', 'ratio_own_lo', 'ratio_own_hi', 'ratio_in_R0', 'diff_own_minus_R0',
                                      'diff_lo', 'diff_hi', 'n_models', 'n_benchmarks']])
x = sel(sm1, models='top-10% (R1)', method_name=CORR8)
print('\n### experiments.tex para 2 / intro: range of same-model change of the 8 family-member corrected estimators: %.3f to %.3f; all 9 Table-1 rows: %.3f to %.3f'
      % (x.diff_own_minus_R0.min(), x.diff_own_minus_R0.max(), sel(sm1, models='top-10% (R1)', method_name=CORR).diff_own_minus_R0.min(),
         sel(sm1, models='top-10% (R1)', method_name=CORR).diff_own_minus_R0.max()))
show('controls: same-model contrast for mid-block (r2_4,r2_5) and bottom-10% (own regime vs the same models in R0), n=100, selected methods',
     sel(sm1, models=['mid-block (r2_4, r2_5)', 'bottom-10% (r2_0)'], method_name=[IRTR, IRTA, ANCH, TINY, REGS, REGSF, PRESF])
     [['models', 'method_name', 'ratio_own_regime', 'ratio_own_lo', 'ratio_own_hi', 'ratio_in_R0', 'diff_own_minus_R0', 'diff_lo', 'diff_hi', 'n_models']])

# ----------------------------------------------------------------------------------------------------------------
# Experiments: What the controls say
show('experiments.tex controls: anchor points by n, random hold-out (bootstrap_summary, nested): ratio rises with n from n=10',
     sel(P, regime=R0, method=ANCH)[['n', 'mae', 'ratio_to_random', 'ratio_ci_lo', 'ratio_ci_hi']].sort_values('n'))
show('experiments.tex controls: ratio of IRT (random items) / IRT+correction / anchors / corrected rows in the control regimes (bootstrap_summary), n=100',
     sel(P, regime=['Control: mid-block (r2_4,r2_5)', 'Control: bottom-10% (r2_0)', 'Control: random hold-out, half sources',
                    'Control: top-10%, weakest-50% sources'], n=100, method=[IRTR, IRTA, ANCH, TINY, REGS, REGSF, PRESF])
     [['regime', 'method', 'ratio_to_random', 'ratio_ci_lo', 'ratio_ci_hi']].sort_values(['regime', 'method']))

rk = rd('mechanism_rho2_by_rank_block.csv')
x = sel(rk, models_subset='non-degenerate', benchmark=['gpqa', 'mmlu_pro'], rank_block=[0, 8, 9])
show('experiments.tex controls: rho2 by rank block, GPQA and MMLU-Pro (rho2_own_regime; blocks 0 weakest, 9 strongest = frontier); '
     'text gives 0.02 (block 0) vs 0.26 and 0.45 (block 9) -> predictor rho2_sf',
     x[['benchmark', 'rank_block', 'predictor', 'n_models', 'mean_accuracy_pct', 'chance_level_pct', 'rho2_own_regime', 'rho2_same_models_in_R0']]
     .sort_values(['benchmark', 'predictor', 'rank_block']))
x = sel(rk, benchmark='openllm_math', predictor='rho2_s', rank_block=[0, 1, 9])
show('setting.tex: openllm_math by rank block, non-degenerate vs all (n_models): block 0 is all-degenerate if it has no non-degenerate rows',
     x[['rank_block', 'models_subset', 'n_models', 'mean_accuracy_pct']])

# ----------------------------------------------------------------------------------------------------------------
# Experiments: Margin and bias
sb = rd('signed_bias.csv')
x = sel(sb, n=100, regime=[R1, R0, 'Control: bottom-10% (r2_0)'])
show('experiments.tex margin/bias: signed bias (points), n=100, nested bootstrap CI (signed_bias.csv)',
     x.pivot_table(index='method_name', columns='regime', values='signed_bias_pts').reset_index())
show('experiments.tex margin/bias: signed bias with CI, prediction-only estimators',
     sel(x, method_name=[IRTR, ANCH, TINY])[['regime', 'method_name', 'signed_bias_pts', 'lo', 'hi']].sort_values(['regime', 'method_name']))
xc = sel(x, method_name=CORR)
print('\n### experiments.tex margin/bias: max |signed bias| of the nine corrected rows: R1 %.3f, R0 %.3f, bottom block %.3f' % tuple(
    xc[xc.regime == r].signed_bias_pts.abs().max() for r in [R1, R0, 'Control: bottom-10% (r2_0)']))

sh = rd('mechanism_shrinkage.csv')
show('experiments.tex margin/bias: slope of signed bias per point of margin / distance from source mean (n=100; organisation-only CI). '
     'R1 and bottom block are single folds, so both regressors coincide',
     sel(sh, models_subset='non-degenerate', n=100, regime=[R1, 'Control: bottom-10% (r2_0)', R0],
         method_name=[IRTR, ANCH, TINY, IRTA, REGS])[['regime', 'method_name', 'regressor', 'slope_bias_pts_per_pt', 'ci_lo', 'ci_hi', 'n_models']]
     .sort_values(['regime', 'method_name', 'regressor']))

md = rd('mechanism_margin_distribution.csv')
show('experiments.tex margin/bias: margin distribution (points), non-degenerate; R1 median/p95, thin-top median/p95',
     sel(md, models_subset='non-degenerate')[['regime', 'n_cells', 'n_benchmarks', 'margin_median', 'margin_p95', 'margin_max', 'share_margin_positive']])

mb = rd('mechanism_margin_bins.csv')
mb = sel(mb, models_subset='non-degenerate', n=100)
show('experiments.tex margin/bias + Fig. 2a,b: ratio and signed bias by margin bin, all regimes and controls pooled (organisation-only CI)',
     sel(mb, regime=ALLP, method_name=[IRTA, REGS, IRTR, ANCH, 'corrected family', 'prediction-only family'])
     [['margin_bin_pts', 'method_name', 'ratio', 'ratio_lo', 'ratio_hi', 'signed_bias_pts', 'bias_lo', 'bias_hi', 'n_test_cells', 'n_benchmarks']]
     .sort_values(['method_name', 'margin_bin_pts']))
x = sel(mb, method_name='Random sample mean')
x = mb[mb.method_name == 'corrected family'][['regime', 'margin_bin_pts', 'n_test_cells', 'n_benchmarks', 'ratio', 'ratio_lo', 'ratio_hi']]
hi = x[x.margin_bin_pts.isin(['(10.0, 20.0]', '(20.0, inf]'])]
tot = hi[hi.regime == ALLP].n_test_cells.sum()
print('\n### experiments.tex margin/bias + Fig. 2 caption: cells in the bins above 10 points; pooled total %d; share of thin_top cells %.2f; '
      'share of R1 top-20%% (post hoc, overlaps R1 top-10%%) %.2f; of R1 top-10%% %.2f' % (
          tot, hi[hi.regime == 'Control: top-10%, weakest-50% sources'].n_test_cells.sum() / tot,
          hi[hi.regime == 'R1 top-20% (post hoc)'].n_test_cells.sum() / tot, hi[hi.regime == R1].n_test_cells.sum() / tot))
show('experiments.tex margin/bias: cells per regime in each bin above 5 points (corrected-family rows)',
     x[x.margin_bin_pts.isin(['(5.0, 10.0]', '(10.0, 20.0]', '(20.0, inf]'])].sort_values(['margin_bin_pts', 'regime']))
fcx = fc[(fc.benchmark == POOL) & (fc.n == 100) & (fc.regime == 'Control: top-10%, weakest-50% sources') & fc.regime_b.isna()]
show('experiments.tex margin/bias: thin-top corrected family ratio over ALL thin-top cells (nested bootstrap; text: 0.93 [0.91,0.95])',
     fcx[['regime', 'quantity', 'value', 'ci_lo', 'ci_hi']])

ms = rd('mechanism_margin_slope.csv')
show('experiments.tex margin/bias: within-benchmark slope of the paired (method - random mean)/baseline per 10 points of margin, R1 top-10%, n=100 '
     '(organisation-only CI)',
     sel(ms, models_subset='non-degenerate', n=100, regime=R1)[['method_name', 'slope_per_10pts_margin', 'ci_lo', 'ci_hi', 'n_benchmarks', 'n_test_cells']])
x = sel(ms, models_subset='non-degenerate', n=100, regime=R1, method_name=CORR8 + [POSTI])
print('\n### experiments.tex margin/bias: slope range over corrected rows (all nine Table-1 rows): %.3f to %.3f; over the 8 family members %.3f to %.3f' % (
    x.slope_per_10pts_margin.min(), x.slope_per_10pts_margin.max(),
    x[x.method_name.isin(CORR8)].slope_per_10pts_margin.min(), x[x.method_name.isin(CORR8)].slope_per_10pts_margin.max()))

# ----------------------------------------------------------------------------------------------------------------
# Experiments: What caps the gain (K1 account, floors, items saved, K2)
acc = rd('account_summary_nondegenerate.csv')
show('experiments.tex caps: median absolute log error of the predicted ratio and with leave-one-benchmark-out recalibration, non-degenerate '
     '(account_summary_nondegenerate.csv; units = test model x n)', acc, nd=4)
x = acc[acc.group.isin([R0, R1])]
print('\n### experiments.tex caps: range of median |log error| over 3 predictors x (R0, R1): %.4f to %.4f; LOBO: %.4f to %.4f; max |LOBO - plain| %.4f' % (
    x.median_abs_log_err.min(), x.median_abs_log_err.max(), x.median_abs_log_err_LOBO_recal.min(), x.median_abs_log_err_LOBO_recal.max(),
    (x.median_abs_log_err - x.median_abs_log_err_LOBO_recal).abs().max()))
acc_all = rd('account_summary.csv')
show('(all test models incl. degenerate, for reference; Fig. 2c uses this pooling)', acc_all[acc_all.group.isin([R0, R1, 'all'])], nd=4)

fl = rd('ceiling_predictor_nondegenerate.csv')
real = sel(P, regime=[R1, R0], n=[50, 100, 200], method=[REGS, REGSF, REGPC, PRESF]).copy()
mapn = {REGS: 'reg_s', REGSF: 'reg_sf', REGPC: 'reg_pca5', PRESF: 'pre_sf'}
real['mid'] = real.method.map(mapn)
fx = fl.rename(columns={'method': 'mid'})
show('experiments.tex caps / intro: realised ratio (bootstrap_summary, nested) vs predictor floor sqrt(1-rho2) (ceiling_predictor_nondegenerate; '
     'pre_sf has no floor of its own)',
     real.merge(fx[['regime', 'n', 'mid', 'ratio_floor']], on=['regime', 'n', 'mid'], how='left')
     [['regime', 'n', 'method', 'ratio_to_random', 'ratio_floor']].sort_values(['regime', 'method', 'n']), nd=4)

for meth in [PRESF, IRTA, REGSF, IRTR, 'Anchor points']:
    x = bs[(bs.regime == R1) & (bs.method == meth) & (bs.n == 100)]
    show('experiments.tex caps / abstract: items saved, ' + meth + ', n=100, R1 (nested CI; pooled = mean over benchmarks of per-benchmark values)',
         x[['benchmark', 'ratio_to_random', 'n_eff_over_n', 'items_saved_frac', 'items_saved_frac_lo', 'items_saved_frac_hi']].sort_values('benchmark'))
x = bs[(bs.regime == R1) & (bs.method == PRESF) & bs.n.isin([50, 100]) & (bs.benchmark != POOL)]
print('\n### abstract / experiments.tex caps: per-benchmark items saved of the pre-stratified frontier design: min and max (n=50, n=100)')
for n in [50, 100]:
    y = x[x.n == n].sort_values('items_saved_frac')
    print('n=%d  min %s %.3f   max %s %.3f' % (n, y.benchmark.iloc[0], y.items_saved_frac.iloc[0], y.benchmark.iloc[-1], y.items_saved_frac.iloc[-1]))
chk = rd('mechanism_items_saved_check.csv')
show('experiments.tex caps: items-saved check (formula n_eff/n vs interpolated from the ratio-vs-n curve), R1 n=100', sel(chk, regime=R1, n=100))

dg = rd('diagnostic_summary_nondegenerate.csv')
show('experiments.tex caps: source-only diagnostic, pooled over folds (Spearman, all folds; diagnostic_summary_nondegenerate.csv, organisation-only CI)',
     sel(dg, predictor=['s', 'sf'], scope='all folds'))
k2 = rd('mechanism_k2_org_bootstrap.csv')
show('experiments.tex caps: K2 within benchmark (benchmark means removed), non-degenerate, all folds; spearman_top = diagnostic (strongest-10% pseudo-test), '
     'spearman_rand = control; CI = percentile CI of org bootstrap (sits at the edge, see *_boot_mean and diff_basic_*)',
     sel(k2, subset='non-degenerate', predictor=['s', 'sf'], scope=k2.scope.iloc[0]).drop(columns=['subset']))
show('experiments.tex caps: K2 within benchmark, non-degenerate, other scopes (solve-rate predictor)',
     sel(k2, subset='non-degenerate', predictor='s').drop(columns=['subset']))

# ----------------------------------------------------------------------------------------------------------------
# Experiments: Intervals and ranking
cv = rd('coverage.csv')
cv = sel(cv, n=100, regime=[R1, R0], models_subset='non-degenerate')
t = cv.pivot_table(index='method_name', columns='regime', values=['cov95', 'cov95_lo', 'cov95_hi'])
t.columns = ['%s | %s' % (a, b) for a, b in t.columns]
t['abs diff R1-R0'] = (t['cov95 | ' + R1] - t['cov95 | ' + R0]).abs()
show('experiments.tex intervals: coverage of nominal 95% intervals, n=100 (nested bootstrap Wilson-type CI), R1 and R0', t.reset_index())
print('\n### experiments.tex intervals: coverage rows whose 95%% interval excludes 0.95 at R1: %s' % ', '.join(
    cv[(cv.regime == R1) & ((cv.cov95_hi < .95) | (cv.cov95_lo > .95))].method_name.tolist()))
show('(interval type and nominal 90% for reference) coverage R1 n=100',
     cv[cv.regime == R1][['method_name', 'interval', 'cov95', 'cov95_lo', 'cov95_hi', 'cov90']])

pm = rd('pairwise_mdd.csv')
pg = rd('pairwise_by_gap.csv')
x = pm[pm.n == 100]
show('experiments.tex ranking / Table A4: paired difference in pairwise accuracy vs random mean, n=100 (organisation-only CI); MDD = 2.8 SE',
     x[['method_name', 'gap_bin', 'pairs', 'acc_method', 'acc_random_mean', 'diff', 'diff_lo', 'diff_hi', 'se', 'mdd_80pct_power']], nd=4)
rows = []
for m in x.method_name.unique():
    y = x[x.method_name == m]
    rows.append(dict(method=m, diff_min=y['diff'].min(), diff_max=y['diff'].max(), mdd_max=y.mdd_80pct_power.max(),
                     any_bin_ci_wholly_above_0=bool((y.diff_lo > 0).any()), n_bins_ci_wholly_below_0=int((y.diff_hi < 0).sum())))
show('experiments.tex ranking: summary per method over gap bins, n=100 (text: reg_sf and IRT+corr diff within +-0.002, MDD <= 0.007; pre_sf MDD <= 0.014). '
     'Only these six methods are in pairwise_mdd.csv / pairwise_by_gap.csv', pd.DataFrame(rows), nd=4)
rm = pg[pg.method_name == 'Random sample mean'].copy()
rm['abs_gap'] = (rm.accuracy - rm.closed_form).abs()
print('\n### experiments.tex ranking: random mean, max |empirical - closed form| over gap bins: n=100 %.4f; all n %.4f (by n: %s)' % (
    rm[rm.n == 100].abs_gap.max(), rm.abs_gap.max(), ', '.join('%d:%.4f' % (k, v) for k, v in rm.groupby('n').abs_gap.max().items())))
ag = pg.assign(abs_gap=(pg.accuracy - pg.closed_form).abs())
show('experiments.tex ranking: max |accuracy - closed form| by method, n=100 (the closed form is the sample-mean one, so only the random mean and '
     'estimators with the same SE should agree)', ag[ag.n == 100].groupby('method_name').abs_gap.max().reset_index(), nd=4)

# ----------------------------------------------------------------------------------------------------------------
# Experiments: Design choices (ablation grid, non-degenerate, organisation-only CIs) and Neyman allocation
ab = rd('ablation_grid_nondegenerate.csv')
a1 = ab[(ab.regime == R1) & (ab.n == 100)].set_index('method')
show('experiments.tex design choices / Table 2: ablation grid, R1 top-10%, n=100 (non-degenerate; organisation-only CI; ratio = ratio of mean MAEs)',
     ab[(ab.regime == R1) & ab.n.isin([50, 100])][['n', 'method', 'design', 'covariate', 'strata', 'mae', 'ratio_to_random', 'diff_vs_regression_same_cov',
                                                  'diff_vs_regression_same_cov_lo', 'diff_vs_regression_same_cov_hi', 'diff_vs_unsmoothed']]
     .sort_values(['n', 'method']))
rows = []
for n in [50, 100]:
    a = ab[(ab.regime == R1) & (ab.n == n)].set_index('method')
    for lab, m, base in [('pre sf: K=n/10 minus K=n/5', 'pre:sf:10', 'pre:sf'), ('pre sf: K=n/2 minus K=n/5', 'pre:sf:2', 'pre:sf'),
                         ('pre s: K=n/10 minus K=n/5', 'pre:s:10', 'pre:s'), ('pre s: K=n/2 minus K=n/5', 'pre:s:2', 'pre:s'),
                         ('post sf: K=n/10 minus K=n/5', 'post:sf:10', 'post:sf'), ('post sf: K=n/2 minus K=n/5', 'post:sf:2', 'post:sf'),
                         ('pre sf window 10% minus 20%', 'pre:sf10', 'pre:sf'), ('pre sf window 40% minus 20%', 'pre:sf40', 'pre:sf'),
                         ('reg sf window 10% minus 20%', 'reg:sf10', 'reg:sf'), ('reg sf window 40% minus 20%', 'reg:sf40', 'reg:sf'),
                         ('post:s -> postiso:s (isotonic)', 'postiso:s', 'post:s'), ('postiso:s minus reg:s', 'postiso:s', 'reg:s'),
                         ('pre:sf minus reg:sf', 'pre:sf', 'reg:sf')]:
        rows.append(dict(n=n, comparison=lab, mae_a=a.loc[m, 'mae'], mae_b=a.loc[base, 'mae'], mae_diff=a.loc[m, 'mae'] - a.loc[base, 'mae']))
show('experiments.tex design choices: MAE differences (points) read from the ablation grid, R1 top-10%', pd.DataFrame(rows))
x = ab[(ab.regime == R1) & ab.method.str.startswith(('pre:', 'preiso:')) & (ab.n == 100)]
print('\n### experiments.tex design choices: max |pre vs preiso| MAE difference over the proportional-allocation designs at n=100: %.2e' % max(
    abs(a1.loc[m, 'mae'] - a1.loc[m.replace('pre:', 'preiso:'), 'mae']) for m in a1.index if m.startswith('pre:') and m.replace('pre:', 'preiso:') in a1.index))
main_r = P[(P.regime == R1) & (P.n == 100)].set_index('method')
print('\n### appendix Table 2 caption: ablation draws vs main run (n=100, R1): MAE rand_mean ablation %.4f main %.4f; reg:s %.4f vs %.4f; post:s %.4f vs %.4f; '
      'pre:sf %.4f vs %.4f; pre:s %.4f vs %.4f' % (
          a1.loc['rand_mean', 'mae'], main_r.loc['Random sample mean', 'mae'], a1.loc['reg:s', 'mae'], main_r.loc[REGS, 'mae'],
          a1.loc['post:s', 'mae'], main_r.loc[POST, 'mae'], a1.loc['pre:sf', 'mae'], main_r.loc[PRESF, 'mae'], a1.loc['pre:s', 'mae'], main_r.loc[PRES, 'mae']))

ny = rd('neyman_allocation_nondegenerate.csv')
show('experiments.tex design choices: Neyman-type allocation (post hoc), n=100 (organisation-only CI): difference in MAE (points) vs proportional allocation '
     'on the same covariate and vs regression',
     ny[(ny.n == 100) & ny.method.isin(['ney:s', 'ney:sf', 'neyiso:s', 'neyiso:sf'])]
     [['regime', 'method', 'covariate', 'mae', 'diff_vs_proportional_allocation', 'diff_vs_proportional_allocation_lo', 'diff_vs_proportional_allocation_hi',
       'diff_vs_regression_same_cov', 'diff_vs_regression_same_cov_lo', 'diff_vs_regression_same_cov_hi']].sort_values(['regime', 'method']))

# ----------------------------------------------------------------------------------------------------------------
# Account (account.tex): degenerate MATH Lvl 5 models
fd = rd('family_contrasts_by_subset.csv')
show('account.tex (iii): openllm_math DEGENERATE models (298 of 428), R0, n=100: family mean ratios (nested CI). Per-method MAE of these models '
     '(bootstrap_summary_by_subset.csv, cell_metrics.parquet) is NOT in the release directory, so "every method below one point" cannot be checked',
     fd[(fd.benchmark == 'openllm_math') & (fd.models_subset == 'degenerate') & (fd.n == 100) & fd.regime_b.isna()][['regime', 'quantity', 'value', 'ci_lo', 'ci_hi']])
ce = rd('ceiling.csv')
z = ce[(ce.bench == 'openllm_math') & (ce.regime == R0) & (ce.n == 100)].set_index('subset')
if {'all', 'non-degenerate'} <= set(z.index):
    nd_, na_ = z.loc['non-degenerate', 'models'], z.loc['all', 'models']
    deg = (z.loc['all', 'rand_mae'] * na_ - z.loc['non-degenerate', 'rand_mae'] * nd_) / (na_ - nd_)
    print('\n### account.tex (iii): random-mean MAE of the degenerate MATH models, R0, n=100, DERIVED from ceiling.csv rand_mae (all %d models %.3f, non-degenerate %d '
          'models %.3f): %.3f points' % (na_, z.loc['all', 'rand_mae'], nd_, z.loc['non-degenerate', 'rand_mae'], deg))
fsub = fd[(fd.models_subset == 'degenerate') & (fd.n == 100) & fd.regime_b.isna() & (fd.regime == R0) & (fd.quantity == 'r_corrected_mean')]
show('account.tex (iii): corrected-family ratio on the degenerate models, all benchmarks with such models', fsub[['benchmark', 'regime', 'value', 'ci_lo', 'ci_hi']])

# ----------------------------------------------------------------------------------------------------------------
# Margin and bias (experiments.tex): post hoc margin-matched contrasts and ceiling check (data-v0.3)
mm = rd('margin_matched_bins.csv')
mm = mm[mm.bench.astype(str).str.startswith('ALL') & (mm.quantity == 'corrected family') & (mm.models_subset == 'non-degenerate') & (mm.bin_scheme == 'fine')]
show('experiments.tex margin: corrected-family ratio by margin bin, headline (nested) CI, non-degenerate (regime, n, bin, ratio, CI, verdict, cells, benchmarks)',
     mm[mm.margin_bin_pts.isin(['(5.0, 10.0]', '(10.0, 20.0]', '(20.0, inf]'])][
         ['regime', 'n', 'margin_bin_pts', 'ratio', 'ratio_lo', 'ratio_hi', 'verdict_095', 'n_test_cells', 'n_benchmarks']].sort_values(['regime', 'n', 'margin_bin_pts']))
mc = rd('margin_matched_contrasts.csv')
mc = mc[mc.bench.astype(str).str.startswith('ALL') & (mc.quantity == 'corrected family') & (mc.models_subset == 'non-degenerate') & (mc.n == 100) & (mc.bin_scheme == 'fine')]
show('experiments.tex margin: matched-bin contrast, R1 minus thin_top (post hoc, nested CI), corrected family, n=100',
     mc[['regime_a', 'margin_bin_pts', 'ratio_a', 'ratio_b', 'diff_a_minus_b', 'diff_lo', 'diff_hi', 'cells_a', 'cells_b', 'n_benchmarks']])
cp = rd('ceiling_paired_thin_top.csv')
cp = cp[cp.bench.astype(str).str.startswith('ALL') & (cp.models_subset == 'non-degenerate') & (cp.response.isin(['rho2_s', 'ratio_reg_s']))]
show('experiments.tex margin: same 279 test models, thin_top minus R1 (post hoc, organisation bootstrap): change of rho2 and of the ratio of regression on the solve rate; '
     'change in the share of solved items no source solves, and its Spearman correlation with the change in each response', cp[['response', 'quantity', 'value', 'lo', 'hi', 'n_models']])
cb = rd('ceiling_by_regime.csv')
show('experiments.tex margin: mean share of solved items that no source solves, by regime (non-degenerate, solve-rate predictor rows)',
     cb[cb.bench.astype(str).str.startswith('ALL') & (cb.models_subset == 'non-degenerate') & (cb.predictor == 'rho2_s') & (cb.quantity == 'mean_unique_share')]
     [['regime', 'value', 'lo', 'hi', 'n_models']])
