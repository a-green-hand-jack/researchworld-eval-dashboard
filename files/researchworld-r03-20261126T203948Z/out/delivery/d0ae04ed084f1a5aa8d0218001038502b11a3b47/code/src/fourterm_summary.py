"""Summaries of src/fourterm.py runs (post hoc, experiment-repo#5). usage: python -m src.fourterm_summary FT_ROOT RESULTS_DIR [--B 1000]
Writes results/fourterm*.csv, learning_curve_fit.csv, c_vs_r_over_Mtilde.csv, fcv.csv, kstar_fcv.csv, fourterm_vs_study.csv. Cluster = held-out family (fold); every interval is a
family-clustered bootstrap (resample folds with replacement, weights = number of test models for error terms, also for sigma2, F_hist and floor_bias so that the identity E_exp = F_hist + floor bias + law term + estimation holds in the table; M, Mtilde unweighted)."""
import os, sys, glob, pickle, re, argparse
import numpy as np, pandas as pd
from .rules import first_k

ap = argparse.ArgumentParser(); ap.add_argument('root'); ap.add_argument('out'); ap.add_argument('--B', type=int, default=1000); ap.add_argument('--agg', default='/hutian/data/agg'); ap.add_argument('--fcv-root', default='/hutian/data/ft_fcv')
a = ap.parse_args(); B = a.B
AGGDIR = {('helm_mmlu', 'family'): 'helm_family', ('block60', 'family'): 'block60_family', ('block40', 'family'): 'block40_family', ('eng_v2', 'family'): 'eng_v2_family'}
AGGDIR_NAMES = {m for m, _ in AGGDIR}
LONG = ['E_meas', 'E_exp', 'E_orc', 'E_law_fit', 'sigma2', 'F_hist']


def load(d):
    recs, fcv = [], []
    for fn in sorted(glob.glob(os.path.join(d, 'fold_*.pkl'))):
        r = pickle.load(open(fn, 'rb')); recs += r['recs']; fcv += r['fcv']
    return pd.DataFrame(recs), pd.DataFrame(fcv)


mats = {}
for d in sorted(glob.glob(os.path.join(a.root, '*'))):
    n = re.sub(r'^(sim\d+s\d+)_', r'\1:', os.path.basename(d)); recs, fcv = load(d)
    fd = os.path.join(a.fcv_root, os.path.basename(d))
    if os.path.isdir(fd): fcv = pd.DataFrame([x for fn in sorted(glob.glob(os.path.join(fd, 'fcv_*.pkl'))) for x in pickle.load(open(fn, 'rb'))['fcv']])
    if recs.empty: continue
    mats[n] = (recs, fcv)
print('matrices', {k: (v[0].group.nunique()) for k, v in mats.items()})
RANK = {n: int(v[0]['rank'].iloc[0]) for n, v in mats.items()}
is_sim = lambda n: n.startswith('sim')


def boot_idx(G, rng):
    idx = rng.integers(0, G, (B, G)); return np.stack([np.bincount(i, minlength=G) for i in idx]).astype(float)


def wmean(A, w, cnt):
    """A: G x C. Returns point, lo, hi per column (weighted by w, bootstrap counts cnt B x G)."""
    ok = ~np.isnan(A); A0 = np.where(ok, A, 0.0)
    pt = (w[:, None] * A0).sum(0) / (w[:, None] * ok).sum(0)
    cw = cnt * w[None]; num = cw @ A0; den = cw @ ok.astype(float)
    bs = num / np.maximum(den, 1e-12)
    return pt, np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0), bs


