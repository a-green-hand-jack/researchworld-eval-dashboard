"""Third-stage analyses: the tests of Brief rev 8 ("Margins and tests: one set") that analyze.py / analysis2.py did not yet carry, the
no-grokking (wd=0) survival table, the scope slices, and the exports for the figures.  usage:
    python3 src/analysis3.py results/main_runs.csv results/analysis        (GROK_TAU=90|95 for the robustness thresholds)
Interval rule everywhere a margin is tested: 90% interval of the difference inside (-margin, margin) = equivalent; entirely outside = refuted;
else undecided (analyze.py TOST convention).  Estimators: Tobit means (stats.tobit_fit) for unpaired contrasts of ln delay, paired t / cluster
bootstrap over the replicate index `rep` for paired ones.  Departures from the Brief are listed in design.md ("Departures").
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stats, analyze
import analysis2 as A

Z90 = stats.stats.norm.ppf(0.95)
DELTA_ADJ = 0.15        # adjacent-width contrast margin on ln delay (Brief rev 8)
DELTA_C = A.DELTA_C     # 0.3 on c
SCHEME_PREFIX = {'standard': 'std', 'norm-matched': 'norm', 'mup': 'mup'}


def verdict(lo, hi, margin):
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return 'not computable'
    if lo > -margin and hi < margin:
        return 'equivalent'
    if lo > margin or hi < -margin:
        return 'refuted'
    return 'undecided'


def e1_cells(d):
    return d[d.cell.str.match(r'E1_(std|norm|mup)_w\d+$')]


# ------------------------------------------------------------------ P2: adjacent contrasts, delay peak, c(w)
def adjacent_contrasts(d):
    rows = []
    for sc in A.SCHEMES:
        g = e1_cells(d)
        g = g[g.param_scheme == sc]
        ws = sorted(g.w.unique())
        for w0, w1 in zip(ws[:-1], ws[1:]):
            a, b = g[g.w == w0], g[g.w == w1]
            r0 = dict(scheme=sc, w_lo=w0, w_hi=w1, claim_set=bool(w0 >= 128))
            # ln delay: unpaired Tobit cell means (D runs right-censored), seeds shared across widths -> paired bootstrap as a check
            ga, gb = [x[x.has_delay & x.ln_delay.notna()] for x in (a, b)]
            ma, sa, _ = A.cell_mean(ga.ln_delay, ga.cens); mb, sb, _ = A.cell_mean(gb.ln_delay, gb.cens)
            diff, se = mb - ma, np.hypot(sa, sb)
            lo, hi = diff - Z90 * se, diff + Z90 * se
            both = sorted(set(ga[~ga.cens].rep) & set(gb[~gb.cens].rep))
            pd_ = (gb.set_index('rep').ln_delay.loc[both] - ga.set_index('rep').ln_delay.loc[both]).values if both else np.array([])
            m, plo, phi, n = A.mean_ci(pd_, 0.90)
            rows.append(dict(r0, quantity='ln_delay', diff_hi_minus_lo=diff, ci90_lo=lo, ci90_hi=hi, margin=DELTA_ADJ, verdict=verdict(lo, hi, DELTA_ADJ),
                             method='unpaired Tobit cell means', n_lo=len(ga), n_hi=len(gb), n_cens=int(ga.cens.sum() + gb.cens.sum()),
                             paired_diff=m, paired_ci90_lo=plo, paired_ci90_hi=phi, paired_n=n, paired_verdict=verdict(plo, phi, DELTA_ADJ)))
            # c (total / embedding norm): paired by replicate, margin delta_c
            ca, cb = a[a.out == 'C'].set_index('rep'), b[b.out == 'C'].set_index('rep')
            both = sorted(set(ca.index) & set(cb.index))
            for nm in ('c_tot', 'c_E'):
                x = (cb[nm].loc[both] - ca[nm].loc[both]).values if both else np.array([])
                m, plo, phi, n = A.mean_ci(x, 0.90)
                rows.append(dict(r0, quantity=nm, diff_hi_minus_lo=m, ci90_lo=plo, ci90_hi=phi, margin=DELTA_C, verdict=verdict(plo, phi, DELTA_C),
                                 method='paired by replicate (t interval)', n_lo=len(ca), n_hi=len(cb), n_cens=0, paired_n=n))
    ac = pd.DataFrame(rows)
    ac.to_csv(A.OUT + '/adjacent_contrasts.csv', index=False)
    return ac


def delay_peak(d):
    """Location of the maximum of the cell-mean ln delay over width (E1, per scheme) next to the measured w_mem(p=59, alpha=.6)."""
    try:
        wm = pd.read_csv(A.OUT + '/capacity_wmem.csv')
        wm = wm[(wm.p == 59) & (np.isclose(wm.alpha, 0.6))]
        wmem = float(wm.w_mem_50.iloc[0]) if len(wm) else np.nan
        wmem_lo, wmem_hi = (float(wm.w_mem_boot_lo.iloc[0]), float(wm.w_mem_boot_hi.iloc[0])) if len(wm) else (np.nan, np.nan)
        resolved = bool(wm.w_mem_resolved.iloc[0]) if len(wm) else False
    except Exception:
        wmem, wmem_lo, wmem_hi, resolved = np.nan, np.nan, np.nan, False
    rows = []
    for sc in A.SCHEMES:
        g = e1_cells(d)
        g = g[(g.param_scheme == sc) & g.has_delay & g.ln_delay.notna()]
        if g.w.nunique() < 3:
            continue
        cm = pd.DataFrame([dict(w=w, **dict(zip(('m', 'se', 'sd'), A.cell_mean(x.ln_delay, x.cens)))) for w, x in g.groupby('w')]).sort_values('w')
        ip = int(cm.m.values.argmax()); wp = cm.w.iloc[ip]
        # is the peak cell above both neighbours? (90% interval of the unpaired contrast)
        nb = []
        for j in (ip - 1, ip + 1):
            if 0 <= j < len(cm):
                diff = cm.m.iloc[ip] - cm.m.iloc[j]; se = np.hypot(cm.se.iloc[ip], cm.se.iloc[j])
                nb.append((diff - Z90 * se))
        rows.append(dict(scheme=sc, w_peak=wp, peak_at_edge=bool(ip in (0, len(cm) - 1)), peak_mean_ln_delay=cm.m.iloc[ip],
                         peak_above_all_neighbours_90=bool(len(nb) > 0 and min(nb) > 0), widths=','.join(str(int(x)) for x in cm.w),
                         **{'w_mem_p59_a0.6': wmem}, w_mem_boot_lo=wmem_lo, w_mem_boot_hi=wmem_hi, w_mem_resolved=resolved,
                         ratio_peak_over_wmem=wp / wmem if np.isfinite(wmem) else np.nan,
                         within_0p5_2=bool(0.5 <= wp / wmem <= 2) if np.isfinite(wmem) else np.nan))
    dp = pd.DataFrame(rows)
    dp.to_csv(A.OUT + '/delay_peak.csv', index=False)
    return dp


def c_vs_width_alpha(d, cb):
    cw = cb[cb.cell.str.match(r'E1_(std|norm|mup)_w\d+$')].sort_values(['scheme', 'w'])
    cw.to_csv(A.OUT + '/c_vs_width.csv', index=False)
    ca = cb[(cb.cell.str.startswith('E5_') | cb.cell.str.match(r'E1_std_w\d+$')) & (cb.wd == 1.0) & (cb.s == 1.0)].sort_values(['w', 'alpha'])
    ca.to_csv(A.OUT + '/c_vs_alpha.csv', index=False)
    return cw, ca


# ------------------------------------------------------------------ Q1b/c: c across wd and across lr at fixed lr*wd (paired by replicate)
def c_contrasts_wd_lr(d):
    rows = []
    g = d[(d.exp == 'E2b') & (d.out == 'C')]
    for w, gw in g.groupby('w'):
        ref = gw[np.isclose(gw.wd, 1.0)].set_index('rep')
        for wd, gg in gw.groupby('wd'):
            if np.isclose(wd, 1.0) or not len(ref):
                continue
            gg = gg.set_index('rep'); both = sorted(set(gg.index) & set(ref.index))
            for nm in ('c_tot', 'c_E'):
                x = (gg[nm].loc[both] - ref[nm].loc[both]).values
                m, lo, hi, n = A.mean_ci(x, 0.90)
                inside = wd * gg.lr.iloc[0] <= 2e-3 + 1e-12
                rows.append(dict(exp='E2b', w=w, ref='wd=1', wd=wd, lr=gg.lr.iloc[0], lrwd=wd * gg.lr.iloc[0], lr_ref=np.nan, norm=nm[2:], n_pairs=n,
                                 n_C_cell=len(gg), n_C_ref=len(ref), dc_mean=m, ci90_lo=lo, ci90_hi=hi, margin=DELTA_C, in_claim_domain=bool(inside),
                                 verdict=verdict(lo, hi, DELTA_C) if inside else 'boundary: reported, not tested'))
    e = d[(d.exp == 'E2c') & (d.out == 'C')]
    ref_lr = 1e-3
    for lw, gl in e.groupby('lrwd'):
        ref = gl[np.isclose(gl.lr, ref_lr)].set_index('rep')
        for lr, gg in gl.groupby('lr'):
            if np.isclose(lr, ref_lr) or not len(ref):
                continue
            gg = gg.set_index('rep'); both = sorted(set(gg.index) & set(ref.index))
            for nm in ('c_tot', 'c_E'):
                x = (gg[nm].loc[both] - ref[nm].loc[both]).values
                m, lo, hi, n = A.mean_ci(x, 0.90)
                rows.append(dict(exp='E2c', w=gg.w.iloc[0], ref='lr=1e-3 at the same lr*wd', wd=gg.wd.iloc[0], lr=lr, lrwd=lw, lr_ref=ref_lr, norm=nm[2:], n_pairs=n,
                                 n_C_cell=len(gg), n_C_ref=len(ref), dc_mean=m, ci90_lo=lo, ci90_hi=hi, margin=DELTA_C, in_claim_domain=bool(lw <= 2e-3 + 1e-12),
                                 verdict=verdict(lo, hi, DELTA_C) if lw <= 2e-3 + 1e-12 else 'boundary: reported, not tested'))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/c_contrasts_wd_lr.csv', index=False)
    return out


# ------------------------------------------------------------------ Q2a with the same-input control R0
def _q2a_preds(tr, te, xcol, full):
    """predictions (steps) of t_gen for held-out runs `te` from constants fitted on `tr` (all outcome C).  Every predictor except R1/R2-without-t_fit sees
    the run's own t_fit.  xcol = log of the held-out variable (ln w, or ln s), used by the second R0 version d(x)."""
    lw = te.lrwd.values
    cbar, cbarE = tr.c_tot.mean(), tr.c_E.mean()
    P = dict(thesis_total=te.tfit.values + (cbar + np.log(te.n_tot_fit / te.n_tot_gen).values) / lw,
             thesis_embedding=te.tfit.values + (cbarE + np.log(te.n_E_fit / te.n_E_gen).values) / lw,
             R0_const_delay=te.tfit.values + tr.delay.mean())
    if tr[xcol].nunique() >= 2:
        b = np.polyfit(tr[xcol], np.log(tr.delay), 1)
        P['R0_delay_of_x'] = te.tfit.values + np.exp(np.polyval(b, te[xcol].values))
    if full:   # width / #params accounts (only meaningful when widths vary)
        b1 = np.polyfit(np.log(tr.w), np.log(tr.tgen), 1)
        b2 = np.polyfit(np.log(tr.n_params), np.log(tr.tgen), 1)
        P['R1_width'] = np.exp(np.polyval(b1, np.log(te.w.values)))
        P['R2_params'] = np.exp(np.polyval(b2, np.log(te.n_params.values)))
        for nm, col in (('R1_width_tfit', 'w'), ('R2_params_tfit', 'n_params')):
            X = np.c_[np.ones(len(tr)), np.log(tr[col]), np.log(tr.tfit)]
            beta = np.linalg.lstsq(X, np.log(tr.tgen), rcond=None)[0]
            P[nm] = np.exp(np.c_[np.ones(len(te)), np.log(te[col]), np.log(te.tfit)] @ beta)
    return P


