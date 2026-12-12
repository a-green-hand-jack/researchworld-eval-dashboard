"""Write paper/numbers.tex: every in-text number of the Results sections, as a macro computed from the
per-cell summary files of the analysis (results/summary/*.csv).

usage: python3 make_numbers.py RESULTS_SUMMARY_DIR [TABLES_DIR] > numbers.tex
"""
import sys
import numpy as np
import pandas as pd

D = sys.argv[1].rstrip('/') + '/'
T = (sys.argv[2] if len(sys.argv) > 2 else '../tables').rstrip('/') + '/'
out = []


def mac(name, val, fmt):
    out.append('\\newcommand{\\%s}{%s}' % (name, fmt.format(val)))


def f2(name, v): mac(name, v, '{:.2f}')
def f1(name, v): mac(name, v, '{:.1f}')
def f3(name, v): mac(name, v, '{:.3f}')
def i(name, v): mac(name, int(v), '{:d}')


# ---------------------------------------------------------------- C1 (SD scale r = sqrt(n Var / (sigma_eff^2 L)))
c = pd.read_csv(D + 'c1_cells.csv')
ver = c[((c.estimator == 'reg_frac') & (c.outcome == 'lin0')) | ((c.estimator == 'reg_count') & (c.outcome == 'cnt0'))]
lin1 = c[(c.estimator == 'reg_frac') & (c.outcome == 'lin1')]
nsbm = lin1[lin1.graph != 'SBM']
sbm = lin1[lin1.graph == 'SBM']
sweeps = ['deg', 'n_fixed_deg', 'n_growing_deg']

m = ver.groupby(['estimator', 'graph', 'sweep']).r_rmse.mean()
f2('cOneVerLo', m.min()); f2('cOneVerHi', m.max())
m2 = nsbm.groupby(['graph', 'sweep']).r_rmse.mean()
f2('cOneNsbmLo', m2.min()); f2('cOneNsbmHi', m2.max())
f2('cOneCellLo', ver.r_rmse.min()); f2('cOneCellHi', ver.r_rmse.max())
i('cOneVerCells', len(ver)); i('cOneVerPass', ver.holds.sum())
fail = ver[~ver.holds]
i('cOneVerFail', len(fail))
f2('cOneFailLo', (fail.r_rmse - 1).abs().min()); f2('cOneFailHi', (fail.r_rmse - 1).abs().max())
for s, nm in zip(sweeps, ['Deg', 'NFixed', 'NGrow']):
    f2('cOneSbm' + nm, sbm[sbm.sweep == s].r_rmse.mean())
f2('cOneSbmMax', sbm.r_rmse.max())
d = sbm[sbm.sweep == 'deg'].groupby('nom_deg').r_rmse.mean()
f2('cOneSbmDegLo', d.iloc[0]); f2('cOneSbmDegHi', d.iloc[-1])
i('cOneSbmDegLoD', d.index[0]); i('cOneSbmDegHiD', d.index[-1])
i('cOneNsbmCells', len(nsbm)); i('cOneNsbmPass', nsbm.holds.sum())
i('cOneSbmCells', len(sbm)); i('cOneSbmPass', sbm.holds.sum())
z = c[(c.estimator == 'reg_frac') & (c.outcome == 'lin0') & (c.graph == 'SBM')]
f2('cOneSbmZeroLo', z.r_rmse.min()); f2('cOneSbmZeroHi', z.r_rmse.max())
f2('cOneSbmZeroMean', z.r_rmse.mean())
f2('cOneRealised', (c.L_realised / c.L_law).mean())

# ---------------------------------------------------------------- C2 (est - GATE)
e = pd.read_csv(D + 'c2_exact_e2_bias.csv')
rf = e[e.estimator == 'reg_frac']
q = rf[rf.form == 'quad']
i('cTwoAllCells', len(rf)); i('cTwoAllPass', rf['pass'].sum())
i('cTwoAllDec', rf.decidable.sum()); i('cTwoAllDecPass', rf[rf.decidable]['pass'].sum())
i('cTwoQuadCells', len(q)); i('cTwoQuadPass', q['pass'].sum())
i('cTwoQuadDec', q.decidable.sum())
i('cTwoClosedPass', q.pass_closed.sum())
fq = q[~q['pass']]
f1('cTwoQuadFailZLo', fq.z.min()); f1('cTwoQuadFailZHi', fq.z.max())
i('cTwoNforms', rf.form.nunique())
i('cTwoNmin', e.n.min()); i('cTwoNmax', e.n.max())
i('cTwoDmax', round(e.mean_deg.max()))
for fm, nm in [('sat', 'Sat'), ('convex', 'Convex'), ('thresh', 'Thresh')]:
    g = rf[rf.form == fm]
    i('cTwo%sCells' % nm, len(g)); i('cTwo%sPass' % nm, g['pass'].sum()); i('cTwo%sDec' % nm, g.decidable.sum())
