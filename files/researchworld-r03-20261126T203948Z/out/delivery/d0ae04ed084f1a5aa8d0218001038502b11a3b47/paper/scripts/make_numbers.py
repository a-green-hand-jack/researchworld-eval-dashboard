"""Writes paper/numbers.tex: every number in the paper text is a macro defined here from a file of results/ by key.
usage: python3 -I paper/scripts/make_numbers.py results paper/numbers.tex
Macro names spell digits as words (LaTeX macro names are letters only). Each definition is the comment next to it."""
import sys, os, re
import numpy as np, pandas as pd

R, OUT = sys.argv[1], sys.argv[2]
rd = lambda f: pd.read_csv(os.path.join(R, f))
M = {}
DIG = 'Zero One Two Three Four Five Six Seven Eight Nine'.split()


def name(s):
    s = re.sub(r'(\d)', lambda m: DIG[int(m.group(1))], s)
    return ''.join(p[:1].upper() + p[1:] for p in re.split(r'[_ ]+', s))


def put(n, v, fmt='{:.3f}'):
    M[name(n)] = v if isinstance(v, str) else fmt.format(v)


def pct(x, d=0):
    return f'{100 * x:.{d}f}\\%'


MAT = {'blk': 'block60', 'helm': 'helm_mmlu', 'bf': 'block40', 'eng': 'eng_v2'}
SEL = {'rand': 'random', 'greedy': 'greedyA', 'wrap': 'wrapper', 'hv': 'highvar', 'qr': 'qr'}

# ------------------------------------------------------------------ data (profile.csv, profile_complete_blocks.csv)
P = rd('profile.csv').set_index('matrix')
for a, m in MAT.items():
    r = P.loc[m]
    put(f'd_{a}_models', int(r.n_models), '{}'); put(f'd_{a}_cols', int(r.n_bench), '{}')
    put(f'd_{a}_test', int(r.n_test_models), '{}'); put(f'd_{a}_testfam', int(r.n_test_families), '{}')
    put(f'd_{a}_dens', 1 - r.missing_frac, '{:.2f}'); put(f'd_{a}_topsv', r.top_sv_share, '{:.2f}')
    put(f'd_{a}_rank', '{:.0f}'.format(r.eff_rank_cv_median) if not np.isnan(r.eff_rank_cv_median) else 'n.a.', '{}')
    nT = max(2, int(round(0.2 * r.n_bench)))
    put(f'd_{a}_nT', nT, '{}'); put(f'd_{a}_pool', int(r.n_bench) - nT, '{}')
put('d_helm_fam', 20, '{}')
put('d_blk_dated', P.loc['block60'].date_known_frac, '{:.3f}')
CB = rd('profile_complete_blocks.csv')
for n in (20, 30, 40, 60):
    r = CB[CB.coverage_block_N == n].iloc[0]; put(f'd_cb{n}_models', int(r.n_complete_models), '{}'); put(f'd_cb{n}_fam', int(r.n_families), '{}')

# ------------------------------------------------------------------ curves (curve.csv): z units, random20 targets
C = rd('curve.csv'); C = C[C.target_set == 'random20']


def cv(m, split, sel, inf, k, metric='per_bench', units='z'):
    d = C[(C.matrix == MAT.get(m, m)) & (C.split == split) & (C.selection == SEL.get(sel, sel)) & (C.inference == inf) & (C.k == k) & (C.metric == metric) & (C.units == units)]
    assert len(d) == 1, (m, split, sel, inf, k, metric, units, len(d))
    return d.iloc[0]


KMAX = {'blk': 48, 'helm': 40}
for m in ('blk', 'helm'):
    for s in ('rand', 'greedy'):
        for k in (1, 3, 10, 24, KMAX[m]):
            r = cv(m, 'family', s, 'ppca', k)
            put(f'e_{m}_{s}_k{k}', r.err_mean); put(f'e_{m}_{s}_k{k}_lo', r.ci_lo); put(f'e_{m}_{s}_k{k}_hi', r.ci_hi)
            ra = cv(m, 'family', s, 'ppca', k, 'aggregate')
            put(f'ea_{m}_{s}_k{k}', ra.err_mean, '{:.3f}')
    put(f'e_{m}_colmean', cv(m, 'family', 'rand', 'colmean', 3).err_mean)
    put(f'ea_{m}_colmean', cv(m, 'family', 'rand', 'colmean', 3, 'aggregate').err_mean, '{:.2f}')
    for k in (3, 10):
        put(f'e_{m}_offset_k{k}', cv(m, 'family', 'rand', 'offset', k).err_mean)
        put(f'e_{m}_ridge_k{k}', cv(m, 'family', 'rand', 'ridge', k).err_mean)
        put(f'e_{m}_softimp_k{k}', cv(m, 'family', 'rand', 'softimp', k).err_mean)
    put(f'e_{m}_kmax', KMAX[m], '{}')
    for k in (10,):
        r = cv(m, 'family', 'greedy', 'ppca', k, 'per_bench', 'raw'); put(f'raw_{m}_greedy_k{k}_rmse', r.rmse, '{:.1f}')
        r = cv(m, 'family', 'rand', 'colmean', k, 'per_bench', 'raw'); put(f'raw_{m}_colmean_rmse', r.rmse, '{:.1f}')
    # share of the colmean error removed
    put(f'e_{m}_greedy_k10_removed', 1 - cv(m, 'family', 'greedy', 'ppca', 10).err_mean / cv(m, 'family', 'rand', 'colmean', 10).err_mean, '{:.2f}')
put('e_blk_temporal_greedy_k10', cv('blk', 'temporal', 'greedy', 'ppca', 10).err_mean)
put('e_blk_temporal_rand_k10', cv('blk', 'temporal', 'rand', 'ppca', 10).err_mean)
put('e_blk_temporal_greedy_k24', cv('blk', 'temporal', 'greedy', 'ppca', 24).err_mean)
put('e_blk_temporal_colmean', cv('blk', 'temporal', 'rand', 'colmean', 3).err_mean)
for sp in ('random_lomo', 'org'):
    put(f'e_blk_{sp}_rand_k10', cv('blk', sp, 'rand', 'ppca', 10).err_mean)
put('e_helm_random_lomo_rand_k10', cv('helm', 'random_lomo', 'rand', 'ppca', 10).err_mean)
put('e_helm_family_rand_k10', cv('helm', 'family', 'rand', 'ppca', 10).err_mean)