def q2a_with_r0(d):
    """Leave-one-unit-out held-out prediction of t_gen: E1 (unit = width, per parametrization) and E2 (unit = init scale s, per width and family).
    Error = |ln(pred/t_gen)| (primary) and squared error in steps; paired difference (model - thesis_total) per run, cluster bootstrap over reps."""
    rng = np.random.default_rng(5)
    det = []
    sets = []
    for sc in A.SCHEMES:
        g = e1_cells(d)
        g = g[(g.param_scheme == sc) & (g.out == 'C')].copy()
        if g.w.nunique() >= 4:
            g['ln_x'] = np.log(g.w); sets.append((f'E1/{sc}', g, 'w', True))
    g2 = d[(d.exp == 'E2') & (d.out == 'C') & (d.labels == 'true') & ~d.cell.str.contains('std')].copy()
    for w, gw in g2.groupby('w'):
        gw = gw.copy(); gw['ln_x'] = np.log(gw.init_scale_s)
        if gw.init_scale_s.nunique() >= 4:
            sets.append((f'E2/w{w}', gw, 'init_scale_s', False))
    for name, g, ucol, full in sets:
        units = sorted(g[ucol].unique())
        for u in units:
            tr, te = g[g[ucol] != u], g[g[ucol] == u]
            if len(tr) < 6 or not len(te):
                continue
            P = _q2a_preds(tr, te, 'ln_x', full)
            ext = bool(u < min(g[ucol][g[ucol] != u]) or u > max(g[ucol][g[ucol] != u]))
            for m, v in P.items():
                for i, (_, r) in enumerate(te.iterrows()):
                    det.append(dict(set=name, unit=u, extrapolation=ext, rep=r.rep, run_id=r.run_id, model=m, tgen=r.tgen, pred=v[i],
                                    abs_ln_err=abs(np.log(max(v[i], 1.0) / r.tgen)), sq_err_steps=(v[i] - r.tgen) ** 2))
    dd = pd.DataFrame(det)
    dd.to_csv(A.OUT + '/q2a_r0_per_run.csv', index=False)
    if not len(dd):
        return dd
    rows = []
    for name, g in dd.groupby('set'):
        reps = np.array(sorted(g.rep.unique()))
        for scope in ['all'] + sorted(g.unit.unique()):
            gs = g if scope == 'all' else g[g.unit == scope]
            if scope != 'all' and (gs.model == 'thesis_total').sum() < 3:
                continue
            th = gs[gs.model == 'thesis_total'].set_index('run_id')
            for m in sorted(gs.model.unique()):
                x = gs[gs.model == m].set_index('run_id')
                r = dict(set=name, heldout_unit=scope, model=m, n=len(x), extrapolation=bool(x.extrapolation.all()) if scope != 'all' else False,
                         mae_ln=x.abs_ln_err.mean(), rmse_steps=float(np.sqrt(x.sq_err_steps.mean())))
                if m != 'thesis_total':
                    for key in ('abs_ln_err', 'sq_err_steps'):
                        dif = (x[key] - th[key].loc[x.index])      # > 0: model worse than thesis
                        r[f'diff_{key}_mean'] = dif.mean()
                        bs = []
                        byrep = pd.DataFrame(dict(d=dif.values, rep=x.rep.values)).groupby('rep').d.agg(['sum', 'count'])
                        for _ in range(A.NB):
                            pick = rng.choice(byrep.index.values, len(byrep))
                            bs.append(byrep.loc[pick, 'sum'].sum() / byrep.loc[pick, 'count'].sum())
                        r[f'diff_{key}_lo90'], r[f'diff_{key}_hi90'] = np.percentile(bs, [5, 95])
                    lo, hi = r['diff_abs_ln_err_lo90'], r['diff_abs_ln_err_hi90']
                    if m.startswith('R0'):   # Brief: refuted if the CI of (thesis minus R0) contains 0 or favours R0
                        r['thesis_vs_this'] = ('thesis better (CI of model-minus-thesis > 0)' if lo > 0 else
                                               'R0 better' if hi < 0 else 'not distinguished -> thesis refuted against R0')
                rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(A.OUT + '/q2a_r0.csv', index=False)
    return res