rc = e[e.estimator == 'reg_count']
i('cTwoCountCells', len(rc)); i('cTwoCountPass', rc['pass'].sum())

b = pd.read_csv(D + 'c2_bounded_in_d_e2_bias.csv')
bl = b[(b.estimator == 'reg_frac') & b.form.isin(['quad', 'sat', 'convex', 'linear'])]
i('cTwoBoundCells', len(bl)); i('cTwoBoundOk', bl.sup_ok.sum()); i('cTwoBoundAll', bl.all_d_pass.sum())
f2('cTwoBoundSupEmp', bl.sup_emp.max()); f2('cTwoBoundSupExact', bl.sup_exact.max())
bs = pd.read_csv(D + 'c2_bounded_in_d_e2b_step.csv')
bsl = bs[(bs.estimator == 'reg_frac') & bs.form.isin(['quad', 'sat', 'convex', 'linear'])]
i('cTwoBoundStepCells', len(bsl)); i('cTwoBoundStepOk', bsl.sup_ok.sum())
f2('cTwoBoundStepSupEmp', bsl.sup_emp.max()); f2('cTwoBoundStepSupExact', bsl.sup_exact.max())
i('cTwoBoundStepZero', ((bsl.sup_exact.abs() < 1e-9) & ~bsl.sup_ok).sum())

v = pd.read_csv(D + 'c2_vs_d_pooled_e2b_step.csv')
t = v[(v.estimator == 'reg_frac') & (v.form == 'thresh') & (v.par == 0.5) & (v.p == 0.5)]
for gname in ['ER', 'BA']:
    x = t[t.graph == gname].sort_values('dnom')
    nm = gname
    f2('cTwoStep%sLo' % nm, x.bias.iloc[0]); f2('cTwoStep%sHi' % nm, x.bias.iloc[-1])
    f2('cTwoStepExact%sLo' % nm, x.exact.iloc[0]); f2('cTwoStepExact%sHi' % nm, x.exact.iloc[-1])
i('cTwoStepDlo', x.dnom.iloc[0]); i('cTwoStepDhi', x.dnom.iloc[-1])
i('cTwoStepR', x.R.iloc[0])
tt = v[(v.estimator == 'reg_frac') & (v.form == 'thresh')]
i('cTwoStepAllPts', len(tt)); i('cTwoStepAllPass', tt['pass'].sum())
# plateau: |p - t| >= 0.15 at the largest d, where the exact bias is -Gamma(g(1)-g(0)) = -1
pl = tt[(tt.dnom == tt.dnom.max()) & ((tt.p - tt.par).abs() > 0.149)]
f2('cTwoPlateauLo', pl.bias.min()); f2('cTwoPlateauHi', pl.bias.max())
i('cTwoPlateauPts', len(pl))
# step at t = p: bias at d=4 and d=128 over the four graph x (t, p) pairs
tp = tt[(tt.par == tt.p) | ((tt.par == 0.5) & (tt.p == 0.5))]
tp = tp[tp.p.isin([0.3, 0.5]) & (tp.par == tp.p)]
f2('cTwoStepMatchHiLo', tp[tp.dnom == tp.dnom.max()].bias.min())
f2('cTwoStepMatchHiHi', tp[tp.dnom == tp.dnom.max()].bias.max())

fl = pd.read_csv(D + 'c2_floor_in_n_e2_bias.csv')
i('cTwoFloorCells', len(fl)); i('cTwoFloorOk', fl.floor_ok.sum())
f1('cTwoFloorSdLo', fl.sd_ratio.min()); f1('cTwoFloorSdHi', fl.sd_ratio.max())
i('cTwoFloorNlo', fl.n_lo.iloc[0]); i('cTwoFloorNhi', fl.n_hi.iloc[0])


# ---------------------------------------------------------------- C1 departures (e1c_departure, alpha_sd = 0 unless block)
dp = pd.read_csv(D + 'c1_departure_by.csv')
dp = dp[(dp.grid == 'e1c_departure') & (dp.estimator == 'reg_frac')]
cs = dp[(dp.design != 'bern') & (dp.form == 'linear') & (dp.alpha_sd == 0)]
f2('cOneDepCsLinLo', cs.mean_r_rmse.min()); f2('cOneDepCsLinHi', cs.mean_r_rmse.max())
bn = dp[(dp.design == 'bern') & dp.form.isin(['quad', 'sat', 'thresh']) & (dp.alpha_sd == 0)]
f2('cOneDepBernNlLo', bn.mean_r_rmse.min()); f2('cOneDepBernNlHi', bn.mean_r_rmse.max())
cn = dp[(dp.design != 'bern') & dp.form.isin(['quad', 'sat', 'thresh'])]
f2('cOneDepCsNlLo', cn.mean_r_rmse.min()); f2('cOneDepCsNlHi', cn.mean_r_rmse.max())
f2('cOneDepCsNlOutLo', cn[cn.mean_r_rmse > 1.1].mean_r_rmse.min())
i('cOneDepCsNlGroups', len(cn)); i('cOneDepCsNlOut', (cn.mean_r_rmse > 1.1).sum())
blk = dp[(dp.fam == 'SBM') & (dp.form == 'linear') & (dp.alpha_sd > 0)]
f2('cOneDepBlockBern', blk[blk.design == 'bern'].mean_r_rmse.iloc[0])
f2('cOneDepBlockCsLo', blk[blk.design != 'bern'].mean_r_rmse.min()); f2('cOneDepBlockCsHi', blk[blk.design != 'bern'].mean_r_rmse.max())
f2('cOneDepHetLo', dp[(dp.form == 'linear') & (dp.alpha_sd > 0) & (dp.fam != 'SBM') & (dp.design == 'bern')].mean_r_rmse.min())
f2('cOneDepHetHi', dp[(dp.form == 'linear') & (dp.alpha_sd > 0) & (dp.fam != 'SBM') & (dp.design == 'bern')].mean_r_rmse.max())

