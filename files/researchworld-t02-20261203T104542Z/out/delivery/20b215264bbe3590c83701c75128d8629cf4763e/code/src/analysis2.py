"""Second-stage analyses for the Brief's Q1/Q2/P1 claims -> results/analysis/*.csv
usage: python3 src/analysis2.py results/main_runs.csv results/analysis

Estimators (named once; every table says which): right-censored log-normal (Tobit) regression with cell-specific scale
(stats.tobit_fit); cluster bootstrap over seed replicates (resampling the replicate index `rep` = seed - 100*exp_id,
which is the unit shared across the cells of one experiment); paired differences within (cell family, rep).
Outcome conventions as in analyze.py: A never fits (right-censored t_fit at budget), D fit but not generalized
(right-censored t_gen / delay), B generalizes at/before the fit (delay<=0; not in delay regressions), C grokking.
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats, analyze

DELTA_C = 0.3          # margin on c (Brief Q1a)
NB = 400               # bootstrap draws
SCHEMES = ('standard', 'norm-matched', 'mup')


def prep(path):
    d = analyze.load(path)
    global TF
    TF = d[d.arch == 'transformer'].copy()
    d = d[d.arch == 'mlp'].copy()
    d['rep'] = d.seed_init - 100 * d.exp_id
    d['lrwd'] = d.lr * d.wd
    d['ok99'] = d.out == 'C'
    # log t_fit: observed unless A (censored at budget)
    d['ln_tfit'] = np.log(np.where(d.tfit > 0, d.tfit, d.budget))
    d['cens_tfit'] = d.tfit < 0
    # log t_gen: observed when generalized; D (fit, not generalized) censored at budget; A excluded
    ok = d.out.isin(['B', 'C', 'D']) & (d.labels == 'true')
    d['ln_tgen'] = np.where(ok, np.log(np.where(d.tgen > 0, d.tgen, d.budget)), np.nan)
    d['cens_tgen'] = ok & (d.tgen < 0)
    d['ln_w'] = np.log(d.w)
    d['family'] = d.cell.str.replace(r'_s[\d.]+_', '_', regex=True).str.replace(r'_s[\d.]+$', '', regex=True)
    for nm in ('tot', 'E'):
        d[f'c_{nm}'] = d.delay * d.lrwd - np.log(d[f'n_{nm}_fit'] / d[f'n_{nm}_gen'])
    d['clock'] = d.delay * d.lrwd
    return d


def cell_mean(y, cens):
    """mean of a log-time with censoring: (mean, se, sd)."""
    y = np.asarray(y, float); cens = np.asarray(cens, bool)
    if len(y) < 3:
        return np.nan, np.nan, np.nan
    if cens.all():
        return np.nan, np.nan, np.nan     # no observed event: the mean of the censored distribution is not identified
    if cens.any():
        t = stats.tobit_fit(np.ones((len(y), 1)), y, cens)
        return t['b'][0], np.sqrt(t['cov_b'][0, 0]), float(np.exp(t['g'][0]))
    sd = y.std(ddof=1)
    return y.mean(), sd / np.sqrt(len(y)), sd


def trend(g, xcol, ycol, ccol):
    """Tobit slope of ycol on xcol with cell-specific scale; returns slope, se, n, n_cens."""
    g = g[g[ycol].notna()]
    if g[xcol].nunique() < 3 or len(g) < 8:
        return None
    X = np.c_[np.ones(len(g)), g[xcol].values]
    Z = pd.get_dummies(g.cell).values.astype(float)
    t = stats.tobit_fit(X, g[ycol].values, g[ccol].values.astype(bool), Z)
    se = float(np.sqrt(t['cov_b'][1, 1]))
    if not np.isfinite(se) and not g[ccol].any():   # numerically singular information matrix, no censoring: weighted least squares with per-cell variances
        res = g[ycol].values - X @ np.linalg.lstsq(X, g[ycol].values, rcond=None)[0]
        v = pd.Series(res ** 2).groupby(g.cell.values).transform('mean').values * len(g) / max(len(g) - 2, 1)
        W = 1 / np.maximum(v, 1e-12)
        cov = np.linalg.inv(X.T @ (X * W[:, None])); beta = cov @ X.T @ (W * g[ycol].values)
        return dict(slope=beta[1], se=float(np.sqrt(cov[1, 1])), n=len(g), n_cens=0, icpt=beta[0])
    return dict(slope=t['b'][1], se=se, n=len(g), n_cens=int(g[ccol].sum()), icpt=t['b'][0])


def mean_ci(x, lvl=0.95):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    n = len(x)
    if n < 2:
        return np.nan, np.nan, np.nan, n
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(n)
    h = stats.stats.t.ppf(0.5 + lvl / 2, n - 1) * se
    return m, m - h, m + h, n


# ---------------------------------------------------------------- Q2: t_fit and t_gen vs width, per cell and slopes
def tfit_tgen_tables(d):
    rows = []
    for c, g in d[d.labels == 'true'].groupby('cell'):
        r = dict(cell=c, exp=g.exp.iloc[0], scheme=g.param_scheme.iloc[0], p=g.p.iloc[0], op=g.op.iloc[0], alpha=g.alpha.iloc[0],
                 w=g.w.iloc[0], d=g.d.iloc[0], wd=g.wd.iloc[0], lr=g.lr.iloc[0], s=g.init_scale_s.iloc[0], eval_every=g.eval_every.iloc[0], n=len(g),
                 n_A=(g.out == 'A').sum(), n_B=(g.out == 'B').sum(), n_C=(g.out == 'C').sum(), n_D=(g.out == 'D').sum())
        m, se, sd = cell_mean(g.ln_tfit, g.cens_tfit); r.update(mean_ln_tfit=m, se_ln_tfit=se, sd_ln_tfit=sd, med_tfit=g.tfit[g.tfit >= 0].median(),
                                                                tfit_min=g.tfit[g.tfit >= 0].min(), tfit_max=g.tfit[g.tfit >= 0].max())
        gg = g[g.ln_tgen.notna()]
        m, se, sd = cell_mean(gg.ln_tgen, gg.cens_tgen); r.update(mean_ln_tgen=m, se_ln_tgen=se, sd_ln_tgen=sd, med_tgen=gg.tgen[gg.tgen >= 0].median())
        gg = g[g.ln_delay.notna() & g.has_delay]
        m, se, sd = cell_mean(gg.ln_delay, gg.cens); r.update(mean_ln_delay=m, se_ln_delay=se, sd_ln_delay=sd, med_delay=g.delay.median())
        for k in ('tfit', 'tgen', 'delay'):
            r[f'{k}_ci95_lo'] = r.get(f'mean_ln_{k}', np.nan) - 1.96 * r.get(f'se_ln_{k}', np.nan)
            r[f'{k}_ci95_hi'] = r.get(f'mean_ln_{k}', np.nan) + 1.96 * r.get(f'se_ln_{k}', np.nan)
        rows.append(r)
    ct = pd.DataFrame(rows)
    ct.to_csv(OUT + '/cell_tfit_tgen_delay.csv', index=False)
    # slopes: ln t_fit from E1fit (5-step grid); ln t_gen and ln delay from E1 (20-step grid), per scheme
    out = []
    for sc in SCHEMES:
        for wmin in (0, 64, 128):
            for resp, pref, cc in (('ln_tfit', 'E1fit_', 'cens_tfit'), ('ln_tgen', 'E1_', 'cens_tgen'), ('ln_delay', 'E1_', 'cens')):
                g = d[d.cell.str.startswith(pref) & (d.param_scheme == sc) & (d.w >= wmin)]
                t = trend(g, 'ln_w', resp, cc)
                if t:
                    out.append(dict(scheme=sc, response=resp, source=pref.rstrip('_'), wmin=wmin, wmax=g.w.max(), **t,
                                    slope_lo=t['slope'] - 1.96 * t['se'], slope_hi=t['slope'] + 1.96 * t['se'],
                                    min_median_tfit_steps=float(g.groupby('cell').tfit.median().min()) if resp == 'ln_tfit' else np.nan))
    tr = pd.DataFrame(out)
    tr.to_csv(OUT + '/width_slopes.csv', index=False)
    return ct, tr


# ---------------------------------------------------------------- c: formation cost per run and per cell
def c_tables(d):
    g = d[(d.out == 'C') & (d.labels == 'true')].copy()
    keep = ['run_id', 'cell', 'exp', 'p', 'op', 'alpha', 'w', 'd', 'param_scheme', 'wd', 'lr', 'lrwd', 'init_scale_s', 'out_mult', 'rep', 'tfit', 'tgen', 'delay',
            'clock', 'c_tot', 'c_E', 'n_tot_0', 'n_tot_fit', 'n_tot_gen', 'n_E_fit', 'n_E_gen']
    g[keep].to_csv(OUT + '/c_per_run.csv', index=False)
    rows = []
    for c, gg in g.groupby('cell'):
        r = dict(cell=c, exp=gg.exp.iloc[0], scheme=gg.param_scheme.iloc[0], p=gg.p.iloc[0], op=gg.op.iloc[0], alpha=gg.alpha.iloc[0], w=gg.w.iloc[0],
                 wd=gg.wd.iloc[0], lr=gg.lr.iloc[0], lrwd=gg.lrwd.iloc[0], s=gg.init_scale_s.iloc[0], gamma=gg.out_mult.iloc[0])
        for nm in ('c_tot', 'c_E', 'clock'):
            m, lo, hi, n = mean_ci(gg[nm])
            r.update({f'{nm}_mean': m, f'{nm}_lo': lo, f'{nm}_hi': hi, f'{nm}_sd': gg[nm].std(ddof=1) if n > 1 else np.nan})
        r['n_C'] = len(gg)
        r['ln_ratio_tot_mean'] = float(np.log(gg.n_tot_fit / gg.n_tot_gen).mean())
        rows.append(r)
    cb = pd.DataFrame(rows)
    cb.to_csv(OUT + '/c_by_cell.csv', index=False)
    return g, cb


# ---------------------------------------------------------------- C1 / Q1a: init-scale intervention
def s_pairs(d):
    """pairs (s vs s=1) within a family and replicate, both outcome C."""
    rows = []
    g = d[d.exp.isin(['E2', 'E2w', 'E6', 'E7']) & d.out.isin(['C', 'D']) & (d.labels == 'true')]
    g = g[g.cell.str.contains(r'_s[\d.]+', regex=True) & ~g.cell.str.contains('std')]
    for fam, gf in g.groupby('family'):
        base = gf[gf.init_scale_s == 1.0].set_index('rep')
        if not len(base):
            continue
        for s, gs in gf[gf.init_scale_s != 1.0].groupby('init_scale_s'):
            gs = gs.set_index('rep')
            for i in gs.index.intersection(base.index):
                a, b = gs.loc[i], base.loc[i]
                if a.out == 'C' and b.out == 'C':
                    lw = a.lrwd
                    rows.append(dict(family=fam, exp=a.exp, p=a.p, op=a.op, w=a.w, wd=a.wd, lr=a.lr, s=s, rep=i,
                                     shift_steps=a.delay - b.delay, shift_clock=(a.delay - b.delay) * lw,
                                     pred_nfit=np.log(a.n_tot_fit / b.n_tot_fit), pred_nfit_E=np.log(a.n_E_fit / b.n_E_fit),
                                     pred_ratio=np.log(a.n_tot_fit / a.n_tot_gen) - np.log(b.n_tot_fit / b.n_tot_gen),
                                     pred_ln_s=np.log(s), dc_tot=a.c_tot - b.c_tot, dc_E=a.c_E - b.c_E,
                                     dtgen=a.tgen - b.tgen))
    return pd.DataFrame(rows)


def _ols(x, y):
    A = np.c_[np.ones(len(x)), x]
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    return b[0], b[1]


def s_shift_fit(d):
    pr = s_pairs(d)
    pr.to_csv(OUT + '/s_shift_pairs.csv', index=False)
    rng = np.random.default_rng(1)
    rows = []
    for (fam, w, wd), g in pr.groupby(['family', 'w', 'wd']):
        r = dict(family=fam, exp=g.exp.iloc[0], p=g.p.iloc[0], op=g.op.iloc[0], w=w, wd=wd, lr=g.lr.iloc[0], n_pairs=len(g), n_s=g.s.nunique(), s_min=g.s.min(), s_max=g.s.max())
        for pcol in ('pred_nfit', 'pred_ratio', 'pred_ln_s'):
            reps = g.rep.unique()
            icpt, sl = _ols(g[pcol].values, g.shift_clock.values) if g[pcol].std() > 0 else (np.nan, np.nan)
            bs = []
            for _ in range(NB):
                pick = rng.choice(reps, len(reps))
                gb = pd.concat([g[g.rep == k] for k in pick])
                bs.append(_ols(gb[pcol].values, gb.shift_clock.values) if gb[pcol].std() > 0 else (np.nan, np.nan))
            bs = np.array(bs)
            lo = np.nanpercentile(bs, [2.5, 97.5], axis=0)
            r.update({f'{pcol}_slope': sl, f'{pcol}_slope_lo': lo[0, 1], f'{pcol}_slope_hi': lo[1, 1],
                      f'{pcol}_icpt': icpt, f'{pcol}_icpt_lo': lo[0, 0], f'{pcol}_icpt_hi': lo[1, 0],
                      f'{pcol}_mean_resid_clock': float((g.shift_clock - g[pcol]).mean())})
        rows.append(r)
    fit = pd.DataFrame(rows)
    fit.to_csv(OUT + '/s_shift_fit.csv', index=False)
    # c-difference vs s=1, per (family, w, wd, s), paired
    rows = []
    for (fam, w, wd, s), g in pr.groupby(['family', 'w', 'wd', 's']):
        for nm in ('dc_tot', 'dc_E'):
            m, lo, hi, n = mean_ci(g[nm])
            rows.append(dict(family=fam, exp=g.exp.iloc[0], p=g.p.iloc[0], op=g.op.iloc[0], w=w, wd=wd, s=s, norm=nm[3:], n_pairs=n, dc_mean=m, dc_lo=lo, dc_hi=hi,
                             margin=DELTA_C, outside_margin=(lo > DELTA_C) or (hi < -DELTA_C), inside_margin=(lo > -DELTA_C) and (hi < DELTA_C),
                             mean_shift_steps=g.shift_steps.mean(), mean_pred_nfit_steps=(g.pred_nfit / (g.lr * g.wd)).mean()))
    dc = pd.DataFrame(rows)
    dc.to_csv(OUT + '/c_invariance_s.csv', index=False)
    return pr, fit, dc


# ---------------------------------------------------------------- Q1b/c: wd and lr scaling
def wd_scaling(d):
    out = []
    for w in sorted(d[d.exp == 'E2b'].w.unique()):
        g = d[(d.exp == 'E2b') & (d.w == w) & d.ln_delay.notna() & (d.lr == 1e-3)]   # the E2b grid contains its own wd=1 cell (same seeds)
        for lab, lo, hi in (('claim_domain_0.5-2', 0.5, 2.0), ('all_0.25-8', 0.25, 8.0), ('wd_le_2', 0.25, 2.0)):
            gg = g[(g.wd >= lo) & (g.wd <= hi)].copy()
            gg['ln_wd'] = np.log(gg.wd)
            t = trend(gg, 'ln_wd', 'ln_delay', 'cens')
            if t:
                z90 = stats.stats.norm.ppf(0.95)
                out.append(dict(w=w, domain=lab, wd_levels=int(gg.wd.nunique()), exponent=t['slope'], se=t['se'], lo=t['slope'] - 1.96 * t['se'], hi=t['slope'] + 1.96 * t['se'],
                                lo90=t['slope'] - z90 * t['se'], hi90=t['slope'] + z90 * t['se'],
                                n=t['n'], n_cens=t['n_cens'],
                                within_pm0p15_of_minus1=(t['slope'] - z90 * t['se'] > -1.15) and (t['slope'] + z90 * t['se'] < -0.85),   # 90% interval inside -1 +- 0.15
                                refuted_90=(t['slope'] - z90 * t['se'] > -0.85) or (t['slope'] + z90 * t['se'] < -1.15)))
    res = pd.DataFrame(out)
    res.to_csv(OUT + '/wd_scaling.csv', index=False)
    # lr x lr*wd factorial (E2c): c per cell is in c_by_cell.csv; here: delay*lr*wd by (lr, lr*wd)
    e2c = d[(d.exp == 'E2c') & (d.out == 'C')]
    rows = []
    for (lr, lw), g in e2c.groupby(['lr', 'lrwd']):
        rows.append(dict(lr=lr, lrwd=lw, n=len(g), clock_mean=g.clock.mean(), clock_sd=g.clock.std(ddof=1), c_tot_mean=g.c_tot.mean(), c_tot_sd=g.c_tot.std(ddof=1),
                         mean_delay=g.delay.mean(), mean_tfit=g.tfit.mean()))
    pd.DataFrame(rows).to_csv(OUT + '/lr_wd_factorial.csv', index=False)
    return res


# ---------------------------------------------------------------- P1: capacity
def capacity(d, frac=0.5):
    """w_mem: smallest width at which >= frac of random-label runs reach train acc>=.99 within budget and all larger widths do too."""
    r = d[(d.labels == 'random') & d.exp.isin(['E3', 'E6']) & (d.wd == 0)]       # the registered capacity grid (E3 p=59, E6 p=97; wd=0); N4/N5/A71 capacity cells have their own tables (analysis5, analysis9), Q17cap (wd=1) is in a9_q17_capacity.csv
    t = d[(d.labels == 'true') & d.cell.str.match(r'E[36]true')]
    rows = []
    for (p, a, w), g in r.groupby(['p', 'alpha', 'w']):
        gt = t[(t.p == p) & (t.alpha == a) & (t.w == w)]
        rows.append(dict(p=p, alpha=a, w=w, d=g.d.iloc[0], n_params=g.n_params.iloc[0], N_train=int(round(a * p * p)), n_rand=len(g), frac_fit_random=float((g.tfit >= 0).mean()),
                         med_tfit_random=g.tfit[g.tfit >= 0].median(), n_true=len(gt), frac_A_true=float((gt.out == 'A').mean()) if len(gt) else np.nan,
                         frac_B_true=float((gt.out == 'B').mean()) if len(gt) else np.nan, frac_C_true=float((gt.out == 'C').mean()) if len(gt) else np.nan,
                         frac_D_true=float((gt.out == 'D').mean()) if len(gt) else np.nan, med_delay_true=gt.delay.median() if len(gt) else np.nan))
    tab = pd.DataFrame(rows).sort_values(['p', 'alpha', 'w'])
    tab.to_csv(OUT + '/capacity_by_width.csv', index=False)
    return tab


def wmem_table(d, nboot=NB):
    r = d[(d.labels == 'random') & d.exp.isin(['E3', 'E6']) & (d.wd == 0)]        # see capacity()
    rng = np.random.default_rng(2)

    def wmem_of(df, frac=0.5, key='tfit'):
        ws = sorted(df.w.unique())
        okw = {w: ((df[df.w == w].tfit >= 0).mean() >= frac) for w in ws}
        for i, w in enumerate(ws):
            if all(okw[x] for x in ws[i:]):
                return w
        return np.nan

    def wtrue_of(df, frac=0.5):
        ws = sorted(df.w.unique())
        okw = {w: (df[df.w == w].out.isin(['B', 'C']).mean() >= frac) for w in ws}
        for i, w in enumerate(ws):
            if all(okw[x] for x in ws[i:]):
                return w
        return np.nan
    rows = []
    t = d[(d.labels == 'true') & d.cell.str.match(r'E[36]true')]      # capacity-grid true-label cells only (not the E6add97 shape cells)
    bsw = {}     # (p, alpha) -> bootstrap w_mem draws, for the params-vs-N slope
    for (p, a), g in r.groupby(['p', 'alpha']):
        gt = t[(t.p == p) & (t.alpha == a)]
        bs = []
        reps = g.rep.unique()
        for _ in range(nboot):
            pick = rng.choice(reps, len(reps))
            bs.append(wmem_of(pd.concat([g[g.rep == k] for k in pick])))
        bs = np.array(bs, float); bsw[(p, a)] = bs
        w1 = wmem_of(g)
        rows.append(dict(p=p, alpha=a, N_train=int(round(a * p * p)), widths_tested=','.join(str(int(x)) for x in sorted(g.w.unique())), seeds=len(reps),
                         w_mem_50=w1, w_mem_all_seeds=wmem_of(g, 1.0), w_mem_boot_lo=np.nanpercentile(bs, 2.5) if np.isfinite(bs).any() else np.nan,
                         w_mem_boot_hi=np.nanpercentile(bs, 97.5) if np.isfinite(bs).any() else np.nan, w_mem_resolved=bool(np.isfinite(w1) and w1 > g.w.min()),
                         w_alg_50=wtrue_of(gt) if len(gt) else np.nan,
                         params_at_wmem=float(g[g.w == w1].n_params.iloc[0]) if np.isfinite(w1) else np.nan))
    wm = pd.DataFrame(rows)
    wm.to_csv(OUT + '/capacity_wmem.csv', index=False)
    # P1 gate, second half: parameters at w_mem grow with N with slope in [0.7, 1.3].  ln(params at w_mem) on ln N, bootstrap over seeds (w_mem draws above);
    # the width grid is coarse (8,12,16,24,32,48,64,96), so w_mem is a grid point and the slope inherits that resolution.
    npar = {(int(p), int(w)): float(n) for p, w, n in r.groupby(['p', 'w']).n_params.first().reset_index().values}
    y0_of = lambda row: np.log(row.params_at_wmem)
    sl_rows = []
    for lab, keys in (('p=59', [k for k in bsw if k[0] == 59]), ('p=59 and 97 pooled', list(bsw))):
        def slope(draw):
            x, y = [], []
            for k in keys:
                w = bsw[k][draw]
                if np.isfinite(w):
                    x.append(np.log(round(k[1] * k[0] ** 2))); y.append(np.log(npar[(int(k[0]), int(w))]))
            return np.polyfit(x, y, 1)[0] if len(set(x)) >= 2 and len(x) >= 3 else np.nan
        pt = np.array([slope(i) for i in range(nboot)])
        x0 = [np.log(round(k[1] * k[0] ** 2)) for k in keys]
        y0 = [np.log(wm[(wm.p == k[0]) & (wm.alpha == k[1])].params_at_wmem.iloc[0]) for k in keys]
        # grid-bracket range: w_mem lies in (previous grid width, w_mem]; slope over every combination of the two ends (the seed bootstrap does not move w_mem)
        import itertools
        ends = []
        for k in keys:
            wm_k = wm[(wm.p == k[0]) & (wm.alpha == k[1])].iloc[0]
            grid = sorted(r[r.p == k[0]].w.unique()); i = grid.index(int(wm_k.w_mem_50))
            ends.append([np.log(npar[(int(k[0]), int(grid[max(i - 1, 0)]))]), y0_of(wm_k)])
        combos = [np.polyfit(x0, [e[c] for e, c in zip(ends, cs)], 1)[0] for cs in itertools.product([0, 1], repeat=len(keys))]
        sl_rows.append(dict(set=lab, n_points=len(keys), slope_point=float(np.polyfit(x0, y0, 1)[0]), slope_lo=np.nanpercentile(pt, 2.5), slope_hi=np.nanpercentile(pt, 97.5),
                            grid_bracket_min=min(combos), grid_bracket_max=max(combos),
                            gate_interval=[0.7, 1.3], inside_gate_point=bool(0.7 <= float(np.polyfit(x0, y0, 1)[0]) <= 1.3), inside_gate_grid_bracket=bool(min(combos) >= 0.7 and max(combos) <= 1.3)))
    pd.DataFrame(sl_rows).to_csv(OUT + '/capacity_slope.csv', index=False)
    return wm


# ---------------------------------------------------------------- Q2a: leave-one-width-out held-out t_gen
def q2a(d):
    rows, det = [], []
    for sc in SCHEMES:
        g = d[d.cell.str.match(r'E1_') & (d.param_scheme == sc) & (d.out == 'C')].copy()
        ws = sorted(g.w.unique())
        if len(ws) < 4:
            continue
        for wh in ws:
            tr, te = g[g.w != wh], g[g.w == wh]
            cbar = tr.c_tot.mean(); cbarE = tr.c_E.mean(); clk = tr.clock.mean()
            b1 = np.polyfit(np.log(tr.w), np.log(tr.tgen), 1)
            b2 = np.polyfit(np.log(tr.n_params), np.log(tr.tgen), 1)
            for _, r in te.iterrows():
                lw = r.lrwd
                pr = dict(thesis_total=r.tfit + (cbar + np.log(r.n_tot_fit / r.n_tot_gen)) / lw,
                          thesis_embedding=r.tfit + (cbarE + np.log(r.n_E_fit / r.n_E_gen)) / lw,
                          const_delay=r.tfit + clk / lw,
                          R1_width=np.exp(np.polyval(b1, np.log(r.w))), R2_params=np.exp(np.polyval(b2, np.log(r.n_params))))
                det.append(dict(scheme=sc, w_heldout=wh, rep=r.rep, run_id=r.run_id, tgen=r.tgen, **{f'pred_{k}': v for k, v in pr.items()},
                                **{f'abslnerr_{k}': abs(np.log(max(v, 1) / r.tgen)) for k, v in pr.items()}))
    dd = pd.DataFrame(det)
    if not len(dd):
        pd.DataFrame().to_csv(OUT + '/q2a_heldout.csv'); return dd
    dd.to_csv(OUT + '/q2a_heldout_per_run.csv', index=False)
    rng = np.random.default_rng(3)
    models = ['thesis_total', 'thesis_embedding', 'const_delay', 'R1_width', 'R2_params']
    rows = []
    for sc, g in dd.groupby('scheme'):
        reps = g.rep.unique()
        for wh in ['all'] + sorted(g.w_heldout.unique()):
            gg = g if wh == 'all' else g[g.w_heldout == wh]
            r = dict(scheme=sc, w_heldout=wh, n=len(gg))
            for m in models:
                r[f'mae_ln_{m}'] = gg[f'abslnerr_{m}'].mean()
                r[f'rmse_steps_{m}'] = float(np.sqrt(((gg[f'pred_{m}'] - gg.tgen) ** 2).mean()))
            for ref in ('R1_width', 'R2_params'):
                diffs = []
                for _ in range(NB):
                    pick = rng.choice(reps, len(reps))
                    gb = pd.concat([gg[gg.rep == k] for k in pick])
                    diffs.append((gb[f'abslnerr_{ref}'] - gb['abslnerr_thesis_total']).mean())
                r[f'diff_{ref}_minus_thesis_mae'] = gg[f'abslnerr_{ref}'].mean() - gg['abslnerr_thesis_total'].mean()
                r[f'diff_{ref}_lo'], r[f'diff_{ref}_hi'] = np.percentile(diffs, [2.5, 97.5])
            rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(OUT + '/q2a_heldout.csv', index=False)
    return res


# ---------------------------------------------------------------- original-form clock (P4a as pre-stated)
def clock_forms(d):
    g = d[(d.out == 'C') & (d.labels == 'true')]
    rows = []
    for lab, gg in [('all_C_runs', g), ('all_C_runs_excl_A71_Q17', g[~g.exp.astype(str).str.startswith(('A71', 'Q17'))])] + [(f'{e}', g[g.exp == e]) for e in sorted(g.exp.unique())]:
        for nm in ('tot', 'E'):
            x = np.log(gg[f'n_{nm}_fit'] / gg[f'n_{nm}_gen']); y = gg.clock
            m = x.notna() & y.notna()
            if m.sum() < 5:
                continue
            ic, sl = _ols(x[m].values, y[m].values)
            res = y[m] - ic - sl * x[m]
            rows.append(dict(subset=lab, norm=nm, n=int(m.sum()), slope=sl, intercept=ic, resid_sd=res.std(ddof=2),
                             mean_clock=float(y[m].mean()), mean_ln_ratio=float(x[m].mean()),
                             frac_of_clock_explained_by_ratio=float(x[m].mean() / y[m].mean()),
                             stated_form_slope1_icpt0_mean_abs_resid=float((y[m] - x[m]).abs().mean())))
    cf = pd.DataFrame(rows); cf.to_csv(OUT + '/clock_original_form.csv', index=False)
    return cf


# ---------------------------------------------------------------- P5: held-out comparison of accounts
def _feat(df, cols):
    return np.c_[np.ones(len(df)), *[df[c].values for c in cols]] if cols else np.ones((len(df), 1))


def heldout_ll(d, splitter, name):
    """Censored log-normal models of ln delay.  Every account gets the same controls (ln lr*wd, logit alpha, logit alpha^2) and adds its own
    size terms; held-out units are whole cells (leave-one-cell-out) or whole shapes (all cells with the same (d, w): leave-one-shape-out).
    Score: censored log-likelihood of the held-out runs under the fitted mean and scale; compare to the controls-only model."""
    g = d[d.ln_delay.notna() & d.has_delay & (d.p == 59) & (d.op == 'add') & (d.labels == 'true') & ~d.exp.isin(['E1b']) & (d.wd > 0)].copy()  # wd=0 cells (E0): lr*wd = 0, no clock
    g['ln_nparams'] = np.log(g.n_params); g['ln_n0'] = np.log(g.n_tot_0)
    g['ln_params_over_N'] = np.log(g.n_params / (g.alpha * g.p ** 2))
    g['ln_lrwd'] = np.log(g.lrwd); g['lg_a'] = np.log(g.alpha / (1 - g.alpha)); g['lg_a2'] = g.lg_a ** 2
    ctrl = ['ln_lrwd', 'lg_a', 'lg_a2']
    accounts = {'controls_only (R3: alpha, wd)': ctrl, 'R1 width': ctrl + ['ln_w'], 'R2 #params': ctrl + ['ln_nparams'],
                'thesis: ||theta0|| + params/N': ctrl + ['ln_n0', 'ln_params_over_N'], 'R1+R2+thesis': ctrl + ['ln_w', 'ln_nparams', 'ln_n0', 'ln_params_over_N']}
    g['unit'] = splitter(g)
    units = sorted(g.unit.unique())
    rows = []
    for u in units:
        tr, te = g[g.unit != u], g[g.unit == u]
        for nm, cols in accounts.items():
            t = stats.tobit_fit(_feat(tr, cols), tr.ln_delay.values, tr.cens.values, cov=False)
            mu = _feat(te, cols) @ t['b']; sg = np.exp(t['g'][0])
            z = (te.ln_delay.values - mu) / sg
            ll = np.where(te.cens.values, stats.stats.norm.logsf(z), stats.stats.norm.logpdf(z) - np.log(sg))
            rows.append(dict(unit=u, account=nm, n=len(te), ll=ll.sum(), exp=te.exp.iloc[0]))
    res = pd.DataFrame(rows)
    res.to_csv(OUT + f'/p5_{name}_per_unit.csv', index=False)
    piv = res.pivot(index='unit', columns='account', values='ll')
    nn = res.groupby('unit').n.first()
    base = piv['controls_only (R3: alpha, wd)']
    rng = np.random.default_rng(4)
    out = []
    for nm in piv.columns:
        diff = (piv[nm] - base)
        bs = [diff.values[rng.integers(0, len(diff), len(diff))].sum() for _ in range(NB)]
        out.append(dict(split=name, account=nm, n_units=len(piv), n_runs=int(nn.sum()), heldout_ll_total=piv[nm].sum(), heldout_ll_per_run=piv[nm].sum() / nn.sum(),
                        gain_vs_controls_total=diff.sum(), gain_lo=np.percentile(bs, 2.5), gain_hi=np.percentile(bs, 97.5),
                        frac_units_better=float((diff > 0).mean())))
    return pd.DataFrame(out)


def p5(d):
    loco = heldout_ll(d, lambda g: g.cell, 'leave_one_cell_out')
    loso = heldout_ll(d, lambda g: g.d.astype(str) + 'x' + g.w.astype(str), 'leave_one_shape_out')
    res = pd.concat([loco, loso]); res.to_csv(OUT + '/p5_heldout.csv', index=False)
    return res


if __name__ == '__main__':
    OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    d = prep(sys.argv[1])
    tf = TF
    tf.to_csv(OUT + '/transformer_runs.csv', index=False)
    print('transformer runs:', len(tf))
    ct, tr = tfit_tgen_tables(d)
    print(tr.round(3).to_string())
    g, cb = c_tables(d)
    print(cb[['cell', 'n_C', 'c_tot_mean', 'c_tot_sd', 'c_E_mean', 'clock_mean']].round(2).to_string())
    pr, fit, dc = s_shift_fit(d)
    print(fit.round(2).T.to_string()); print(dc.round(2).to_string())
    print(wd_scaling(d).round(3).to_string())
    print(capacity(d).round(2).to_string()); print(wmem_table(d).round(2).to_string())
    print(q2a(d).round(3).T.to_string())
    print(clock_forms(d).round(3).to_string())
    print(p5(d).round(2).to_string())