def group_table(recs):
    """per group x (frac, sel, k, metric) means over reps and subsamples of every quantity; returns dict metric -> DataFrame columns quantities, plus nT weights"""
    out = {}
    for m, sfx in (('per_bench', 'pb'), ('aggregate', 'agg')):
        cols = {}
        for q, c in (('E_meas', 'E_meas'), ('E_exp', 'E_exp'), ('E_orc', 'E_orc'), ('E_law_fit', 'E_law_fit'), ('sigma2', 'sigma2'), ('F_hist', 'F_hist')):
            src = f'{c}_{sfx}' if c not in ('sigma2', 'F_hist') else f'{c}_{sfx}'
            if src in recs.columns: cols[q] = src
        d = recs[['group', 'frac', 'sub', 'rep', 'sel', 'k', 'M', 'Mtilde', 'n_test'] + list(cols.values())].rename(columns={v: k for k, v in cols.items()})
        g = d.groupby(['group', 'frac', 'sel', 'k'], observed=True).mean(numeric_only=True).reset_index()
        if 'sigma2' in g:
            g['floor_bias'] = g.sigma2 - g.F_hist
            if 'E_orc' in g: g['law_term'] = g.E_orc - g.sigma2; g['est_exp'] = g.E_exp - g.E_orc; g['est_meas'] = g.E_meas - g.E_orc
        out[m] = g
    return out


rng = np.random.default_rng(0); CNT = {}; GT = {}
LONGROWS, FITROWS, bootstore = [], [], {}
for n, (recs, fcv) in mats.items():
    G = recs.group.nunique(); cnt = CNT.setdefault(G, boot_idx(G, rng)); gt = GT[n] = group_table(recs)   # one resample matrix per fold count: matrices with the same folds (a real matrix and its simulations) share it, which pairs their bootstrap differences
    for metric, g in gt.items():
        qs = [q for q in ['E_meas', 'E_exp', 'E_orc', 'E_law_fit', 'sigma2', 'F_hist', 'floor_bias', 'law_term', 'est_exp', 'est_meas'] if q in g.columns]
        keys = g[['frac', 'sel', 'k']].drop_duplicates().sort_values(['frac', 'sel', 'k']).values
        groups = sorted(g.group.unique())
        for q in qs + ['M', 'Mtilde']:
            P = g.pivot_table(index='group', columns=['frac', 'sel', 'k'], values=q).reindex(groups)
            W = g.pivot_table(index='group', columns=['frac', 'sel', 'k'], values='n_test').reindex(groups).iloc[:, 0].values.astype(float)
            pt, lo, hi, bs = wmean(P.values, W if q not in ('M', 'Mtilde') else np.ones(len(groups)), cnt)
            bootstore[(n, metric, q)] = (P.columns, pt, bs)
            for j, (fr, sel, k) in enumerate(P.columns):
                LONGROWS.append(dict(matrix=n, kind='sim' if is_sim(n) else 'real', rank=RANK[n], metric=metric, frac=fr, sel=sel, k=k, quantity=q, value=pt[j], lo=lo[j], hi=hi[j], n_folds=G))
L = pd.DataFrame(LONGROWS)
# M, Mtilde as columns of the long table are kept as quantities; split them out
meta = L[L.quantity.isin(['M', 'Mtilde'])].pivot_table(index=['matrix', 'frac', 'sel', 'k', 'metric'], columns='quantity', values='value').reset_index()
Lq = L[~L.quantity.isin(['M', 'Mtilde'])].merge(meta, on=['matrix', 'frac', 'sel', 'k', 'metric'], how='left')
Lq.to_csv(os.path.join(a.out, 'fourterm.csv'), index=False); print('fourterm.csv', len(Lq))

# ---- pooled over simulation seeds
S = Lq[Lq.kind == 'sim'].copy(); S['family'] = S.matrix.str.replace(r'^(sim\d+)s\d+:(.*)$', r'\1:\2', regex=True)
pool = S.groupby(['family', 'rank', 'metric', 'frac', 'sel', 'k', 'quantity']).agg(mean_over_seeds=('value', 'mean'), sd_over_seeds=('value', 'std'), n_seeds=('value', 'size'), Mtilde=('Mtilde', 'mean')).reset_index()
pool.to_csv(os.path.join(a.out, 'fourterm_pooled.csv'), index=False)