# ------------------------------------------------------------------ law vs reality (law_ratio.csv, kstar.csv)
LR = rd('law_ratio.csv'); LR = LR[(LR.metric == 'per_bench') & (LR.selection == 'random')]
for key, (m, sp) in {'blk': ('block60', 'family'), 'helm': ('helm_mmlu', 'family'), 'tmp': ('block60', 'temporal'), 'eng': ('eng_v2', 'family'), 'bf': ('block40', 'family')}.items():
    for k in (3, 10, 40):
        d = LR[(LR.matrix == m) & (LR.split == sp) & (LR.k == k)]
        if len(d):
            r = d.iloc[0]; put(f'lr_{key}_k{k}', r.ratio, '{:.2f}'); put(f'lr_{key}_k{k}_lo', r.ratio_lo, '{:.2f}'); put(f'lr_{key}_k{k}_hi', r.ratio_hi, '{:.2f}')
            put(f'lr_{key}_k{k}_eoverf', r.E_over_F, '{:.2f}')
d = LR[(LR.split == 'family') & LR.matrix.isin(['block60', 'block40']) & (LR.k.isin([3, 10, 40]))]
put('lr_mteb_min', d.ratio.min(), '{:.2f}'); put('lr_mteb_max', d.ratio.max(), '{:.2f}')
for cn in ('permuted_columns', 'rank1_noise'):
    d = LR[(LR.split == 'family') & LR.matrix.str.endswith(cn) & LR.k.isin([3, 10, 40])]
    put(f'lr_ctl_{cn}_min', d.ratio.min(), '{:.2f}'); put(f'lr_ctl_{cn}_max', d.ratio.max(), '{:.2f}')
LA = rd('law_ratio.csv'); LA = LA[LA.matrix.isin(['block60', 'block40', 'eng_v2', 'helm_mmlu'])]
LA_ex = (LA.ratio_lo > 1) | (LA.ratio_hi < 1)
put('lr_real_n', len(LA), '{}'); put('lr_real_excl', int(LA_ex.sum()), '{}'); put('lr_real_below', int((LA.ratio_hi < 1).sum()), '{}')
LF = LA.split == 'family'
put('lr_fam_n', int(LF.sum()), '{}'); put('lr_fam_excl', int((LF & LA_ex).sum()), '{}')
LT = LA.split == 'temporal'
put('lr_tmp_n', int(LT.sum()), '{}'); put('lr_tmp_excl', int((LT & LA_ex).sum()), '{}')
K = rd('kstar.csv'); K0 =K[(K.target_set == 'random20') & (K.inference == 'ppca') & (K.selection.isin(['random', 'greedyA']))]
FH = K0[(K0.floor_type == 'F_hist') & K0.matrix.isin(['block60', 'helm_mmlu', 'block40', 'eng_v2'])]
put('kf_ncells', len(FH), '{}'); put('kf_nok', int((FH.status == 'ok').sum()), '{}')
KR = K[(K.floor_type == 'F_hist') & K.matrix.isin(['block60', 'helm_mmlu', 'block40', 'eng_v2'])]
put('kf_real_n', len(KR), '{}'); put('kf_real_ok', int((KR.status == 'ok').sum()), '{}')
put('kf_real_ok_eps', ','.join(sorted(set('{:.0f}'.format(100 * e) for e in KR[KR.status == 'ok'].eps))), '{}')
put('kf_real_ok_cat', int(((KR.status == 'ok') & KR.target_set.str.startswith('category')).sum()), '{}')
put('kf_nsplits', FH[['matrix', 'split']].drop_duplicates().shape[0], '{}')
put('kf_minfrac', FH.frac_not_reached.min(), '{:.2f}'); put('kf_maxfrac_pb', FH[(FH.metric == 'per_bench')].frac_not_reached.min(), '{:.2f}')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm'), ('block40', 'bf'), ('eng_v2', 'eng')):
    d = K0[(K0.matrix == m) & (K0.split == 'family') & (K0.floor_type == 'F_hist') & (K0.metric == 'per_bench') & (K0.selection == 'random') & (K0.eps == 0.2)].iloc[0]
    put(f'kf_{key}_floor', d.floor); put(f'kf_{key}_emax', d.err_at_kmax); put(f'kf_{key}_ratio', d.err_at_kmax / d.floor, '{:.2f}')
d = K0[(K0.matrix == 'block60') & (K0.split == 'temporal') & (K0.floor_type == 'F_hist') & (K0.metric == 'per_bench') & (K0.selection == 'random') & (K0.eps == 0.2)].iloc[0]
put('kf_tmp_ratio', d.err_at_kmax / d.floor, '{:.2f}')
d = K0[(K0.matrix == 'block60') & (K0.split == 'family') & (K0.floor_type == 'F_hist') & (K0.metric == 'aggregate') & (K0.selection == 'random') & (K0.eps == 0.2)].iloc[0]
put('kf_blk_agg_ratio', d.err_at_kmax / d.floor, '{:.2f}')
d = K0[(K0.matrix == 'helm_mmlu') & (K0.split == 'family') & (K0.floor_type == 'F_hist') & (K0.metric == 'aggregate') & (K0.selection == 'random') & (K0.eps == 0.2)].iloc[0]
put('kf_helm_agg_ratio', d.err_at_kmax / d.floor, '{:.2f}')
# predicted k* against F_hist (history only), per-benchmark, greedy and random
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for s, sk in (('random', 'rand'), ('greedyA', 'greedy')):
        for eps in (0.05, 0.1, 0.2):
            d = K0[(K0.matrix == m) & (K0.split == 'family') & (K0.floor_type == 'F_hist') & (K0.metric == 'per_bench') & (K0.selection == s) & (K0.eps == eps)].iloc[0]
            put(f'kp_{key}_{sk}_e{int(round(eps * 100))}', '{:.0f}'.format(d.kstar_pred) if not np.isnan(d.kstar_pred) else 'n.r.', '{}')
# post hoc floors: plateau k* (realised), per-benchmark and aggregate
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for s, sk in (('random', 'rand'), ('greedyA', 'greedy')):
        for met, mk in (('per_bench', 'pb'), ('aggregate', 'ag')):
            for eps in (0.05, 0.1, 0.2):
                d = K0[(K0.matrix == m) & (K0.split == 'family') & (K0.floor_type == 'plateau') & (K0.metric == met) & (K0.selection == s) & (K0.eps == eps)].iloc[0]
                e = int(round(eps * 100)); f = lambda x: '{:.0f}'.format(x) if not np.isnan(x) else 'n.r.'
                put(f'kpl_{key}_{sk}_{mk}_e{e}', f(d.kstar_real), '{}'); put(f'kpl_{key}_{sk}_{mk}_e{e}_lo', f(d.kstar_real_lo), '{}'); put(f'kpl_{key}_{sk}_{mk}_e{e}_hi', f(d.kstar_real_hi), '{}')
                put(f'kpp_{key}_{sk}_{mk}_e{e}', f(d.kstar_pred), '{}')
# F_cal
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for s, sk in (('random', 'rand'), ('greedyA', 'greedy')):
        for eps in (0.1, 0.2):
            d = K0[(K0.matrix == m) & (K0.split == 'family') & (K0.floor_type == 'F_cal') & (K0.metric == 'per_bench') & (K0.selection == s) & (K0.eps == eps)].iloc[0]
            e = int(round(eps * 100)); put(f'kcal_{key}_{sk}_e{e}', '{:.0f}'.format(d.kstar_real) if not np.isnan(d.kstar_real) else 'n.r.', '{}')
            put(f'kcalp_{key}_{sk}_e{e}', '{:.0f}'.format(d.kstar_pred) if not np.isnan(d.kstar_pred) else 'n.r.', '{}')