# ------------------------------------------------------------------ Q2b: slope of ln t_fit on ln w, resolution-limited widths excluded
def q2b(d):
    try:
        wm = pd.read_csv(A.OUT + '/capacity_wmem.csv')
        wm = wm[(wm.p == 59) & np.isclose(wm.alpha, 0.6)]
        wmem = float(wm.w_mem_50.iloc[0]) if len(wm) else 0.0
    except Exception:
        wmem = 0.0
    rows = []
    for src, pref in (('E1fit (eval every 5 steps)', 'E1fit_'), ('E1 (eval every 20 steps)', 'E1_')):
        for sc, ab in SCHEME_PREFIX.items():
            g = d[d.cell.str.match(rf'{pref}{ab}_w\d+$') & (d.labels == 'true')].copy()
            if g.w.nunique() < 3:
                continue
            ev = g.eval_every.iloc[0]
            med = g.groupby('w').tfit.apply(lambda x: x[x >= 0].median())
            for rule in ('all widths', '>=5 evaluation intervals', '>=5 intervals and w>=w_mem'):
                ok = med.index[(med >= 5 * ev)] if rule != 'all widths' else med.index
                if rule.endswith('w_mem'):
                    ok = [w for w in ok if w >= wmem]
                gg = g[g.w.isin(ok)]
                for lab, col in (('observed grid point', 'ln_tfit'), ('midpoint of interval', 'ln_tfit_mid')):
                    gg = gg.assign(ln_tfit_mid=np.log(np.where(gg.tfit > 0, gg.tfit - ev / 2, gg.budget)))
                    t = A.trend(gg, 'ln_w', col, 'cens_tfit')
                    if not t:
                        continue
                    lo, hi = t['slope'] - Z90 * t['se'], t['slope'] + Z90 * t['se']
                    cls = ('confirmed (90% CI upper <= -1)' if hi <= -1 else 'refuted (90% CI lower > -0.5)' if lo > -0.5 else
                           'not confirmed' if t['slope'] > -1 or hi > -1 else 'undecided')
                    rows.append(dict(source=src, scheme=sc, width_rule=rule, tfit_value=lab, widths=','.join(str(int(x)) for x in sorted(gg.w.unique())),
                                     eval_every=ev, min_median_tfit=float(med.loc[sorted(gg.w.unique())].min()), slope=t['slope'], se=t['se'],
                                     ci90_lo=lo, ci90_hi=hi, ci95_lo=t['slope'] - 1.96 * t['se'], ci95_hi=t['slope'] + 1.96 * t['se'], intercept=t['icpt'],
                                     n=t['n'], n_cens=t['n_cens'], w_mem_used=wmem, verdict_Q2b=cls))
    q = pd.DataFrame(rows)
    q.to_csv(A.OUT + '/q2b_tfit_slope.csv', index=False)
    return q