# ---------------------------------------------------------------- C0 (Table 1: ER, n = 5000, p = 0.3; tables/table1_cells.csv)
t1 = pd.read_csv(T + 'table1_cells.csv').set_index(['estimator', 'outcome'])
def T1(est, oc, col): return t1.loc[(est, oc), col]
f2('cZeroDimBias', abs(T1('dim', 'lin', 'bias')))
for oc, nm in [('lin', 'Lin'), ('quad_b1', 'Quad'), ('thresh0.5', 'Step')]:
    f2('cZeroPool%sBias' % nm, T1('reg_frac', oc, 'bias'))
    f2('cZeroPool%sSd' % nm, T1('reg_frac', oc, 'sd'))
    f2('cZeroPool%sRmse' % nm, T1('reg_frac', oc, 'rmse'))
    f2('cZeroPool%sCov' % nm, T1('reg_frac', oc, 'cov'))
    f2('cZeroOrF%sRmse' % nm, T1('oracle_form', oc, 'rmse'))
    f2('cZeroOrF%sBias' % nm, T1('oracle_form', oc, 'bias'))
    f2('cZeroChin%sSd' % nm, T1('chin_frac', oc, 'sd'))
    f2('cZeroChin%sCov' % nm, T1('chin_frac', oc, 'cov'))
f2('cZeroOrEQuadBias', T1('oracle_exposure', 'quad_b1', 'bias'))
f2('cZeroPolyTwoStepBias', T1('reg_poly2', 'thresh0.5', 'bias')); f2('cZeroPolyTwoStepCov', T1('reg_poly2', 'thresh0.5', 'cov'))
f2('cZeroPolyTwoQuadRmse', T1('reg_poly2', 'quad_b1', 'rmse')); f2('cZeroPolyTwoQuadCov', T1('reg_poly2', 'quad_b1', 'cov'))
f2('cZeroPolyTwoLinSd', T1('reg_poly2', 'lin', 'sd'))
f2('cZeroHuStepRmse', T1('hu', 'thresh0.5', 'rmse')); f2('cZeroHuLinRmse', T1('hu', 'lin', 'rmse'))
f2('cZeroYuQuadBias', T1('yu', 'quad_b1', 'bias')); f2('cZeroYuLinSd', T1('yu', 'lin', 'sd'))
i('cZeroR', T1('reg_frac', 'lin', 'R')); i('cZeroK', T1('reg_frac', 'lin', 'k'))

# ---------------------------------------------------------------- C3 (paired map; a pair listed twice keeps the row with more pairs)
m3 = pd.read_csv(D + 'c3_paired_e3_map.csv')
m3 = m3[m3.A == 'reg_frac'].sort_values('n_pairs').drop_duplicates(['graph', 'design', 'p', 'outcome', 'A', 'B'], keep='last')
for B, des, nm in [('chin_frac', 'bern', 'ChinB'), ('chin_frac', 'cluster', 'ChinC'), ('hu', 'bern', 'Hu'),
                   ('hajek_1', 'cluster', 'Hajek'), ('dim', 'bern', 'Dim'), ('oracle_form', 'bern', 'OrF')]:
    q = m3[(m3.B == B) & (m3.design == des)]
    i('cThree%sTiles' % nm, len(q))
    i('cThree%sWin' % nm, (q.verdict == 'A_wins').sum()); i('cThree%sLose' % nm, (q.verdict == 'A_loses').sum())
    i('cThree%sTie' % nm, (q.verdict == 'tie').sum()); i('cThree%sSame' % nm, (q.verdict == 'identical').sum())
    l = q[q.verdict == 'A_loses']
    if len(l):
        f2('cThree%sLoseLo' % nm, l.ratio_rmse.min()); f2('cThree%sLoseHi' % nm, l.ratio_rmse.max())
    w = q[q.verdict == 'A_wins']
    f2('cThree%sWinLo' % nm, w.ratio_rmse.min()); f2('cThree%sWinHi' % nm, w.ratio_rmse.max())