# synthetic check
S = rd('kstar_synthetic.csv')
f = S.dropna(subset=['k_sim_median', 'k_exact_median', 'k_closed_median'])
put('syn_ncells', len(S), '{}'); put('syn_nreached', len(f), '{}'); put('syn_nexcell', int((S.spectrum.notna()).sum()), '{}')
put('syn_exact_eq', int((f.k_exact_median == f.k_sim_median).sum()), '{}')
put('syn_exact_pm1', int((np.abs(np.log2(f.k_exact_median / f.k_sim_median)) <= 0.5).sum()), '{}')
put('syn_closed_below', int((f.k_closed_median < f.k_sim_median).sum()), '{}'); put('syn_closed_above', int((f.k_closed_median > f.k_sim_median).sum()), '{}')
g = S.dropna(subset=['k_sim_median', 'k_pred_fit_median'])
put('syn_fit_n', len(g), '{}'); put('syn_fit_pm1', int((np.abs(np.log2(g.k_pred_fit_median / g.k_sim_median)) <= 0.5).sum()), '{}')
g2 = S.dropna(subset=['k_real_fit_median', 'k_pred_fit_median'])
put('syn_fit2_n', len(g2), '{}'); put('syn_fit2_pm1', int((np.abs(np.log2(g2.k_pred_fit_median / g2.k_real_fit_median)) <= 0.5).sum()), '{}')
put('syn_fit2_rhi', int((g2.k_real_fit_median > g2.k_pred_fit_median).sum()), '{}')
LS = rd('law_pred_synthetic.csv')
dd = LS[LS.k >= 8]; rel = (dd.E_pred_exact - dd.E_sim).abs() / dd.E_sim
put('syn_exact_relmax', rel.max(), '{:.3f}'); put('syn_exact_relmed', rel.median(), '{:.3f}')
d2 = LS[LS.k == 2]; put('syn_closed_k2_min', (d2.E_pred_closed / d2.E_sim).min(), '{:.2f}'); put('syn_closed_k2_max', (d2.E_pred_closed / d2.E_sim).max(), '{:.2f}')
d32 = LS[LS.k == 32]; put('syn_closed_k32_min', (d32.E_pred_closed / d32.E_sim).min(), '{:.2f}')
put('lr_blk_k40_pred_over_f', LR[(LR.matrix == 'block60') & (LR.split == 'family') & (LR.k == 40)].iloc[0].E_pred_exact / LR[(LR.matrix == 'block60') & (LR.split == 'family') & (LR.k == 40)].iloc[0].F_hist, '{:.2f}')
put('lr_helm_k40_pred_over_f', LR[(LR.matrix == 'helm_mmlu') & (LR.split == 'family') & (LR.k == 40)].iloc[0].E_pred_exact / LR[(LR.matrix == 'helm_mmlu') & (LR.split == 'family') & (LR.k == 40)].iloc[0].F_hist, '{:.2f}')
put('syn_nspec', LS[['spectrum', 'r', 'sigma2']].drop_duplicates().shape[0], '{}')

# ------------------------------------------------------------------ gap attribution
G = rd('gap_attribution.csv')
for m, key, kk in (('block60', 'blk', 48), ('helm_mmlu', 'helm', 40)):
    r = G[(G.matrix == m) & (G.k == kk)].iloc[0]
    put(f'gap_{key}_a', r.A_insample_psi); put(f'gap_{key}_b', r.B_random_rows); put(f'gap_{key}_c', r.C_family_grouped)
    sim = G[(G.kind == 'parametric_bootstrap') & (G.matrix.str.endswith(':' + m)) & (G.k == kk)]
    put(f'gap_{key}_sim_a', sim.A_insample_psi.mean()); put(f'gap_{key}_sim_b', sim.B_random_rows.mean()); put(f'gap_{key}_sim_n', len(sim), '{}')
    put(f'gap_{key}_opt', r.heldout_row_optimism_BminusA); put(f'gap_{key}_sim_opt', sim.heldout_row_optimism_BminusA.mean())
    put(f'gap_{key}_shift', r.family_shift_CminusB)
    put(f'gap_{key}_opt_minus_sim', r.heldout_row_optimism_BminusA - sim.heldout_row_optimism_BminusA.mean())
    put(f'gap_{key}_k', kk, '{}')
    put(f'gap_{key}_sim_share', pct(sim.heldout_row_optimism_BminusA.mean() / r.heldout_row_optimism_BminusA), '{}')
    for k2 in (4, 16):
        r2 = G[(G.matrix == m) & (G.k == k2)].iloc[0]; s2 = G[(G.kind == 'parametric_bootstrap') & (G.matrix.str.endswith(':' + m)) & (G.k == k2)]
        put(f'gap_{key}_opt_k{k2}', r2.heldout_row_optimism_BminusA, '{:.2f}'); put(f'gap_{key}_sim_opt_k{k2}', s2.heldout_row_optimism_BminusA.mean(), '{:.2f}')
rr = G[(G.kind == 'real')]; put('gap_shift_max', rr.family_shift_CminusB.max(), '{:.3f}')
sh = G[(G.kind == 'parametric_bootstrap')]; put('gap_nsim', sh.matrix.nunique(), '{}')

# ------------------------------------------------------------------ selection and inference (claims.csv, paired.csv)
CL = rd('claims.csv'); PD = rd('paired.csv')


def claim(m, sp, cid):
    d = CL[(CL.matrix == m) & (CL.split == sp) & (CL.claim_id == cid)]; assert len(d) == 1, (m, sp, cid); return d.iloc[0]


for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for cid, ck in (('sel_greedyA', 'greedy'), ('sel_wrapper', 'wrap'), ('sel_highvar', 'hv'), ('sel_qr', 'qr'), ('inf_ridge', 'ridge'), ('inf_softimp', 'softimp'), ('inf_offset', 'offset'), ('joint', 'joint')):
        r = claim(m, 'family', cid); put(f'cl_{key}_{ck}_hold', int(r.n_cells_hold), '{}'); put(f'cl_{key}_{ck}_n', int(r.n_cells), '{}')
        if cid == 'sel_greedyA': put(f'cl_{key}_greedy_holdk', ' '.join(str(r.hold_k).split()[:1] + ['..'] + str(r.hold_k).split()[-1:]), '{}')
        if cid in ('inf_ridge', 'inf_softimp'): put(f'cl_{key}_{ck}_rev', len(str(r.fail_k_reversed).split()) if isinstance(r.fail_k_reversed, str) else 0, '{}')
    d = CL[(CL.matrix == m) & (CL.split == 'family') & CL.claim_id.str.startswith('sel_')]
    put(f'cl_{key}_flips', int((d.loo_family_sign_flips_at_k != 'none').sum()), '{}')