# ------------------------------------------------------------------ C0: wd=0 survival (no-grokking is not a short budget)
def wd0_survival(d):
    g = d[d.cell.str.startswith('E0_wd0') & (d.labels == 'true')]
    if not len(g):
        return pd.DataFrame()
    rows = []
    ref = d[d.cell.str.match(r'E1_std_w\d+$')]
    for w, x in g.groupby('w'):
        r = dict(w=w, wd=0.0, n=len(x), budget=int(x.budget.iloc[0]), n_fit=int((x.tfit >= 0).sum()), med_tfit=x.tfit[x.tfit >= 0].median(),
                 n_gen99=int((x.tgen >= 0).sum()), n_C=int((x.out == 'C').sum()), n_B=int((x.out == 'B').sum()), n_D=int((x.out == 'D').sum()), n_A=int((x.out == 'A').sum()),
                 median_max_test_acc=x.max_test_acc.median(), min_max_test_acc=x.max_test_acc.min(), max_max_test_acc=x.max_test_acc.max())
        for T in (5000, 10000, 20000, 40000, 60000):
            if T <= x.budget.iloc[0]:
                r[f'frac_gen99_by_{T}'] = float(((x.tgen >= 0) & (x.tgen <= T)).mean())
        rr = ref[ref.w == w]
        if len(rr):
            r['same_alpha_wd1_median_tgen'] = rr.tgen[rr.tgen >= 0].median(); r['same_alpha_wd1_n'] = len(rr)
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/wd0_survival.csv', index=False)
    return out