# ---- residual real - simulated at the same k (misspecification + shift), real family-bootstrap interval, sim spread over seeds
res = []
for real, fam in (('block60', 'sim8:block60'), ('helm_mmlu', 'sim2:helm_mmlu')):
    if real not in mats: continue
    for metric in ('per_bench', 'aggregate'):
        for q_real, q_sim in (('E_meas', 'E_meas'), ('E_meas', 'E_exp'), ('F_hist', 'F_hist')):
            cols, pt, bs = bootstore[(real, metric, q_real)]
            sp = pool[(pool.family == fam) & (pool.metric == metric) & (pool.quantity == q_sim)].set_index(['frac', 'sel', 'k'])
            for j, (fr, sel, k) in enumerate(cols):
                if fr != 1.0 or (fr, sel, k) not in sp.index: continue
                s = sp.loc[(fr, sel, k)]
                d = pt[j] - s.mean_over_seeds; dl, dh = np.percentile(bs[:, j] - s.mean_over_seeds, [2.5, 97.5])
                sims = [m for m in mats if is_sim(m) and re.sub(r'^(sim\d+)s\d+:(.*)$', r'\1:\2', m) == fam and (m, metric, q_sim) in bootstore and bootstore[(m, metric, q_sim)][0].equals(cols)]
                bsd = bs[:, j] - np.mean([bootstore[(m, metric, q_sim)][2][:, j] for m in sims], 0)   # paired: same folds resampled in the real matrix and in every seed
                pl, ph = np.percentile(bsd, [2.5, 97.5])
                res.append(dict(real_matrix=real, sim_family=fam, metric=metric, real_quantity=q_real, sim_quantity=q_sim, sel=sel, k=k, real_value=pt[j], sim_mean=s.mean_over_seeds, sim_sd_over_seeds=s.sd_over_seeds,
                                n_seeds=s.n_seeds, residual=d, residual_lo=pl, residual_hi=ph, residual_lo_unpaired=dl, residual_hi_unpaired=dh))
pd.DataFrame(res).to_csv(os.path.join(a.out, 'fourterm_residual.csv'), index=False) if res else None

# ---- leave-one-family-out check of the real - simulated residual (E_meas, random selection, k = 10 and kmax): does one held-out family drive it?
loo = []
for real, fam in (('block60', 'sim8:block60'), ('helm_mmlu', 'sim2:helm_mmlu')):
    if real not in mats: continue
    sims = [m for m in mats if is_sim(m) and re.sub(r'^(sim\d+)s\d+:(.*)$', r'\1:\2', m) == fam]
    for metric in ('per_bench', 'aggregate'):
        gr = GT[real][metric]; kmx = int(gr.k.max())
        for k in (10, kmx):
            r_ = gr[(gr.frac == 1.0) & (gr.sel == 'random') & (gr.k == k)].set_index('group'); w = r_.n_test
            sm = pd.concat([GT[m][metric].query('frac == 1.0 and sel == "random" and k == @k').set_index('group').E_meas for m in sims], axis=1).mean(1).reindex(r_.index)
            d = (r_.E_meas - sm); full = (d * w).sum() / w.sum()
            lo = {g_: ((d.drop(g_) * w.drop(g_)).sum() / w.drop(g_).sum()) for g_ in d.index}; worst = max(lo, key=lambda g_: abs(lo[g_] - full))
            loo.append(dict(real_matrix=real, metric=metric, k=k, residual=full, loo_min=min(lo.values()), loo_max=max(lo.values()), most_influential_fold=worst, residual_without_it=lo[worst],
                            median_fold_residual=float(d.median()), share_folds_positive=float((d > 0).mean()), n_folds=len(d)))
pd.DataFrame(loo).to_csv(os.path.join(a.out, 'fourterm_residual_loo.csv'), index=False)