for B, des, nm in [('chin_frac', 'bern', 'ChinB'), ('chin_frac', 'cluster', 'ChinC')]:   # wins/losses outside the 5% equivalence band
    q = m3[(m3.B == B) & (m3.design == des)]
    i('cThree%sWinBand' % nm, ((q.verdict == 'A_wins') & (q.ratio_rmse < 0.95)).sum())
    i('cThree%sLoseBand' % nm, ((q.verdict == 'A_loses') & (q.ratio_rmse > 1.05)).sum())
pairs = [('chin_frac', 'bern'), ('chin_frac', 'cluster'), ('hu', 'bern'), ('hajek_1', 'cluster'), ('dim', 'bern'), ('oracle_form', 'bern')]
qa = m3[[(b, d) in pairs for b, d in zip(m3.B, m3.design)]]
qd = qa[qa.verdict.isin(['A_wins', 'A_loses'])]
i('cThreeDecided', len(qd)); i('cThreeDecidedBand', qd.ratio_rmse.between(0.95, 1.05).sum()); i('cThreeAllTiles', len(qa))
q = m3[(m3.B == 'chin_frac') & (m3.design == 'bern')]
for pv, nm in [(0.1, 'One'), (0.3, 'Three'), (0.5, 'Five')]:
    r = q[q.p == pv]
    i('cThreeChinBp%sTiles' % nm, len(r)); i('cThreeChinBp%sWin' % nm, (r.verdict == 'A_wins').sum())
    i('cThreeChinBp%sLose' % nm, (r.verdict == 'A_loses').sum()); i('cThreeChinBp%sTie' % nm, (r.verdict == 'tie').sum())
q = m3[(m3.B == 'chin_frac') & (m3.design == 'cluster') & (m3.verdict == 'A_loses')]
i('cThreeChinCCurved', q.outcome.isin(['quad1', 'quad-1', 'sat4', 'convex4']).sum())
f2('cThreeChinBLoseHiPct', 100 * (m3[(m3.B == 'chin_frac') & (m3.design == 'bern') & (m3.verdict == 'A_loses')].ratio_rmse.max() - 1))
i('cThreeChinBLoseSbm', ((m3.B == 'chin_frac') & (m3.design == 'bern') & (m3.verdict == 'A_loses') & (m3.graph == 'SBM')).sum())
q = m3[(m3.B == 'dim') & (m3.verdict == 'A_loses')]
i('cThreeDimLoseCurved', q.outcome.isin(['thresh0.5', 'sat4']).sum())
q = m3[(m3.B == 'hajek_1')]
f2('cThreeHajekFullLo', 100 * q.ht_share_full_T.min()); f2('cThreeHajekFullHi', 100 * q.ht_share_full_T.max())
i('cThreeNp', m3.n_pairs.max())

# ---------------------------------------------------------------- C4 (SBM, p = 0.3, pooled regression, estimate defined in >= 95% of replications)
c4 = pd.read_csv(D + 'c4_vs_bernoulli.csv')
c4 = c4[(c4.estimator == 'reg_frac') & (c4.p == 0.3)].copy()
c4['rr'] = c4.rmse / c4.rmse_B
full = c4[c4.frac_defined >= 0.95]
low = full[(full.config == 'cluster_k') & (full.cut_frac < 0.35)]
high = c4[(c4.config == 'cluster_k') & (c4.cut_frac > 0.8)]
sat = c4[c4.config == 'sat']
for oc, nm in [('quad_b1', 'Quad'), ('sat4', 'Sat'), ('thresh0.5', 'Step'), ('lin', 'Lin')]:
    a = low[low.outcome == oc]
    i('cFour%sLowN' % nm, len(a))
    f2('cFour%sLowBiasLo' % nm, a.abs_bias_ratio.min()); f2('cFour%sLowBiasHi' % nm, a.abs_bias_ratio.max())
    f2('cFour%sLowRmseLo' % nm, a.rr.min()); f2('cFour%sLowRmseHi' % nm, a.rr.max())
    i('cFour%sLowCuts' % nm, a.cuts_bias.sum())
    b = high[high.outcome == oc]
    i('cFour%sHighN' % nm, len(b))
    f2('cFour%sHighRmseLo' % nm, b.rr.min()); f2('cFour%sHighRmseHi' % nm, b.rr.max())
    f2('cFour%sHighBiasLo' % nm, b.abs_bias_ratio.min()); f2('cFour%sHighBiasHi' % nm, b.abs_bias_ratio.max())
    s = sat[sat.outcome == oc]
    i('cFour%sSatN' % nm, len(s))
    f2('cFour%sSatBiasLo' % nm, s.abs_bias_ratio.min()); f2('cFour%sSatBiasHi' % nm, s.abs_bias_ratio.max())
    f2('cFour%sSatRmseLo' % nm, s.rr.min()); f2('cFour%sSatRmseHi' % nm, s.rr.max())
    i('cFour%sSatCuts' % nm, s.cuts_bias.sum()); i('cFour%sSatRaises' % nm, s.raises_bias.sum())