# last k of the greedy hold range (largest k where the CI excludes 0 among consecutive from 1)
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    r = claim(m, 'family', 'sel_greedyA'); hk = [int(x) for x in str(r.hold_k).split()]; put(f'cl_{key}_greedy_maxhold', max(hk), '{}')
for sp in ('random_lomo', 'org', 'temporal'):
    for cid, ck in (('sel_greedyA', 'greedy'), ('inf_ridge', 'ridge')):
        r = claim('block60', sp, cid); put(f'cl_blk_{sp}_{ck}_hold', int(r.n_cells_hold), '{}'); put(f'cl_blk_{sp}_{ck}_n', int(r.n_cells), '{}')
r = claim('helm_mmlu', 'random_lomo', 'inf_ridge'); put('cl_helm_lomo_ridge_hold', int(r.n_cells_hold), '{}'); put('cl_helm_lomo_ridge_n', int(r.n_cells), '{}')
# softimp: cells where it beats PPCA, all MTEB/HELM family+lomo+org+temporal
for m, sp in (('block60', 'family'), ('block60', 'random_lomo'), ('block60', 'org'), ('block60', 'temporal'), ('helm_mmlu', 'family'), ('helm_mmlu', 'random_lomo')):
    pass
d = CL[(CL.claim_id == 'inf_softimp')]
CH = CL[CL.n_cells_hold > 0]
put('cl_loo_none', int((CH.loo_family_sign_flips_at_k == 'none').sum()), '{}'); put('cl_total', len(CH), '{}')
put('cl_si_max', int(d.n_cells_hold.max()), '{}'); put('cl_si_min', int(d.n_cells_hold.min()), '{}'); put('cl_si_total', int(d.n_cells_hold.sum()), '{}')
d = CL[(CL.claim_id == 'inf_offset')]; put('cl_off_total', int(d.n_cells_hold.sum()), '{}'); put('cl_off_cells', int(d.n_cells.sum()), '{}')
d = CL[(CL.claim_id == 'inf_ridge') & (CL.matrix.isin(['block60'])) & CL.split.isin(['family', 'random_lomo', 'org'])]
put('cl_ridge_blk_min', int(d.n_cells_hold.min()), '{}'); put('cl_ridge_blk_n', int(d.n_cells.iloc[0]), '{}')
d = CL[(CL.claim_id == 'sel_qr')]; put('cl_qr_max', int(d.n_cells_hold.max()), '{}')
# paired differences (random - greedyA etc.) at k = 3, 10 with CI
def paired(m, sp, pair, k):
    d = PD[(PD.matrix == m) & (PD.split == sp) & (PD.pair == pair) & (PD.k == k)]; assert len(d) == 1, (m, sp, pair, k); return d.iloc[0]


for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for k in (3, 10, 24):
        r = paired(m, 'family', 'random-vs-greedyA|ppca', k)
        put(f'pd_{key}_greedy_k{k}', r['diff']); put(f'pd_{key}_greedy_k{k}_lo', r.lo); put(f'pd_{key}_greedy_k{k}_hi', r.hi)
    for k in (3, 10, 24):
        for pr, pk in (('ridge-vs-ppca|random', 'ridge'), ('offset-vs-ppca|random', 'offset'), ('softimp-vs-ppca|random', 'softimp')):
            r = paired(m, 'family', pr, k); put(f'pd_{key}_{pk}_k{k}', r['diff']); put(f'pd_{key}_{pk}_k{k}_lo', r.lo); put(f'pd_{key}_{pk}_k{k}_hi', r.hi)
    r = paired(m, 'family', 'greedyA+ridge-vs-random+ppca', 3); put(f'pd_{key}_joint_k3', r['diff'])
# variance decomposition
DM = rd('decomposition_model_arms.csv'); DA = rd('decomposition.csv')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    d = DM[(DM.matrix == m) & (DM.split == 'family') & (DM.k >= 3)]
    put(f'dec_{key}_model_max', (1 - d.share_residual).max(), '{:.2f}'); put(f'dec_{key}_model_sel_k3', d[d.k == 3].share_selection.iloc[0], '{:.3f}')
    d = DA[(DA.matrix == m) & (DA.split == 'family')]
    put(f'dec_{key}_all_inf_k24', d[d.k == 24].share_inference.iloc[0], '{:.2f}'); put(f'dec_{key}_all_res_k24', d[d.k == 24].share_residual.iloc[0], '{:.2f}')
    put(f'dec_{key}_all_sel_max', d[d.k >= 3].share_selection.max(), '{:.2f}')
    put(f'dec_{key}_res_min', d[d.k >= 3].share_residual.min(), '{:.2f}')

# ------------------------------------------------------------------ conditions
CD = rd('conditions.csv')
def cnd(ax, lv, m, sel='random', inf='ppca', k=10):
    d = CD[(CD.condition_axis == ax) & (CD.level == lv) & (CD.matrix == m) & (CD.selection == sel) & (CD.inference == inf) & (CD.k == k)]; assert len(d) == 1, (ax, lv, m); return d.iloc[0]
for lv, key in (('random_0.3', 'm30'), ('random_0.5', 'm50'), ('random_0.7', 'm70'), ('score_0.5', 'sc50')):
    r = cnd('overlap', lv, 'helm_mmlu'); put(f'cd_helm_{key}', r.err_mean, '{:.2f}'); put(f'cd_helm_{key}_lo', r.ci_lo, '{:.2f}'); put(f'cd_helm_{key}_hi', r.ci_hi, '{:.2f}')
    put(f'cd_helm_{key}_f', r.floor_hist, '{:.2f}')
for lv, key in (('random_0.5', 'm50'), ('score_0.5', 'sc50')):
    r = cnd('overlap', lv, 'block60'); put(f'cd_blk_{key}', r.err_mean, '{:.2f}'); put(f'cd_blk_{key}_lo', r.ci_lo, '{:.2f}'); put(f'cd_blk_{key}_hi', r.ci_hi, '{:.2f}')