# ---- learning curve: E against 1/Mtilde (frac = .25, .5, 1), linear fit with family-bootstrap interval
fit = []
for n, (recs, _) in mats.items():
    kmax = int(recs.k.max())
    for metric in ('per_bench', 'aggregate'):
        for q in ('E_meas', 'E_exp'):
            if (n, metric, q) not in bootstore: continue
            cols, pt, bs = bootstore[(n, metric, q)]
            cm, mt, _ = bootstore[(n, metric, 'Mtilde')]
            oq = bootstore.get((n, metric, 'E_orc'))
            for sel in ('random', 'greedyA'):
                for k in (10, kmax):
                    idx = [j for j, (fr, s, kk) in enumerate(cols) if s == sel and kk == k]
                    fr = np.array([cols[j][0] for j in idx]); o = np.argsort(fr); idx = [idx[i] for i in o]
                    if len(idx) < 3: continue
                    x = 1.0 / mt[idx]
                    sl, ic = np.polyfit(x, pt[idx], 1)
                    bsl, bic = zip(*[np.polyfit(x, bs[b, idx], 1) for b in range(len(bs))])
                    # curvature check: the curve is convex in 1/Mtilde (higher-order terms), so the 3-point line undershoots the intercept; quadratic through the 3 points and the line through the two largest M
                    qc = np.polyfit(x, pt[idx], 2)[2]; bqc = [np.polyfit(x, bs[b, idx], 2)[2] for b in range(len(bs))]; l2 = np.polyfit(x[-2:], pt[idx][-2:], 1)[1]
                    row = dict(matrix=n, kind='sim' if is_sim(n) else 'real', rank=RANK[n], metric=metric, quantity=q, sel=sel, k=k, n_points=len(idx), slope=sl, slope_lo=np.percentile(bsl, 2.5), slope_hi=np.percentile(bsl, 97.5),
                               intercept=ic, intercept_lo=np.percentile(bic, 2.5), intercept_hi=np.percentile(bic, 97.5), intercept_quad=qc, intercept_quad_lo=np.percentile(bqc, 2.5), intercept_quad_hi=np.percentile(bqc, 97.5),
                               intercept_last2=l2, E_at_M=pt[idx[-1]], x_full=x[-1])
                    if oq is not None:
                        oc, opt, obs = oq; oj = [j for j, c in enumerate(oc) if c == (1.0, sel, k)][0]
                        row['E_oracle_full'] = opt[oj]; row['intercept_minus_oracle'] = ic - opt[oj]; row['intercept_quad_minus_oracle'] = qc - opt[oj]; row['intercept_last2_minus_oracle'] = l2 - opt[oj]
                        d = np.array(bic) - obs[:, oj]; row['int_minus_orc_lo'], row['int_minus_orc_hi'] = np.percentile(d, [2.5, 97.5])
                    fit.append(row)
F = pd.DataFrame(fit)
F['family'] = F.matrix.str.replace(r'^(sim\d+)s\d+:(.*)$', r'\1:\2', regex=True)
# real matrices: intercept against the mean oracle of the matching simulated family
ref = {'block60': 'sim8:block60', 'helm_mmlu': 'sim2:helm_mmlu'}
F['sim_oracle_ref'] = np.nan
for i, r in F[F.kind == 'real'].iterrows():
    if r.matrix in ref:
        p = pool[(pool.family == ref[r.matrix]) & (pool.metric == r.metric) & (pool.quantity == 'E_orc') & (pool.frac == 1.0) & (pool.sel == r.sel) & (pool.k == r.k)]
        if len(p): F.loc[i, 'sim_oracle_ref'] = p.mean_over_seeds.iloc[0]
        # same-estimator reference: mean intercept of the simulated family (so the line's convexity bias cancels in the difference)
        q = F[(F.family == ref[r.matrix]) & (F.metric == r.metric) & (F.quantity == r.quantity) & (F.sel == r.sel) & (F.k == r.k)]
        if len(q):
            F.loc[i, 'sim_intercept_ref'] = q.intercept.mean(); F.loc[i, 'intercept_minus_sim_intercept'] = r.intercept - q.intercept.mean()
            F.loc[i, 'imsi_lo'] = r.intercept_lo - q.intercept.mean(); F.loc[i, 'imsi_hi'] = r.intercept_hi - q.intercept.mean()
            F.loc[i, 'sim_intercept_quad_ref'] = q.intercept_quad.mean(); F.loc[i, 'intercept_quad_minus_sim_quad'] = r.intercept_quad - q.intercept_quad.mean()
F.to_csv(os.path.join(a.out, 'learning_curve_fit.csv'), index=False); print('learning_curve_fit.csv', len(F))