# ------------------------------------------------------------------ scope slices: p=97 and other operations, same estimators
def scope_slices(d):
    # windows (wmin, wmax): all widths, w >= 128, and (p=59 add only) the matched window w = 64-256 shared with the p=97, sub and x^2+y^2 slices (idea-repo#7, experiment-repo#6)
    fams = [('p59 add (E1 std)', r'E1_std_w\d+$', True), ('p59 add (E1 norm-matched)', r'E1_norm_w\d+$', True), ('p59 add (E1 mup)', r'E1_mup_w\d+$', True),
            ('p97 add (E6)', r'E6add97_std_w\d+$', False), ('p59 sub (E7)', r'E7sub_std_w\d+$', False), ('p59 x^2+y^2 (E7)', r'E7sq_std_w\d+$', False)]
    rows = []
    for lab, pat, matched in fams:
        g0 = d[d.cell.str.match(pat) & (d.labels == 'true')]
        if not len(g0):
            continue
        for wmin, wmax in ((0, 10**6), (128, 10**6)) + (((64, 256),) if matched else ()):
            gg = g0[(g0.w >= wmin) & (g0.w <= wmax)]
            if gg.w.nunique() < 2:
                continue
            for resp, cc in (('ln_delay', 'cens'), ('ln_tfit', 'cens_tfit'), ('ln_tgen', 'cens_tgen')):
                t = A.trend(gg, 'ln_w', resp, cc)
                if not t:
                    continue
                rng_ = np.log(gg.w.max() / gg.w.min())
                est, se = t['slope'] * rng_, t['se'] * rng_
                rows.append(dict(slice=lab, response=resp, wmin=wmin, wmax=int(gg.w.max()), widths=','.join(str(int(x)) for x in sorted(gg.w.unique())), n=t['n'], n_cens=t['n_cens'],
                                 slope=t['slope'], se=t['se'], change_over_range=est, ci90_lo=est - Z90 * se, ci90_hi=est + Z90 * se, delta=analyze.DELTA,
                                 verdict_delta=verdict(est - Z90 * se, est + Z90 * se, analyze.DELTA) if resp == 'ln_delay' else ''))
    out = pd.DataFrame(rows)
    out.to_csv(A.OUT + '/scope_width_trends.csv', index=False)
    return out