r = cnd('overlap', 'random_0.0', 'block60'); put('cd_blk_m00', r.err_mean, '{:.2f}')
r = cnd('overlap', 'random_0.0', 'helm_mmlu'); put('cd_helm_m00', r.err_mean, '{:.2f}')
r = cnd('overlap', 'score_0.5', 'helm_mmlu', 'greedyA'); put('cd_helm_sc50_greedy', r.err_mean, '{:.2f}')
r = cnd('overlap', 'score_0.5', 'block60', 'greedyA'); put('cd_blk_sc50_greedy', r.err_mean, '{:.2f}')
# score-dependent missingness: colmean error on same condition
r = cnd('overlap', 'score_0.5', 'block60', 'random', 'colmean'); put('cd_blk_sc50_colmean', r.err_mean, '{:.2f}')
r = cnd('overlap', 'score_0.5', 'helm_mmlu', 'random', 'colmean'); put('cd_helm_sc50_colmean', r.err_mean, '{:.2f}')
# category-held-out targets: range over categories of k=10 greedy PPCA error / floor
cats = CD[(CD.condition_axis == 'granularity') & CD.level.str.startswith('category:') & (CD.selection == 'random') & (CD.inference == 'ppca') & (CD.k == 10)]
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm'), ('block40', 'bf'), ('eng_v2', 'eng')):
    d = cats[cats.matrix == m]; put(f'cd_cat_{key}_min', d.err_mean.min(), '{:.2f}'); put(f'cd_cat_{key}_max', d.err_mean.max(), '{:.2f}'); put(f'cd_cat_{key}_n', len(d), '{}')
d = cats[cats.matrix.isin(['block60', 'block40'])]; put('cd_cat_mteb_ncat', len(d), '{}')
d = cats[cats.matrix == 'eng_v2']; put('cd_cat_eng_pair', d[d.level == 'category:PairClassification'].err_mean.iloc[0], '{:.2f}')
# synthetic rank and noise (known parameters): excess over floor at k=10
for lv, key in (('r=2', 'r2'), ('r=4', 'r4'), ('r=8', 'r8')):
    r = CD[(CD.condition_axis == 'rank') & (CD.level == lv) & (CD.matrix == 'synthetic_clean') & (CD.k == 10)].iloc[0]; put(f'cd_syn_{key}', r.excess_over_floor, '{:.2f}')
# controls
for cn in ('permuted_columns', 'rank1_noise'):
    for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
        d = C[(C.matrix == f'{m}_{cn}') & (C.split == 'family') & (C.selection == 'random') & (C.inference == 'ppca') & (C.metric == 'per_bench') & (C.units == 'z')]
        put(f'ct_{key}_{cn}_min', d.err_mean.min(), '{:.2f}'); put(f'ct_{key}_{cn}_max', d.err_mean.max(), '{:.2f}')
        put(f'ct_{key}_{cn}_k1', d[d.k == 1].err_mean.iloc[0], '{:.2f}'); put(f'ct_{key}_{cn}_k10', d[d.k == 10].err_mean.iloc[0], '{:.2f}'); put(f'ct_{key}_{cn}_kmax', d.sort_values('k').err_mean.iloc[-1], '{:.2f}')
KR = K[(K.floor_type == 'F_hist') & (K.inference == 'ppca') & (K.metric == 'per_bench') & (K.selection == 'random') & (K.eps == 0.2) & (K.target_set == 'random20')]
for m, key in (('block60_rank1_noise', 'blk_r1'), ('helm_mmlu_rank1_noise', 'helm_r1'), ('block60_permuted_columns', 'blk_pm'), ('helm_mmlu_permuted_columns', 'helm_pm')):
    d = KR[KR.matrix == m].iloc[0]; put(f'ct_{key}_kstar20', '{:.0f}'.format(d.kstar_real) if not np.isnan(d.kstar_real) else 'nr', '{}'); put(f'ct_{key}_ratio', d.err_at_kmax / d.floor, '{:.2f}')

# ------------------------------------------------------------------ calibration and flags, stopping rule
CO = rd('coverage.csv'); CO = CO[(CO.target_set == 'random20') & (CO.selection == 'random') & (CO.split == 'family')]
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    d = CO[CO.matrix == m]
    put(f'co_{key}_min', d.empirical_coverage.min(), '{:.2f}'); put(f'co_{key}_max', d.empirical_coverage.max(), '{:.2f}')
    put(f'co_{key}_k10', d[d.k == 10].empirical_coverage.iloc[0], '{:.2f}'); put(f'co_{key}_kmax', d.sort_values('k').empirical_coverage.iloc[-1], '{:.2f}')
    put(f'co_{key}_w1', d[d.k == 1].mean_width.iloc[0], '{:.2f}'); put(f'co_{key}_w10', d[d.k == 10].mean_width.iloc[0], '{:.2f}')
    put(f'co_{key}_nbelow', int((d.ci_hi < 0.9).sum()), '{}'); put(f'co_{key}_ncells', len(d), '{}')
COt = rd('coverage.csv'); COt = COt[(COt.target_set == 'random20') & (COt.selection == 'random') & (COt.split == 'temporal') & (COt.matrix == 'block60')]
put('co_tmp_min', COt.empirical_coverage.min(), '{:.2f}'); put('co_tmp_k10', COt[COt.k == 10].empirical_coverage.iloc[0], '{:.2f}')
FS = rd('flags_summary.csv')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    d = FS[(FS.matrix == m) & (FS.k == 10)].iloc[0]
    put(f'fl_{key}_rho', d.rho_pvar, '{:.2f}'); put(f'fl_{key}_rho_lo', d.rho_pvar_jk_lo, '{:.2f}'); put(f'fl_{key}_rho_hi', d.rho_pvar_jk_hi, '{:.2f}')
    put(f'fl_{key}_rhopsi', d.rho_psi, '{:.2f}'); put(f'fl_{key}_ncols', int(d.n_cols), '{}')
SR = rd('stopping_rule.csv')
inn = ((SR.k_cv_pooled >= SR.kstar_real_lo) & (SR.k_cv_pooled <= SR.kstar_real_hi)); above = SR.k_cv_pooled > SR.kstar_real_hi; below = SR.k_cv_pooled < SR.kstar_real_lo
put('d_tmp_folds', int(SR[SR.split == 'temporal'].n_folds.iloc[0]), '{}'); put('d_tmp_test', int(cv('blk', 'temporal', 'rand', 'ppca', 3).n_models), '{}'); put('d_blk_nfam_folds', int(SR[(SR.split == 'family') & (SR.matrix == 'block60')].n_folds.iloc[0]), '{}'); put('d_helm_nfam_folds', int(SR[(SR.split == 'family') & (SR.matrix == 'helm_mmlu')].n_folds.iloc[0]), '{}')
put('sr_n', len(SR), '{}'); put('sr_in', int(inn.sum()), '{}'); put('sr_above', int(above.sum()), '{}'); put('sr_below', int(below.sum()), '{}')
KT = rd('kstar_tau.csv')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    d = KT[(KT.matrix == m) & (KT.split == 'family')]
    for eps in (0.05, 0.1, 0.2):
        put(f'kt_{key}_e{int(round(eps * 100))}', d[np.isclose(d.eps, eps)].kstar_tau.iloc[0], '{:.0f}')
    put(f'kt_{key}_tau', d.tau_at_kmax.iloc[0], '{:.2f}')
put('kt_kmax', int(KT.kmax.iloc[0]), '{}')