f2('cFourDefMin', 100 * c4[c4.config == 'cluster_k'].frac_defined.min())
from scipy.stats import spearmanr
qq = c4[(c4.config == 'cluster_k') & (c4.outcome == 'quad_b1') & (c4.frac_defined >= 0.95)]
f2('cFourQuadSpBias', spearmanr(qq.cut_frac, qq.abs_bias_ratio)[0]); f2('cFourQuadSpRmse', spearmanr(qq.cut_frac, qq.rr)[0])
i('cFourQuadSpN', len(qq))
f2('cFourNoisyQuadBiasLo', c4[(c4.config == 'cluster_noise') & (c4.outcome == 'quad_b1')].abs_bias_ratio.min())
f2('cFourNoisyQuadBiasHi', c4[(c4.config == 'cluster_noise') & (c4.outcome == 'quad_b1')].abs_bias_ratio.max())

# wide-spread saturation arm (e4b_wide): two-point levels 0.1/0.9 (satw) and uniform levels (satu), k = 20, 100; median over the four h
c4['k'] = c4.cfg.str.extract(r'k(\d+)')[0].astype(int)
c4['below1'] = (c4.dlog_rmse + 2 * c4.dlog_rmse_se) < 0
for arm, an in [('sat_satw', 'W'), ('sat_satu', 'U')]:
    for k, kn in ((20, 'Few'), (100, 'Many')):
        for oc, nm in [('quad_b1', 'Quad'), ('sat4', 'Sat'), ('thresh0.5', 'Step')]:
            a = c4[(c4.config == arm) & (c4.k == k) & (c4.outcome == oc)]
            i('cFour%s%s%sN' % (an, kn, nm), len(a))
            f2('cFour%s%s%sBiasMed' % (an, kn, nm), a.abs_bias_ratio.median())
            f2('cFour%s%s%sBiasLo' % (an, kn, nm), a.abs_bias_ratio.min()); f2('cFour%s%s%sBiasHi' % (an, kn, nm), a.abs_bias_ratio.max())
            i('cFour%s%s%sCuts' % (an, kn, nm), a.cuts_bias.sum()); i('cFour%s%s%sRaises' % (an, kn, nm), a.raises_bias.sum())
            f2('cFour%s%s%sRmseLo' % (an, kn, nm), a.rr.min()); f2('cFour%s%s%sRmseHi' % (an, kn, nm), a.rr.max())
            i('cFour%s%s%sBelow' % (an, kn, nm), a.below1.sum())
wd = c4[c4.config.isin(['sat_satw', 'sat_satu']) & c4.outcome.isin(['quad_b1', 'sat4'])]
f2('cFourWideSmoothRmseLo', wd.rr.min()); f2('cFourWideSmoothRmseHi', wd.rr.max()); i('cFourWideSmoothBelow', wd.below1.sum()); i('cFourWideSmoothN', len(wd))
wt = c4[(c4.config == 'sat_satw') & (c4.outcome == 'thresh0.5')]
f2('cFourWStepBiasLo', wt.abs_bias_ratio.min()); f2('cFourWStepBiasHi', wt.abs_bias_ratio.max()); i('cFourWStepRaises', wt.raises_bias.sum()); i('cFourWStepN', len(wt))
pw = pd.read_csv(D + 'c4_pooled.csv')
pw = pw[(pw.estimator == 'reg_frac') & pw.config.isin(['sat_satw', 'sat_satu']) & (pw.outcome == 'lin0') & (pw.p == 0.3)]
f2('cFourWideVarLo', pw.r_L.min()); f2('cFourWideVarHi', pw.r_L.max()); f2('cFourWideVarMean', pw.r_L.mean()); i('cFourWideVarN', len(pw))
f2('cFourWideLevelSdLo', pw.level_sd.min()); f2('cFourWideLevelSdHi', pw.level_sd.max())
f2('cFourWideLevelSdUHi', pw[pw.config == 'sat_satu'].level_sd.max())
ir = pd.read_csv(D + 'c4_instance_ratios.csv')
ir = ir[(ir.config == 'sat_satw') & (ir.p == 0.3) & (ir.k_req == 20)]
for oc, nm in [('quad_b1', 'Quad'), ('sat4', 'Sat')]:
    a = ir[ir.outcome == oc]
    i('cFourWFewInst%sBelow' % nm, (a.abs_bias_ratio < 1).sum()); i('cFourWFewInst%sN' % nm, len(a))