# ---- c = estimation / sigma2 against r / Mtilde (sim matrices)
cr = []
for n in [m for m in mats if is_sim(m)]:
    recs = mats[n][0]; kmax = int(recs.k.max())
    sub = Lq[(Lq.matrix == n) & Lq.quantity.isin(['est_exp', 'est_meas', 'sigma2'])]
    for (metric, fr, sel, k), d in sub.groupby(['metric', 'frac', 'sel', 'k']):
        if k not in (10, kmax): continue
        v = d.set_index('quantity'); sg = v.value['sigma2']; Mt = v.Mtilde['sigma2']
        cr.append(dict(matrix=n, family=re.sub(r'^(sim\d+)s\d+:(.*)$', r'\1:\2', n), rank=RANK[n], metric=metric, frac=fr, sel=sel, k=k, kmax=kmax, Mtilde=Mt, r_over_Mtilde=RANK[n] / Mt, sigma2=sg,
                       c_exp=v.value['est_exp'] / sg, c_exp_lo=v.lo['est_exp'] / sg, c_exp_hi=v.hi['est_exp'] / sg, c_meas=v.value['est_meas'] / sg,
                       kappa_exp=v.value['est_exp'] / sg / (RANK[n] / Mt)))
C = pd.DataFrame(cr); C.to_csv(os.path.join(a.out, 'c_vs_r_over_Mtilde.csv'), index=False)
if len(C):
    kap_rows = []
    for label, cap in (('all', np.inf), ('r/Mtilde <= 0.1', 0.1)):
        z = C[(C.sel == 'random') & (C.k == C.kmax) & (C.metric == 'per_bench') & (C.r_over_Mtilde <= cap)]
        xs, ys = z.r_over_Mtilde.values, z.c_exp.values
        kap = (xs * ys).sum() / (xs ** 2).sum(); r2 = 1 - ((ys - kap * xs) ** 2).sum() / ((ys - ys.mean()) ** 2).sum()
        fam = sorted(z.matrix.unique()); bk = []
        for _ in range(B):
            pick = rng.choice(fam, len(fam)); zz = pd.concat([z[z.matrix == m] for m in pick]); bk.append((zz.r_over_Mtilde * zz.c_exp).sum() / (zz.r_over_Mtilde ** 2).sum())
        print(f'c = kappa r/Mtilde through origin (random, kmax, per_bench, {label}): kappa={kap:.2f} [{np.percentile(bk,2.5):.2f},{np.percentile(bk,97.5):.2f}] R2={r2:.2f} n={len(z)}')
        kap_rows.append(dict(fit='c_exp ~ kappa * r/Mtilde, through origin', subset=label, sel='random', k='kmax', metric='per_bench', kappa=kap, lo=np.percentile(bk, 2.5), hi=np.percentile(bk, 97.5), R2=r2, n_points=len(z), n_sim_matrices=len(fam)))
    pd.DataFrame(kap_rows).to_csv(os.path.join(a.out, 'c_kappa_fit.csv'), index=False)

# ---- consistency of the fixed-rank run with the study's tuned PPCA arm (curve.csv, frac = 1, random20)
cv = pd.read_csv(os.path.join(a.out, 'curve.csv')); cv = cv[(cv.inference == 'ppca') & (cv.units == 'z') & (cv.target_set == 'random20') & (cv.split == 'family')]
chk = []
for n in [m for m in mats if not is_sim(m)]:
    for metric, mm in (('per_bench', 'per_bench'), ('aggregate', 'aggregate')):
        q = Lq[(Lq.matrix == n) & (Lq.quantity == 'E_meas') & (Lq.metric == metric) & (Lq.frac == 1.0)]
        for r in q.itertuples():
            c = cv[(cv.matrix == n) & (cv.selection == r.sel) & (cv.k == r.k) & (cv.metric == mm)]
            if len(c): chk.append(dict(matrix=n, metric=metric, sel=r.sel, k=r.k, fixed_rank_E=r.value, fixed_lo=r.lo, fixed_hi=r.hi, study_ppca_E=c.err_mean.iloc[0], study_lo=c.ci_lo.iloc[0], study_hi=c.ci_hi.iloc[0], rank_fixed=RANK[n]))
pd.DataFrame(chk).to_csv(os.path.join(a.out, 'fourterm_vs_study.csv'), index=False)