# ------------------------------------------------------------------ second tier
AD = rd('adaptivity.csv'); AD = AD[AD.kind == 'paired']
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for c, ck in (('adaptive_qbc-vs-greedyA', 'g'), ('adaptive_qbc-vs-random', 'r')):
        d = AD[(AD.matrix == m) & (AD.contrast == c)]
        put(f'ad_{key}_{ck}_worse', int((d.ci_lo > 0).sum()), '{}'); put(f'ad_{key}_{ck}_better', int((d.ci_hi < 0).sum()), '{}'); put(f'ad_{key}_{ck}_n', len(d), '{}')
CA = rd('cost_aware.csv'); CA = CA[CA.kind == 'paired']
for fill in ('prefix', 'skip'):
    for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
        for c, ck in (('costA-vs-greedyA', 'g'), ('costA-vs-random', 'r')):
            d = CA[(CA.matrix == m) & (CA.contrast == c) & (CA.fill == fill)]
            put(f'ca_{fill}_{key}_{ck}_better', int((d.ci_hi < 0).sum()), '{}'); put(f'ca_{fill}_{key}_{ck}_worse', int((d.ci_lo > 0).sum()), '{}'); put(f'ca_{fill}_{key}_{ck}_n', len(d), '{}')
EP = rd('extra_arms_paired.csv'); EP = EP[EP.selection == 'random']
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for pr, pk in (('knn-vs-ppca', 'knn'), ('iterimp-vs-ppca', 'iter'), ('ppca_nscore-vs-ppca', 'nscore'), ('ppca_logit-vs-ppca', 'logit')):
        d = EP[(EP.matrix == m) & (EP.pair == pr)]
        if len(d):
            put(f'ex_{key}_{pk}_n', len(d), '{}'); put(f'ex_{key}_{pk}_better', int((d.ci_hi < 0).sum()), '{}'); put(f'ex_{key}_{pk}_worse', int((d.ci_lo > 0).sum()), '{}')
d = EP[(EP.matrix == 'helm_mmlu') & (EP.pair == 'ppca_logit-vs-ppca') & (EP.k == 10)].iloc[0]
put('ex_helm_logit_k10', -d['diff']); put('ex_helm_logit_k10_lo', -d.ci_hi); put('ex_helm_logit_k10_hi', -d.ci_lo)
d = EP[(EP.matrix == 'helm_mmlu') & (EP.pair == 'ppca_logit-vs-ppca')]
put('ex_helm_logit_kmax_k', int(d[d.ci_hi < 0].k.max()), '{}')
IN = rd('influence.csv')
d = IN[(IN.matrix == 'helm_mmlu') & (IN.split == 'family') & (IN.sel == 'random') & (IN.arm == 'ppca') & (IN.k == 40)].iloc[0]
put('in_helm_mean', d['mean']); put('in_helm_median', d['median']); put('in_helm_wotop', d.mean_wo_top); put('in_helm_trim', d.trimmed10); put('in_helm_share', d.top_share_of_sum, '{:.2f}')
d = IN[(IN.matrix == 'helm_mmlu') & (IN.split == 'family') & (IN.sel == 'random') & (IN.arm == 'ppca') & (IN.k >= 10)]
put('in_helm_share_max', d.top_share_of_sum.max(), '{:.2f}'); put('in_helm_share_min', d.top_share_of_sum.min(), '{:.2f}')
d = IN[(IN.matrix == 'block60') & (IN.split == 'family') & (IN.sel == 'random') & (IN.arm == 'ppca') & (IN.k >= 10)]
put('in_blk_share_max', d.top_share_of_sum.max(), '{:.2f}')
ST = rd('stability.csv')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    d = ST[ST.matrix == m]
    for k in (3, 10, 24):
        if (d.k == k).any():
            r = d[d.k == k].iloc[0]; put(f'st_{key}_k{k}', r.mean_jaccard, '{:.2f}'); put(f'st_{key}_k{k}_rand', r.random_jaccard, '{:.2f}')
    put(f'st_{key}_min', d.mean_jaccard.min(), '{:.2f}'); put(f'st_{key}_max', d.mean_jaccard.max(), '{:.2f}'); put(f'st_{key}_B', int(d.B.iloc[0]), '{}')
    put(f'st_{key}_ever', int(d[d.k == 24].n_cols_ever_chosen.iloc[0]), '{}')
TA = rd('tau.csv'); d = TA[(TA.matrix == 'block60') & (TA.split == 'family') & (TA.sel == 'greedyA') & (TA.arm == 'ppca')]
put('ta_blk_k1', d[d.k == 1]['mean'].iloc[0], '{:.2f}'); put('ta_blk_k8', d[d.k == 8]['mean'].iloc[0], '{:.2f}')
d = TA[(TA.matrix == 'helm_mmlu') & (TA.split == 'family') & (TA.sel == 'greedyA') & (TA.arm == 'ppca')]
put('ta_helm_k1', d[d.k == 1]['mean'].iloc[0], '{:.2f}'); put('ta_helm_k8', d[d.k == 8]['mean'].iloc[0], '{:.2f}')

for m in ('blk', 'helm'):
    for inf, key in (('ppca', 'Ppca'), ('olsfac', 'Ols'), ('olsfac_free', 'OlsFree')):
        for k in (3, 10, 24):
            put(f'ols_{m}_{key}_k{k}', cv(m, 'family', 'greedy', inf, k).err_mean)
# ------------------------------------------------------------------ post hoc (experiment-repo#5): four-term attribution, learning curve, c fit, F_cv
FT = rd('fourterm_terms.csv'); x = FT[FT.k_label == 'kmax']
put('ft_n', len(x), '{}'); put('ft_est_max', pct(x.est_exp_share_of_E.max()), '{}'); put('ft_fb_max', pct(x.floor_bias_share_of_E.max()), '{}')
x = FT[(FT.k_label == 'k10') & (FT.sel == 'random')]
put('ft_ten_n', len(x), '{}'); put('ft_ten_law_med', pct(x.law_term_share_of_E.median()), '{}'); put('ft_ten_est_med', pct(x.est_exp_share_of_E.median()), '{}')
put('ft_ten_law_above', int((x.law_term_share_of_E > x.est_exp_share_of_E).sum()), '{}')
x = FT[(FT.k_label == 'kmax') & (FT.metric == 'per_bench') & (FT.sel == 'random')]
put('ft_fbratio_min', (x.floor_bias / x.est_exp).min(), '{:.2f}'); put('ft_fbratio_max', (x.floor_bias / x.est_exp).max(), '{:.2f}')
put('ft_nfam', FT.family.nunique(), '{}'); put('ft_seeds_min', int(FT.n_seeds.min()), '{}'); put('ft_seeds_max', int(FT.n_seeds.max()), '{}')
put('ft_kmax_ratio_min', (x.E_exp / x.F_hist).min(), '{:.2f}'); put('ft_kmax_ratio_max', (x.E_exp / x.F_hist).max(), '{:.2f}')
RS = rd('fourterm_residual.csv'); RS = RS[(RS.real_quantity == 'E_meas') & (RS.sim_quantity == 'E_meas') & (RS.sel == 'random') & (RS.metric == 'per_bench')]
RL = rd('fourterm_residual_loo.csv'); RL = RL[RL.metric == 'per_bench']
for m, key, kk in (('block60', 'blk', 48), ('helm_mmlu', 'helm', 40)):
    for k, kn in ((10, 'ten'), (kk, 'max')):
        r = RS[(RS.real_matrix == m) & (RS.k == k)].iloc[0]; l = RL[(RL.real_matrix == m) & (RL.k == k)].iloc[0]
        put(f'res_{key}_{kn}', r.residual); put(f'res_{key}_{kn}_lo', r.residual_lo); put(f'res_{key}_{kn}_hi', r.residual_hi)
        put(f'res_{key}_{kn}_without', l.residual_without_it); put(f'res_{key}_{kn}_cut', pct(1 - l.residual_without_it / l.residual), '{}')
        put(f'res_{key}_{kn}_fold', l.most_influential_fold, '{}'); put(f'res_{key}_{kn}_medfold', l.median_fold_residual)