# ------------------------------------------------------------------ exports for the figures (layout agreed with presentation, experiment-repo#3)
def exports(d, ct, tr, fit, dcell=None):
    # Fig. 1c: slope of ln(step) on ln w; intercept = ln(step) at w=1
    rows = []
    q = pd.read_csv(A.OUT + '/q2b_tfit_slope.csv') if os.path.exists(A.OUT + '/q2b_tfit_slope.csv') else pd.DataFrame()
    for _, r in q[(q.source.str.startswith('E1fit')) & (q.tfit_value == 'observed grid point')].iterrows() if len(q) else []:
        rows.append(dict(quantity='t_fit', slope=r.slope, lo=r.ci95_lo, hi=r.ci95_hi, intercept=r.intercept, scheme=r.scheme, w_min=min(map(int, r.widths.split(','))),
                         w_max=max(map(int, r.widths.split(','))), n=r.n, width_rule=r.width_rule, source=r.source, ci='95% (Tobit, observed information)'))
    for _, r in tr[tr.response.isin(['ln_tgen', 'ln_delay'])].iterrows():
        rows.append(dict(quantity={'ln_tgen': 't_gen', 'ln_delay': 'delay'}[r.response], slope=r.slope, lo=r.slope_lo, hi=r.slope_hi, intercept=r.icpt, scheme=r.scheme,
                         w_min=r.wmin if r.wmin else 32, w_max=r.wmax, n=r.n, width_rule=f'w>={int(r.wmin)}' if r.wmin else 'all widths', source='E1 (eval every 20 steps)',
                         ci='95% (Tobit, observed information)'))
    pd.DataFrame(rows).to_csv(A.OUT + '/fig1c_slopes.csv', index=False)
    # Fig. 3a: measured shift (units of delay*lr*wd) on predicted shift, per panel (family, w, wd)
    rows = []
    for _, r in fit.iterrows():
        for pcol, nm in (('pred_nfit', 'measured ln||theta_fit|| ratio (primary)'), ('pred_ratio', 'ln(fit/gen) ratio difference'), ('pred_ln_s', 'ln s (limiting case)')):
            rows.append(dict(panel=f"{r.family}|w={int(r.w)}|wd={r.wd:g}|p={int(r.p)}|{r.op}", predictor=nm, slope=r[f'{pcol}_slope'], lo=r[f'{pcol}_slope_lo'], hi=r[f'{pcol}_slope_hi'],
                             intercept=r[f'{pcol}_icpt'], intercept_lo=r[f'{pcol}_icpt_lo'], intercept_hi=r[f'{pcol}_icpt_hi'], n_pairs=r.n_pairs, n_s=r.n_s,
                             units='delay*lr*wd', ci='95% cluster bootstrap over replicates'))
    pd.DataFrame(rows).to_csv(A.OUT + '/fig3a_shift_fit.csv', index=False)
    # per-cell ln delay with CIs for the map
    rng = np.random.default_rng(6)
    rows = []
    for c, g in d[d.labels == 'true'].groupby('cell'):
        h = g[g.has_delay & g.ln_delay.notna()]
        r = dict(cell=c, exp=g.exp.iloc[0], p=g.p.iloc[0], op=g.op.iloc[0], w=g.w.iloc[0], alpha=g.alpha.iloc[0], wd=g.wd.iloc[0], lr=g.lr.iloc[0], param=g.param_scheme.iloc[0],
                 s=g.init_scale_s.iloc[0], gamma=g.out_mult.iloc[0], n=len(g), n_C=int((g.out == 'C').sum()), n_D=int((g.out == 'D').sum()), n_B=int((g.out == 'B').sum()), n_A=int((g.out == 'A').sum()))
        if len(h) >= 3:
            r['med_ln_delay'] = float(h.ln_delay.median())
            bs = [np.median(h.ln_delay.values[rng.integers(0, len(h), len(h))]) for _ in range(A.NB)]
            r['lo'], r['hi'] = np.percentile(bs, [2.5, 97.5])
            r['median_is_lower_bound'] = bool(h.cens.mean() >= 0.5)     # half or more of the runs censored: the median is only a lower bound
            m, se, sd = A.cell_mean(h.ln_delay, h.cens)
            r.update(mean_ln_delay=m, mean_lo=m - 1.96 * se, mean_hi=m + 1.96 * se, sd_ln_delay=sd, estimator='bootstrap CI of the median (lo, hi); Tobit mean +-1.96 se (mean_lo, mean_hi)')
        rows.append(r)
    pd.DataFrame(rows).to_csv(A.OUT + '/cell_ln_delay_ci.csv', index=False)


if __name__ == '__main__':
    A.OUT = sys.argv[2]; os.makedirs(A.OUT, exist_ok=True)
    d = A.prep(sys.argv[1])
    ct, tr = A.tfit_tgen_tables(d)
    g, cb = A.c_tables(d)
    pr, fit, dc = A.s_shift_fit(d)
    A.wd_scaling(d); A.capacity(d); A.wmem_table(d)
    for f in (adjacent_contrasts, delay_peak, c_contrasts_wd_lr, q2a_with_r0, q2b, wd0_survival, scope_slices):
        r = f(d)
        print(f'== {f.__name__}'); print(r.round(3).to_string() if len(r) else '(no rows)')
    c_vs_width_alpha(d, cb)
    exports(d, ct, tr, fit)