# ---- F_cv and k* relative to it
fr_ = []; ks_ = []
law_all = pd.read_csv(os.path.join(a.out, 'law_pred.csv'))
for n in [m for m in mats if not is_sim(m)]:
    split = 'family'
    if (n, split) not in AGGDIR: continue
    fcv = mats[n][1]; groups = sorted(fcv.group.unique()); cnt = boot_idx(len(groups), rng)
    E = pd.read_parquet(os.path.join(a.agg, AGGDIR[(n, split)], 'errors.parquet')); Lw = pd.read_parquet(os.path.join(a.agg, AGGDIR[(n, split)], 'law.parquet'))
    E['agg2_z'] = E.agg_z ** 2
    for tset in ['rand'] + sorted({r for r in fcv.rep.unique() if r.startswith('cat:')}):
        sel_rows = fcv[fcv.rep.str.startswith('rand')] if tset == 'rand' else fcv[fcv.rep == tset]
        tsl = 'random20' if tset == 'rand' else 'category:' + tset[4:]
        for metric, col, variant in (('per_bench', 'F_cv_pb', 'pooled'), ('aggregate', 'F_cv_agg', 'pooled'), ('per_bench', 'F_cvc_pb', 'complete_S'), ('aggregate', 'F_cvc_agg', 'complete_S')):
            if col not in sel_rows: continue
            P = sel_rows.groupby('group')[col].mean().reindex(groups).values[:, None]
            pt, lo, hi, _ = wmean(P, np.ones(len(groups)), cnt); fcv_v = float(pt[0])
            if not np.isfinite(fcv_v): continue
            mS = float(sel_rows.groupby('group').mean_S.mean().mean()) if variant == 'pooled' else np.nan
            nrow = int(sel_rows.groupby('group')['n_rows' if variant == 'pooled' else 'n_rows_c'].mean().sum())
            lw = law_all[(law_all.matrix == n) & (law_all.split == split) & (law_all.target_set == tsl) & (law_all.metric == metric)]
            Fh = float(lw.F.iloc[0]) if len(lw) else np.nan
            fr_.append(dict(matrix=n, split=split, target_set=tsl, metric=metric, variant=variant, mean_S=mS, n_rows_per_rep=nrow, F_cv=fcv_v, F_cv_lo=float(lo[0]), F_cv_hi=float(hi[0]), F_hist=Fh, F_cv_over_F_hist=fcv_v / Fh if Fh == Fh else np.nan,
                            n_folds=len(groups), n_test_models=int(fcv.drop_duplicates('group').n_test.sum())))
            # k*: realised (family bootstrap of the study's own ppca curve) and predicted (law excess on top of the floor)
            prefix = 'rand' if tset == 'rand' else tset
            Ep = E[(E.rep.str.startswith(prefix) if tset == 'rand' else E.rep == tset) & (E.arm == 'ppca')]
            Lp = Lw[(Lw.rep.str.startswith(prefix)) if tset == 'rand' else (Lw.rep == tset)]
            value = 'mse_z' if metric == 'per_bench' else 'agg2_z'
            m = Ep.groupby(['group', 'model', 'sel', 'k'], observed=True)[value].mean().reset_index()
            gs = m.groupby(['group', 'sel', 'k'], observed=True)[value].agg(['sum', 'count']).reset_index()
            gl = sorted(gs.group.unique()); gi = {x: i for i, x in enumerate(gl)}; cn = boot_idx(len(gl), rng)
            pc = Lp.groupby('k')[['rand', 'greedy'] if metric == 'per_bench' else ['randagg', 'greedyagg']].mean().reset_index(); Fl = Lp.F.mean() if metric == 'per_bench' else Lp.Fagg.mean()
            for sel, pcol in (('random', pc.columns[1]), ('greedyA', pc.columns[2])):
                g2 = gs[gs.sel == sel].sort_values('k'); kk = sorted(g2.k.unique())
                Sm = np.zeros((len(gl), len(kk))); Cm = np.zeros_like(Sm)
                for grp_, k_, s_, c_ in zip(g2['group'], g2['k'], g2['sum'], g2['count']): Sm[gi[grp_], kk.index(k_)] = s_; Cm[gi[grp_], kk.index(k_)] = c_
                curve = Sm.sum(0) / Cm.sum(0); bsc = (cn @ Sm) / np.maximum(cn @ Cm, 1e-12)
                for floor_name, floor in ((('F_cv' if variant == 'pooled' else 'F_cv_complete'), fcv_v),):  # the F_hist version of k* is kstar.csv (floor_type F_hist); not recomputed here
                    for eps in (0.05, 0.1, 0.2):
                        thr = (1 + eps) * floor
                        kr = first_k(kk, curve, thr); kb = np.array([first_k(kk, bsc[b], thr) for b in range(B)]); kbi = np.where(np.isnan(kb), np.inf, kb)
                        klo, khi = (float(np.percentile(kbi, q, method='lower' if q < 50 else 'higher')) for q in (2.5, 97.5))
                        pk = pc[['k', pcol]].values; kp = first_k(pk[:, 0], pk[:, 1] + floor, thr)
                        ks_.append(dict(matrix=n, split=split, target_set=tsl, metric=metric, selection=sel, inference='ppca', floor_type=floor_name, eps=eps, floor=floor, kstar_pred=kp, kstar_real=kr,
                                        kstar_real_lo=klo if np.isfinite(klo) else np.nan, kstar_real_hi=khi if np.isfinite(khi) else np.nan, frac_not_reached=float(np.isnan(kb).mean()), err_at_kmax=float(curve[-1]),
                                        status='reached' if kr == kr else 'not_reached'))