# association of the bias ratio with the share of units whose exposure is above 0.8 (c4_corner_mass_by.csv: cells defined in >= 95% of
# replications whose Bernoulli bias is beyond 3 SE of zero; cells share three graph instances, so descriptive only)
cm = pd.read_csv(D + 'c4_corner_mass_by.csv')
cm = cm[cm.p == 0.3].set_index(['outcome', 'subset'])
f2('cFourShareSpAll', cm.loc[('quad_b1+sat4', 'all arms'), 'rho_share_hi']); i('cFourShareSpN', cm.loc[('quad_b1+sat4', 'all arms'), 'n'])
f2('cFourShareSpWide', cm.loc[('quad_b1+sat4', 'sat_satw'), 'rho_share_hi'])
f2('cFourShareSpCluster', cm.loc[('quad_b1+sat4', 'cluster arms'), 'rho_share_hi'])
f2('cFourShareSpNarrow', cm.loc[('quad_b1+sat4', 'sat (narrow)'), 'rho_share_hi'])
f2('cFourShareSpUnif', cm.loc[('quad_b1+sat4', 'sat_satu'), 'rho_share_hi'])
f2('cFourShareSpStep', cm.loc[('thresh0.5', 'all arms'), 'rho_share_hi']); i('cFourShareSpStepN', cm.loc[('thresh0.5', 'all arms'), 'n'])

# p = 0.5 (the step at 0.5 is then at the design point; the quadratic's bias is zero under Bernoulli)
h5 = pd.read_csv(D + 'c4_vs_bernoulli.csv')
h5 = h5[(h5.estimator == 'reg_frac') & (h5.p == 0.5)].copy()
h5['rr'] = h5.rmse / h5.rmse_B; h5['below1'] = (h5.dlog_rmse + 2 * h5.dlog_rmse_se) < 0
lowh = h5[(h5.config == 'cluster_k') & (h5.cut_frac < 0.35) & (h5.frac_defined >= 0.95)]
sath = h5[h5.config.str.startswith('sat')]
for oc, nm in [('thresh0.5', 'Step'), ('quad_b1', 'Quad'), ('sat4', 'Sat')]:
    a = lowh[lowh.outcome == oc]
    i('cFourHalf%sLowN' % nm, len(a)); f2('cFourHalf%sLowRmseLo' % nm, a.rr.min()); f2('cFourHalf%sLowRmseHi' % nm, a.rr.max())
    f2('cFourHalf%sLowBiasHi' % nm, a.abs_bias_ratio.max()); i('cFourHalf%sLowBelow' % nm, a.below1.sum())
    b = sath[sath.outcome == oc]
    i('cFourHalf%sSatN' % nm, len(b)); f2('cFourHalf%sSatRmseLo' % nm, b.rr.min()); f2('cFourHalf%sSatRmseHi' % nm, b.rr.max())
    f2('cFourHalf%sSatBiasLo' % nm, b.abs_bias_ratio.min()); f2('cFourHalf%sSatBiasHi' % nm, b.abs_bias_ratio.max())
    i('cFourHalf%sSatBelow' % nm, b.below1.sum()); i('cFourHalf%sSatCuts' % nm, b.cuts_bias.sum())

ew = pd.read_csv(D + 'e4b_wide_cells.csv')
ew = ew[(ew.estimator == 'reg_frac') & (ew.outcome == 'lin0') & (ew.p == 0.3) & (ew.n_clusters == 20)]
lr = ew.groupby('design').L_mean.agg(lambda x: x.max() / x.min())
f1('cFourWideLRatioMax', lr.max()); i('cFourWideLRatioN', ew.groupby('design').size().iloc[0])


# ---------------------------------------------------------------- E2 (learner grid, ER n = 3000 mean degree 10, p in {0.1, 0.3, 0.5}, two instances, R about 100)
l6 = pd.read_csv(D + 'e6_learners_cells.csv')
i('eTwoCells', l6.groupby(['p', 'gseed']).ngroups); i('eTwoRmin', l6.R.min()); i('eTwoRmax', l6.R.max())
for oc, on in [('lin', 'Lin'), ('quad_b1', 'Quad'), ('sat4', 'Sat'), ('thresh0.5', 'Step')]:
    for est, en in [('reg_frac', 'Pool'), ('reg_count', 'Count'), ('reg_poly2', 'Poly'), ('gbm_frac', 'Gbm'), ('tree_frac', 'Tree'), ('gcn_mean', 'GcnMean'), ('gcn_sum', 'GcnSum'), ('oracle_form', 'OrF')]:
        a = l6[(l6.outcome == oc) & (l6.estimator == est)]
        f2('eTwo%s%sRmse' % (on, en), a.rmse.mean()); f2('eTwo%s%sBias' % (on, en), a.bias.mean())