LC = rd('learning_curve_fit.csv'); sm = LC[(LC.kind == 'sim') & (LC.quantity == 'E_exp')]
put('lc_sim_maxdev', sm.intercept_minus_oracle.abs().max(), '{:.3f}'); put('lc_sim_maxdev_quad', sm.intercept_quad_minus_oracle.abs().max(), '{:.3f}')
r = LC[(LC.kind == 'real') & (LC.matrix == 'block60') & (LC.metric == 'per_bench') & (LC.sel == 'random') & (LC.k == 48)].iloc[0]
put('lc_blk_int', r.intercept); put('lc_blk_quad', r.intercept_quad); put('lc_blk_em', r.E_at_M); put('lc_blk_orc', r.sim_oracle_ref)
put('lc_blk_minus', r.intercept_minus_sim_intercept); put('lc_blk_minus_lo', r.imsi_lo); put('lc_blk_minus_hi', r.imsi_hi)
r = LC[(LC.kind == 'real') & (LC.matrix == 'helm_mmlu') & (LC.metric == 'per_bench') & (LC.sel == 'random') & (LC.k == 40)].iloc[0]
put('lc_helm_int', r.intercept); put('lc_helm_quad', r.intercept_quad); put('lc_helm_em', r.E_at_M)
CK = rd('c_kappa_fit.csv')
for i, key in ((0, 'all'), (1, 'small')):
    r = CK.iloc[i]; put(f'ck_{key}', r.kappa, '{:.2f}'); put(f'ck_{key}_lo', r.lo, '{:.2f}'); put(f'ck_{key}_hi', r.hi, '{:.2f}'); put(f'ck_{key}_r2', r.R2, '{:.2f}'); put(f'ck_{key}_n', int(r.n_points), '{}')
put('ck_nsim', int(CK.n_sim_matrices.iloc[0]), '{}')
FC = rd('fcv.csv'); FC = FC[(FC.split == 'family') & (FC.target_set == 'random20')]
put('fc_n', len(FC), '{}'); put('fc_ratio_min', FC.F_cv_over_F_hist.min(), '{:.2f}'); put('fc_ratio_max', FC.F_cv_over_F_hist.max(), '{:.2f}')
KF = rd('kstar_fcv.csv'); KF = KF[(KF.split == 'family') & (KF.target_set == 'random20') & (KF.metric == 'per_bench') & (KF.selection == 'random') & (KF.floor_type == 'F_cv')]
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    f = FC[(FC.matrix == m) & (FC.metric == 'per_bench') & (FC.variant == 'pooled')].iloc[0]
    put(f'fc_{key}_floor', f.F_cv); put(f'fc_{key}_fhist', f.F_hist); put(f'fc_{key}_ratio', f.F_cv_over_F_hist, '{:.2f}')
    for eps in (0.05, 0.1, 0.2):
        d = KF[(KF.matrix == m) & (KF.eps == eps)].iloc[0]; e = int(round(eps * 100))
        put(f'fc_{key}_e{e}_real', '{:.0f}'.format(d.kstar_real) if not np.isnan(d.kstar_real) else 'n.r.', '{}')
        put(f'fc_{key}_e{e}_pred', '{:.0f}'.format(d.kstar_pred) if not np.isnan(d.kstar_pred) else 'n.r.', '{}')
    put(f'fc_{key}_errmax', d.err_at_kmax)
KC = rd('kstar_fcv.csv'); KC = KC[(KC.split == 'family') & (KC.target_set == 'random20') & (KC.metric == 'per_bench') & (KC.selection == 'random')]
for eps in (0.05, 0.1, 0.2):
    d = KC[(KC.matrix == 'block60') & (KC.floor_type == 'F_cv_complete') & (KC.eps == eps)].iloc[0]; put(f'fc_blk_cs_e{int(round(eps * 100))}_real', '{:.0f}'.format(d.kstar_real) if not np.isnan(d.kstar_real) else 'n.r.', '{}')
put('fc_eng_nr', int(((KC.matrix == 'eng_v2') & (KC.floor_type == 'F_cv') & (KC.status == 'not_reached')).sum()), '{}')
KT = rd('kstar_fcv.csv'); KT = KT[(KT.split == 'family') & (KT.target_set == 'random20') & (KT.matrix.isin(['block60', 'helm_mmlu'])) & (KT.floor_type == 'F_cv')]
KB = KT.dropna(subset=['kstar_pred', 'kstar_real'])
put('fct_cells', len(KT), '{}'); put('fct_reached', int((KT.status == 'reached').sum()), '{}'); put('fct_predmiss', int(KT.kstar_pred.isna().sum()), '{}')
put('fct_both', len(KB), '{}'); put('fct_above', int((KB.kstar_pred > KB.kstar_real).sum()), '{}'); put('fct_below', int((KB.kstar_pred < KB.kstar_real).sum()), '{}'); put('fct_equal', int((KB.kstar_pred == KB.kstar_real).sum()), '{}')
_f2 = FC[(FC.matrix.isin(['block60', 'helm_mmlu'])) & (FC.variant == 'pooled')]
put('fct_ratio_min', _f2.F_cv_over_F_hist.min(), '{:.2f}'); put('fct_ratio_max', _f2.F_cv_over_F_hist.max(), '{:.2f}')
# ------------------------------------------------------------------ history-only floor-free k_q (kcv_real_kq.csv, kcv_sim_coverage.csv, kcv_vs_outer.csv; post hoc)
KQ = rd('kcv_real_kq.csv')
put('kq_cells', len(KQ), '{}'); put('kq_matrices', KQ.matrix.nunique(), '{}')
put('kq_open_cells', int(KQ.hi.isna().sum()), '{}'); put('kq_nr_cells', int(KQ.k.isna().sum()), '{}')
for q, w in ((0.5, 'half'), (0.6, 'six'), (0.7, 'seven'), (0.8, 'eight')):
    Q = KQ[KQ.q == q]
    put(f'kq_{w}_min', int(Q.k.min()), '{}'); put(f'kq_{w}_max', int(Q.k.max()), '{}')
    put(f'kq_{w}_fin', int(Q.hi.notna().sum()), '{}'); put(f'kq_{w}_open', int(Q.hi.isna().sum()), '{}'); put(f'kq_{w}_nr', int(Q.k.isna().sum()), '{}')