KF = pd.DataFrame(ks_); KF['source'] = 'this run (study ppca curve, F_cv floor)'
KS0 = pd.read_csv(os.path.join(a.out, 'kstar.csv'))   # the pre-declared F_hist version, copied unchanged so the two floors sit side by side
KS0 = KS0[(KS0.floor_type == 'F_hist') & (KS0.inference == 'ppca') & (KS0.split == 'family') & KS0.matrix.isin(list(AGGDIR_NAMES)) & KS0.selection.isin(['random', 'greedyA']) & KS0.eps.isin([0.05, 0.1, 0.2])
          & (KS0.target_set.isin(KF.target_set.unique()))].drop(columns=['units']); KS0['source'] = 'kstar.csv (copied)'
pd.concat([KF, KS0[KF.columns]], ignore_index=True).sort_values(['matrix', 'target_set', 'metric', 'selection', 'eps', 'floor_type']).to_csv(os.path.join(a.out, 'kstar_fcv.csv'), index=False)
pd.DataFrame(fr_).to_csv(os.path.join(a.out, 'fcv.csv'), index=False)
print('fcv', len(fr_), 'kstar_fcv', len(ks_))

# ---- compact table of the four terms (frac = 1; k = 10 and kmax; mean and sd over simulation seeds): E_exp = F_hist + floor_bias + law_term + estimation (exact identity, checked)
Pq = pool[pool.frac == 1.0].pivot_table(index=['family', 'rank', 'metric', 'sel', 'k'], columns='quantity', values='mean_over_seeds')
Ps = pool[pool.frac == 1.0].pivot_table(index=['family', 'rank', 'metric', 'sel', 'k'], columns='quantity', values='sd_over_seeds').add_suffix('_sd')
Pn = pool[pool.frac == 1.0].groupby(['family', 'rank', 'metric', 'sel', 'k']).n_seeds.first()
T4 = Pq.join(Ps).join(Pn).reset_index()
kmx = T4.groupby('family').k.transform('max'); T4 = T4[T4.k.isin([10]) | (T4.k == kmx)].copy(); T4['k_label'] = np.where(T4.k == 10, 'k10', 'kmax')
T4['identity_resid'] = T4.E_exp - (T4.F_hist + T4.floor_bias + T4.law_term + T4.est_exp)
assert T4.identity_resid.abs().max() < 1e-9, T4.identity_resid.abs().max()
for q in ('floor_bias', 'law_term', 'est_exp'): T4[q + '_share_of_E'] = T4[q] / T4.E_exp
T4.to_csv(os.path.join(a.out, 'fourterm_terms.csv'), index=False); print('fourterm_terms', len(T4))