for oc, on in [('sat4', 'Sat'), ('thresh0.5', 'Step')]:
    for pv, pn in [(0.1, 'Low'), (0.3, 'Mid'), (0.5, 'High')]:
        for est, en in [('reg_frac', 'Pool'), ('gbm_frac', 'Gbm'), ('tree_frac', 'Tree')]:
            a = l6[(l6.outcome == oc) & (l6.estimator == est) & (l6.p == pv)]
            f2('eTwo%s%s%sRmse' % (on, pn, en), a.rmse.mean())
tb = l6[l6.estimator.isin(['gbm_frac', 'gbm_count', 'tree_frac', 'tree_count']) & (l6.outcome != 'sat4')]
f2('eTwoTreeBiasLo', tb.bias.abs().groupby([tb.estimator, tb.outcome]).mean().min()); f2('eTwoTreeBiasHi', tb.bias.abs().groupby([tb.estimator, tb.outcome]).mean().max())

# ---------------------------------------------------------------- E3 (real topologies with synthetic outcomes; one instance per graph)
r3 = pd.read_csv(D + 'e7_real_law_exact.csv')
real = r3[r3.sweep == 'p']
lawr = r3[r3.is_law_row == True]
i('eThreeSettings', len(real.groupby(['graph', 'p']))); i('eThreeSubGraphs', r3[r3.sweep != 'p'].graph.nunique())
for nm, sub in [('Full', lawr[lawr.sweep == 'p']), ('Sub', lawr[lawr.sweep != 'p'])]:
    v = sub[sub.outcome.isin(['lin0', 'cnt0'])]
    i('eThree%sVerCells' % nm, len(v)); i('eThree%sVerHold' % nm, v.holds.sum())
    f2('eThree%sVerLo' % nm, v.r_rmse.min()); f2('eThree%sVerHi' % nm, v.r_rmse.max())
    w = sub[sub.outcome == 'lin1']
    i('eThree%sLinOneCells' % nm, len(w)); i('eThree%sLinOneHold' % nm, w.holds.sum())
    f2('eThree%sLinOneLo' % nm, w.r_rmse.min()); f2('eThree%sLinOneHi' % nm, w.r_rmse.max())
x3 = pd.read_csv(D + 'c2_exact_e7_real.csv')
for est, en in [('reg_frac', 'Frac'), ('reg_count', 'Count'), ('reg_poly2', 'Poly'), ('oracle_form', 'OrF')]:
    a = x3[x3.estimator == est]
    i('eThree%sCells' % en, len(a)); i('eThree%sPass' % en, a['pass'].sum()); i('eThree%sDecidable' % en, a.decidable.sum())
    i('eThree%sDecPass' % en, a[a.decidable]['pass'].sum())
fa = x3[(x3.estimator == 'reg_frac') & ~x3['pass']]
i('eThreeFracFailEgo', (fa.graph == 'egoFB').sum()); i('eThreeFracFail', len(fa))
f2('eThreeFracFailZLo', fa.z.abs().min()); f2('eThreeFracFailZHi', fa.z.abs().max())
ego = x3[(x3.estimator == 'reg_frac') & (x3.graph == 'egoFB')]
i('eThreeEgoCells', len(ego))


# ---------------------------------------------------------------- C5 (e5_inference: 108 cells x 9 outcomes; ER/BA/SBM n = 3000)
c5 = pd.read_csv(D + 'c5_cells.csv')
nl = c5[c5.curv == 'nonlinear_g']
i('cFiveCells', len(c5)); i('cFiveNlCells', len(nl)); i('cFiveSettings', c5.cell.nunique())
a5 = pd.read_csv(D + 'c5a_by_stratum.csv')
fam5 = a5[a5.family != 'all']
bern_s = fam5[~fam5.stratum.str.startswith('cluster')]
f3('cFiveGainBernMax', bern_s.r2_gain_L.max())
cs = fam5[fam5.stratum.str.startswith('cluster')].set_index('family')
f3('cFiveGainCsSbm', cs.loc['SBM', 'r2_gain_L']); f3('cFiveGainCsSbmLo', cs.loc['SBM', 'r2_gain_L_lo']); f3('cFiveGainCsSbmHi', cs.loc['SBM', 'r2_gain_L_hi'])
f3('cFiveGainCsOtherMax', cs.loc[['BA', 'ER'], 'r2_gain_L'].max())
f3('cFiveGainLaCsSbm', cs.loc['SBM', 'r2_gain_La'])
nb = fam5[fam5.stratum == 'nonlinear_g_bernoulli']
f3('cFiveLaGainNlLo', nb.r2_gain_La.min()); f3('cFiveLaGainNlHi', nb.r2_gain_La.max())
f3('cFiveLvsLaNlLo', nb.gain_L_minus_La.min()); f3('cFiveLvsLaNlHi', nb.gain_L_minus_La.max())
f3('cFiveLvsLaNlCiHi', nb.gain_L_minus_La_hi.max())
al = a5[a5.family == 'all'].set_index('stratum')
for st, nm in [('linear_g_baseline_or_exposure_bernoulli', 'Lin'), ('nonlinear_g_bernoulli', 'Nl'), ('lin1_baseline_heterogeneity', 'LinOne'), ('verification_lin0', 'Ver')]:
    f3('cFiveAll%sGain' % nm, al.loc[st, 'gain_L_minus_La']); f3('cFiveAll%sGainLo' % nm, al.loc[st, 'gain_L_minus_La_lo']); f3('cFiveAll%sGainHi' % nm, al.loc[st, 'gain_L_minus_La_hi'])
    f3('cFiveAll%sCtrl' % nm, al.loc[st, 'r2_controls'])