for m, key in (('block60', 'blk'), ('helm_mmlu', 'helm')):
    for q in (0.5, 0.6, 0.7, 0.8):
        d = KQ[(KQ.matrix == m) & (KQ.q == q)].iloc[0]; t = int(round(q * 10))
        put(f'kq_{key}_q{t}', 'n.r.' if np.isnan(d.k) else '{:.0f}'.format(d.k), '{}')
        put(f'kq_{key}_q{t}_lo', '{:.0f}'.format(d.lo), '{}'); put(f'kq_{key}_q{t}_hi', 'open' if np.isnan(d.hi) else '{:.0f}'.format(d.hi), '{}')
KS = pd.read_csv(os.path.join(R, 'kcv_sim_coverage.csv'), dtype={'tau': str}); KS = KS[(KS.tau == 'all') & (KS.cfg == 'all')]
put('kq_sim_runs', int(KS.runs.iloc[0]), '{}')
assert (KS.runs == KS.runs.iloc[0]).all()
for q, w in ((0.5, 'five'), (0.6, 'six'), (0.7, 'seven'), (0.8, 'eight')):
    d = KS[KS.q == q].iloc[0]
    put(f'kq_sim_reached_{w}', int(d.n_true_reached), '{}'); put(f'kq_cov_reached_{w}', 100 * d.cov_true_reached, '{:.1f}')
    put(f'kq_cov_{w}', 100 * d.coverage, '{:.1f}'); put(f'kq_sim_open_{w}', 100 * d.open_upper, '{:.0f}')
KO = rd('kcv_vs_outer.csv'); KO = KO[KO.kind == 'kq']
put('kq_outer_n', len(KO), '{}'); put('kq_outer_in', int(KO.outer_inside_inner_interval.astype(bool).sum()), '{}')
put('kq_outer_miss_eng', int(((~KO.outer_inside_inner_interval.astype(bool)) & (KO.matrix == 'eng_v2')).sum()), '{}')
# ------------------------------------------------------------------ language-model matrices (llm/*.csv; post hoc)
LC = rd('llm/claims.csv'); LC = LC[LC.split == 'family']
LP = rd('llm/paired.csv'); LP = LP[(LP.split == 'family') & (LP.pair == 'ridge-vs-ppca|random')]
LL = rd('llm/law_ratio.csv'); LL = LL[LL.split == 'family']
LLM = {'lite28': 'lite', 'olb2': 'olbv', 'olb12': 'olbo', 'olb1': 'olbu'}
for m, key in LLM.items():
    g = LC[(LC.matrix == m) & (LC.claim_id == 'sel_greedyA')].iloc[0]
    put(f'llm_{key}_greedy_hold', int(g.n_cells_hold), '{}'); put(f'llm_{key}_greedy_n', int(g.n_cells), '{}')
    r = LC[(LC.matrix == m) & (LC.claim_id == 'inf_ridge')].iloc[0]
    put(f'llm_{key}_ridge_hold', int(r.n_cells_hold), '{}'); put(f'llm_{key}_ridge_n', int(r.n_cells), '{}')
    d = LP[(LP.matrix == m) & (LP.k == 3)].iloc[0]
    put(f'llm_{key}_ridge_k3', 1e3 * d['diff'], '{:.1f}'); put(f'llm_{key}_ridge_k3_lo', 1e3 * d.lo, '{:.1f}'); put(f'llm_{key}_ridge_k3_hi', 1e3 * d.hi, '{:.1f}')
    for suf, nm in (('', m), ('_perm', m + '_permuted_columns'), ('_rank', m + '_rank1_noise')):
        x = LL[LL.matrix == nm]; ex = (x.ratio_lo > 1) | (x.ratio_hi < 1)
        put(f'llm_{key}_law{suf}_excl', int(ex.sum()), '{}'); put(f'llm_{key}_law{suf}_n', len(x), '{}'); put(f'llm_{key}_law{suf}_below', int((x.ratio_hi < 1).sum()), '{}')
_lm = LL[LL.matrix.isin(list(LLM))]; _ex = (_lm.ratio_lo > 1) | (_lm.ratio_hi < 1)
put('llm_law_n', len(_lm), '{}'); put('llm_law_excl', int(_ex.sum()), '{}'); put('llm_law_below', int((_lm.ratio_hi < 1).sum()), '{}')
_lx = _lm[_lm.matrix != 'olb1']; _lxe = (_lx.ratio_lo > 1) | (_lx.ratio_hi < 1)
put('llm_law_noolbu_n', len(_lx), '{}'); put('llm_law_noolbu_excl', int(_lxe.sum()), '{}'); put('llm_law_noolbu_below', int((_lx.ratio_hi < 1).sum()), '{}')
_ci = (LP.hi < 0); put('llm_ridge_better_n', int(_ci[(LP.k == 3)].sum()), '{}'); put('llm_ridge_mat_n', int((LP.k == 3).sum()), '{}')
KC0 = rd('kcv_vs_outer.csv'); KC0 = KC0[(KC0.kind == 'curve') & (KC0.matrix == 'eng_v2')].iloc[0]
put('kq_eng_e0_inner', KC0.E0_inner, '{:.2f}'); put('kq_eng_e0_outer', KC0.E0_outer, '{:.2f}')
KC1 = rd('kcv_vs_outer.csv'); KC1 = KC1[(KC1.kind == 'curve') & (KC1.matrix == 'block60')].iloc[0]
put('kq_blk_e0_inner', KC1.E0_inner, '{:.2f}'); put('kq_blk_e0_outer', KC1.E0_outer, '{:.2f}')
for m, key in LLM.items():
    for cid, w in (('sel_qr', 'qr'), ('sel_highvar', 'hv'), ('sel_wrapper', 'wrap')):
        g = LC[(LC.matrix == m) & (LC.claim_id == cid)].iloc[0]; put(f'llm_{key}_{w}_hold', int(g.n_cells_hold), '{}')
_rm = open(os.path.join(R, '..', 'code', 'README.md')).read()
_mm = re.search(r'([0-9,]+) CPU-seconds . ([0-9.]+) CPU-hours', _rm)
put('compute_cpu_s', _mm.group(1), '{}'); put('compute_cpu_h', _mm.group(2), '{}')
with open(OUT, 'w') as fh:
    fh.write('% generated by paper/scripts/make_numbers.py from results/*.csv; do not edit\n')
    for n in sorted(M): fh.write('\\newcommand{\\%s}{%s}\n' % (n, M[n]))
print(len(M), 'macros')