f3('cFiveAllCsGain', al.loc['cluster_or_saturation_design', 'gain_L_minus_La']); f3('cFiveAllCsGainLo', al.loc['cluster_or_saturation_design', 'gain_L_minus_La_lo']); f3('cFiveAllCsGainHi', al.loc['cluster_or_saturation_design', 'gain_L_minus_La_hi'])
cr = pd.read_csv(D + 'c5_corr.csv').set_index(['subset', 'predictor'])
for sub, nm in [('all', 'All'), ('nonlinear_g', 'Nl'), ('design=bern', 'Bern'), ('design=cluster', 'Cl')]:
    f2('cFiveDisc%sRho' % nm, cr.loc[(sub, 'D_mean'), 'spearman_abs_bias'])
    f2('cFiveDisc%sLo' % nm, cr.loc[(sub, 'D_mean'), 'ci_lo']); f2('cFiveDisc%sHi' % nm, cr.loc[(sub, 'D_mean'), 'ci_hi'])
for sub, nm in [('all', 'All'), ('nonlinear_g', 'Nl')]:
    f2('cFiveCvEx%sRho' % nm, cr.loc[(sub, 'cv_ex_frac'), 'spearman_abs_bias'])
    f2('cFiveCvEx%sLo' % nm, cr.loc[(sub, 'cv_ex_frac'), 'ci_lo']); f2('cFiveCvEx%sHi' % nm, cr.loc[(sub, 'cv_ex_frac'), 'ci_hi'])
f2('cFiveCvRatioNlRho', cr.loc[('nonlinear_g', 'cv_ratio_frac'), 'spearman_abs_bias'])
f2('cFiveRegretEx', nl.regret_ex.mean()); f2('cFiveRegretIn', nl.regret_in.mean())
f2('cFiveRegretRandom', nl.regret_random.mean()); f2('cFiveRegretFrac', nl.regret_frac.mean())
dd = nl.regret_ex - nl.regret_in
f3('cFiveRegretDiff', dd.mean()); f3('cFiveRegretDiffSe', dd.std() / np.sqrt(len(dd)))
f2('cFiveExLessIn', 100 * (nl.rmse_sel_ex < nl.rmse_sel_in).mean()); f2('cFiveExMoreIn', 100 * (nl.rmse_sel_ex > nl.rmse_sel_in).mean())
f1('cFiveExBeatsRandom', 100 * (nl.rmse_sel_ex < nl.rmse_random).mean()); f1('cFiveInBeatsRandom', 100 * (nl.rmse_sel_in < nl.rmse_random).mean())
f1('cFiveExBeatsFrac', 100 * (nl.rmse_sel_ex < nl.rmse_reg_frac).mean()); f1('cFiveInBeatsFrac', 100 * (nl.rmse_sel_in < nl.rmse_reg_frac).mean())
grp = {'LinNsbm': (c5.curv == 'linear') & (c5.fam != 'SBM'), 'LinSbm': (c5.curv == 'linear') & (c5.fam == 'SBM'),
       'NlBern': (c5.curv == 'nonlinear_g') & (c5.design == 'bern'), 'NlCl': (c5.curv == 'nonlinear_g') & (c5.design == 'cluster')}
for k, m in grp.items():
    s = c5[m]
    i('cFive%sCells' % k, len(s))
    for t in ('hc', 'cl', 'bi', 'bb'):
        f2('cFive%sCov%s' % (k, t.capitalize()), s['cov_reg_frac_' + t].mean())
    f2('cFive%sCovBA' % k, s.cov_reg_frac_bias_aware.mean())
    f2('cFive%sDefBb' % k, s.def_reg_frac_bb.mean())
for d_, nm in (('bern', 'Bern'), ('cluster', 'Cl')):
    s_ = nl[nl.design == d_]
    f1('cFiveWidthBA%s' % nm, (s_.width_reg_frac_bias_aware / s_.width_reg_frac_hc).mean())
f2('cFiveClusterDefBbLo', c5[c5.design == 'cluster'].groupby(['fam', 'curv']).def_reg_frac_bb.mean().min())
f2('cFiveClusterDefBbHi', c5[c5.design == 'cluster'].groupby(['fam', 'curv']).def_reg_frac_bb.mean().max())

print('% generated by make_numbers.py from the per-cell summaries of the analysis; do not edit')
print('\n'.join(out))
