"""N5 (idea-repo#8, Brief rev 17/18): is the delay hump at alpha=.6 proportional to p?  Replicate at p=43 above capacity (fresh seeds) and a new p=71.
usage: python3 src/analysis7.py results/main_runs.csv results/analysis <mode>
   restate  -> n5_restated_slices.csv, n5_restated_variants.csv          existing slices p=43, 59, 97, 113, 127 under the slice rule (no N5 cell is read)
   predict  -> n5_law_predictions.csv, n5_law_gaps.csv, n5_wmem_slopes.csv   laws fitted on the restated p=97/113/127 slices; predictions at p=43, 71
   power    -> n5_power_simulation.csv (+ _runs.csv)                      simulated N5 power incl. P(slice start above the peak)
   hm71     -> n5_hm71.csv                                                H_M prediction at p=71 from the measured w_mem(71) (second commit, before any p=71 delay cell is launched)
   final    -> n5_*  (slices, verdicts, s(43,127), all-slice slope, leave-one-p-out, H_P-H_M gap)   after the N5 cells are merged
Everything here is fixed before any N5 cell is launched (design.md "N5"); the rules are those of the Brief rev 17/18 and of analysis5.py (guard, bound, +-0.4 per-p, +-0.5 on s).

Slice rule (rev 17/18 iii): start = the smallest tested width >= max(upper end of the w_mem bracket, the smallest width from which every run at that width and at every wider width is
outcome C); the slice is the tested widths >= start.  'Not scored' if it has < 4 widths or < 2 widths below the H_P prediction (kappa_P = 2.642 p, the rev 13 value).
Second interval (rev 18 i): min-max of the vertex over drop-lowest, drop-highest and the grids without fill-in cells (existing slices), next to the seed interval.  A law is
*consistent* only if the seed interval AND every variant vertex lie inside +-0.4 (a variant without a vertex blocks 'consistent'); *excluded* only if the seed interval AND every
variant that has a vertex lie wholly beyond the margin on the same side (stricter than the registered per-p rule; the registered form is kept in the column verdict_seed_only).
"""
import sys, os, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A
import analysis5 as B5
from analysis5 import classify, stats_of_means, draws_ln, per_p_rule, MARGIN, S_MARGIN, NB, ALPHA, fit_laws, law_pred, w_mem_of

KAPPA_P = 2.642                    # H_P as registered at rev 13 (ln kappa 0.9715)
P_FIT = (97, 113, 127)             # slices the laws are fitted on
P_NEW = (43, 71)
P_REF = 127
LAWS = ('H_P', 'H_N', 'H_K', 'H_M')
S_LAW = {'H_P': 1.0, 'H_N': 2.0, 'H_K': 0.0}
# every cell of one p (base + fill-in); N5 cells have their own names and seeds and are never pooled with the N4 p=43 cells
ALL_CELLS = {59: r'(E1_std|N4fill59_std)_w\d+$', 97: r'(E6add97_std|N1add97_std|N4fill97_std)_w\d+$', 113: r'(N1add113_std|N4fill113_std)_w\d+$',
             127: r'N4add127_std_w\d+$', 43: r'N4add43_std_w\d+$'}
BASE_CELLS = B5.BASE_CELL
N5_CELLS = {43: os.environ.get('N5_TEST_P43', r'N5add43_std_w\d+$'), 71: r'N5add71_std_w\d+$'}   # N5_TEST_P43: dry run of `final` on existing cells only
WMEM_PRIOR_71 = (48, 64, 96)      # prior range of w_mem(71) (neighbours: p=59 -> 48, p=97 -> 96); replaced by the measured bracket in the second commit


def runs_of(d, p, cells):
    return d[d.cell.str.match(cells) & (d.labels == 'true') & (d.arch == 'mlp') & (d.p == p) & np.isclose(d.alpha, ALPHA) & (d.s == 1.0) & (d.wd == 1.0)]


def first_all_c(g):
    """smallest tested width from which every run at that width and at every wider tested width is outcome C (nan if the widest width has a non-C run)."""
    ws = sorted(g.w.unique()); okw = {w: bool((g[g.w == w].out == 'C').all()) for w in ws}
    first = np.nan
    for w in reversed(ws):
        if okw[w]: first = w
        else: break
    return first, okw


def slice_of(g, wmem_up):
    """(Y seeds x widths of ln delay, widths, info) for the slice rule; Y is None if no width qualifies."""
    first, okw = first_all_c(g)
    lim = max(first if np.isfinite(first) else np.inf, wmem_up if np.isfinite(wmem_up) else 0)
    ws = [w for w in sorted(g.w.unique()) if w >= lim]
    by = ('both' if first == wmem_up else 'w_mem upper end' if (wmem_up > first if np.isfinite(first) else False) else 'first all-C width')
    if np.isfinite(first) and first == g.w.min() and wmem_up <= first: by = 'first all-C width (= the smallest tested width)'
    info = dict(first_all_C=first, w_mem_upper=wmem_up, start=ws[0] if ws else np.nan, start_set_by=by, n_lower_widths_dropped=int((g.w.unique() < (ws[0] if ws else np.inf)).sum()))
    if not ws:
        return None, None, info
    h = g[g.w.isin(ws)]
    Y = h.pivot_table(index='rep', columns='w', values='ln_delay', aggfunc='mean').reindex(index=sorted(g.rep.unique()), columns=ws)
    return Y.values, np.array(ws, float), info


def floor_ok(ws, p):
    """rev 18 iii: >= 4 widths and >= 2 below the H_P prediction."""
    hp = KAPPA_P * p
    return (len(ws) >= 4 and int((ws < hp).sum()) >= 2), hp


def vertex(Y, ws):
    """point estimate of the quadratic vertex on the cell means (nan if not concave or outside the widths; no bootstrap)."""
    m = np.nanmean(Y, 0)
    if len(ws) < 3 or not np.isfinite(m).all(): return np.nan
    c, v, _, _ = stats_of_means(m, np.log(ws))
    return float(v) if (np.isfinite(v) and ws.min() <= v <= ws.max()) else np.nan


def variants_of(Y, ws, p, Yb=None, wsb=None):
    """vertices of the slice under drop-lowest, drop-highest and (existing slices) the base grid without fill-in cells; dict label -> vertex (nan = none / not available)."""
    out = {}
    for lab, sl in (('drop lowest', slice(1, None)), ('drop highest', slice(None, -1))):
        out[lab] = vertex(Y[:, sl], ws[sl]) if len(ws[sl]) >= 4 else np.nan
    if Yb is not None:
        out['base grid (no fill-in)'] = vertex(Yb, wsb) if (wsb is not None and len(wsb) >= 4) else np.nan
    return out


def score_slice(g, p, wmem_up, gb=None, nb=NB, seed=0):
    """one slice under the N5 rules.  g: all runs of the slice; gb: the base-grid subset (existing slices with fill-in cells) or None.  Returns (row dict, bootstrap draws)."""
    Y, ws, info = slice_of(g, wmem_up)
    row = dict(p=p, **info)
    if Y is None:
        row.update(status='not scored', scored=False, why='no width qualifies'); return row, None, None, None
    ok, hp = floor_ok(ws, p)
    row.update(widths=','.join(str(int(w)) for w in ws), n_widths=len(ws), n_below_HP_pred=int((ws < hp).sum()), HP_pred_floor=hp, n_seeds=int(Y.shape[0]))
    if not ok:
        row.update(status='not scored', scored=False, why='slice has < 4 widths or < 2 widths below the H_P prediction'); return row, None, Y, ws
    Yb, wsb = None, None
    if gb is not None:
        Yb, wsb, _ = slice_of(gb, wmem_up)
        if Yb is not None and not floor_ok(wsb, p)[0]: row['base_grid_floor'] = 'fails (< 4 widths or < 2 below H_P)'; Yb = None
    r, draws = classify(Y, ws, nb, seed)
    vr = variants_of(Y, ws, p, Yb, wsb)
    row.update(scored=True, status=r['status'], mean_ln_delay=r['mean_ln_delay'], n_per_width=r['n_per_width'], curvature=r.get('curvature'), curv_lo90=r.get('curv_lo90'), curv_hi90=r.get('curv_hi90'),
               w_peak=r.get('w_peak', np.nan), w_peak_lo90=r.get('w_peak_lo90', np.nan), w_peak_hi90=r.get('w_peak_hi90', np.nan), w_min=r['w_min'], w_max=r['w_max'],
               slope_first_hi90=r.get('slope_first_hi90'), slope_last_lo90=r.get('slope_last_lo90'), **{f'variant {k}': v for k, v in vr.items()})
    allv = [row['w_peak']] + [v for v in vr.values() if np.isfinite(v)] if r['status'] == 'resolved' else []
    if allv: row.update(range_lo=min(allv), range_hi=max(allv))
    return row, draws, Y, ws


# ------------------------------------------------------------------ rules with the second interval
def law_verdict(c, B, pred_ln, pred_draws, rng, variants=None):
    """c: slice row (status, w_min, w_max); B: draws; pred_draws: draws of ln pred (or None); variants: list of variant vertices (nan = none).  Returns (verdict, verdict_seed_only, lo, hi)."""
    st = c['status']
    if st != 'resolved':
        v = per_p_rule(st, pred_ln, None, c.get('w_min'), c.get('w_max'))[0] if st in ('bound_high', 'bound_low', 'none') else 'not scored'
        return v, v, np.nan, np.nan
    dd = draws_ln(B)
    pdr = rng.choice(pred_draws, len(dd)) if pred_draws is not None else pred_ln
    seed_only, lo, hi = per_p_rule('resolved', pred_ln, rng.choice(dd, len(dd)) - pdr)
    vv = np.array([v for v in (variants or []) if True], float)
    have = vv[np.isfinite(vv)]; lv = np.log(have) - pred_ln if len(have) else np.array([])
    if seed_only == 'consistent':
        v = 'consistent' if (len(have) == len(vv) and np.all(np.abs(lv) < MARGIN)) else 'undecided (a variant is outside the margin or has no vertex)'
    elif seed_only == 'excluded':
        same = (lo > MARGIN and np.all(lv > MARGIN)) or (hi < -MARGIN and np.all(lv < -MARGIN))
        v = 'excluded' if same else 'undecided (a variant is not beyond the margin)'
    else:
        v = seed_only
    return v, seed_only, lo, hi


def s_verdict(c43, B43, v43, c127, B127, v127, s_law, rng):
    """s(43,127) = (ln w127 - ln w43)/ln(127/43) on the seed draws; variants: every variant of one slice paired with the primary vertex of the other.  A slice without a resolved
    hump but with a bound gives the one-sided bound of analysis5.s_rule (rev 14); no second interval is applied to a bound.  Returns (verdict, seed_only, lo, hi, variant_min, variant_max)."""
    L = np.log(P_REF / 43)
    if c43['status'] != 'resolved' or c127['status'] != 'resolved':
        if c43['status'] in ('bound_high', 'bound_low', 'resolved') and c127['status'] in ('bound_high', 'bound_low', 'resolved'):
            lo_ = draws_ln(B43) if c43['status'] == 'resolved' else None; hi_ = draws_ln(B127) if c127['status'] == 'resolved' else None
            v, a, b, kind = B5.s_rule(c43['status'], c127['status'], lo_, hi_, (c43['w_min'], c43['w_max']), (c127['w_min'], c127['w_max']), s_law, rng)
            return v, v, a, b, np.nan, np.nan
        return 'not scored (a slice without a resolved hump or bound)', 'not scored', np.nan, np.nan, np.nan, np.nan
    d43, d127 = draws_ln(B43), draws_ln(B127); n = min(len(d43), len(d127))
    s = (rng.choice(d127, n) - rng.choice(d43, n)) / L
    lo, hi = np.percentile(s, [5, 95])
    so = 'consistent' if (lo - s_law > -S_MARGIN and hi - s_law < S_MARGIN) else 'excluded' if (lo - s_law > S_MARGIN or hi - s_law < -S_MARGIN) else 'undecided'
    w43, w127 = c43['w_peak'], c127['w_peak']
    sv = np.array([(np.log(w127) - np.log(x)) / L for x in v43] + [(np.log(x) - np.log(w43)) / L for x in v127], float); have = sv[np.isfinite(sv)]
    if so == 'consistent': v = 'consistent' if (len(have) == len(sv) and np.all(np.abs(have - s_law) < S_MARGIN)) else 'undecided (a variant is outside the margin or has no vertex)'
    elif so == 'excluded': v = 'excluded' if ((lo - s_law > S_MARGIN and np.all(have - s_law > S_MARGIN)) or (hi - s_law < -S_MARGIN and np.all(have - s_law < -S_MARGIN))) else 'undecided (a variant is not beyond the margin)'
    else: v = so
    return v, so, lo, hi, (float(have.min()) if len(have) else np.nan), (float(have.max()) if len(have) else np.nan)


# ------------------------------------------------------------------ stage 1: the existing slices restated
def wmem_table(d):
    wm = pd.DataFrame([w_mem_of(d, p) for p in (43, 59, 71, 97, 113, 127)])
    return wm


def restate(d, odir, nb=NB):
    wm = wmem_table(d).set_index('p')
    rows, draws, mats = [], {}, {}
    for p in (59, 97, 113, 127, 43):
        up = wm.loc[p].w_mem
        g = runs_of(d, p, ALL_CELLS[p]); gb = runs_of(d, p, BASE_CELLS[p]) if p != 43 else None
        fill = gb is not None and set(gb.w) != set(g.w)
        r, B, Y, ws = score_slice(g, p, up, gb if fill else None, nb, seed=p)
        r['cells'] = 'all cells (base + fill-in)' if fill else 'base grid (no fill-in cells exist)'
        rows.append(r); draws[p] = B; mats[p] = (Y, ws)
        if fill:                                                   # base grid under the rule, as a stand-alone variant
            rb, Bb, _, _ = score_slice(gb, p, up, None, nb, seed=p + 500); rb['cells'] = 'base grid only (variant)'; rows.append(rb)
    out = pd.DataFrame(rows); out.to_csv(odir + '/n5_restated_slices.csv', index=False)
    return out, draws, mats


# ------------------------------------------------------------------ stage 2: predictions
def hm_slope_range(wm, ps):
    """slope of ln w_mem on ln p over the slices ps, over every corner of the brackets (each p at its lower or upper end) and the upper-end set."""
    lo = [wm.loc[p].bracket_lo for p in ps]; up = [wm.loc[p].w_mem for p in ps]; x = np.log(ps)
    sl = lambda y: float(np.polyfit(x, np.log(y), 1)[0])
    c = [sl([(lo[i], up[i])[b] for i, b in enumerate(bits)]) for bits in itertools.product((0, 1), repeat=len(ps))]
    return sl(up), sl(lo), min(c), max(c)


def fit_predict(lw, T, fit_ps, W, nb, seed=71, qs=(43, 71, 127)):
    """laws fitted (ln space, unweighted mean of the log-ratios) on the slices fit_ps; returns {(law, q): (ln pred, draws of ln pred)} with the fit uncertainty from the seed bootstrap
    draws T of the fitted slices (the same recipe as analysis5.prereg)."""
    rng = np.random.default_rng(seed)
    k0 = fit_laws(lw, fit_ps, W); out = {}
    bd = {(law, q): [] for law in k0 for q in qs}
    for _ in range(nb):
        k = fit_laws({p: rng.choice(T[p]) for p in fit_ps}, fit_ps, W)
        for law in k0:
            for q in qs: bd[(law, q)].append(law_pred(k[law], law, q, W))
    for (law, q), v in bd.items(): out[(law, q)] = (float(law_pred(k0[law], law, q, W)), np.array(v), float(k0[law]))
    return out


def existing_fit(d, odir, nb=NB):
    res, draws, mats = restate(d, odir, nb)
    wm = wmem_table(d).set_index('p')
    prim = res[res.cells.isin(['all cells (base + fill-in)', 'base grid (no fill-in cells exist)'])].set_index('p')
    fit_ps = [p for p in P_FIT if prim.loc[p].status == 'resolved']
    lw = {p: np.log(prim.loc[p].w_peak) for p in fit_ps}
    T = {p: draws_ln(draws[p]) for p in fit_ps}
    return res, draws, mats, wm, prim, fit_ps, lw, T


def predict(d, odir, nb=NB):
    res, draws, mats, wm, prim, fit_ps, lw, T = existing_fit(d, odir, nb)
    wmem_up = {p: float(wm.loc[p].w_mem) for p in wm.index if np.isfinite(wm.loc[p].w_mem)}
    wmem_lo = {p: float(wm.loc[p].bracket_lo) for p in wmem_up if np.isfinite(wm.loc[p].bracket_lo)}
    rows, P = [], {}
    for prior71 in WMEM_PRIOR_71:
        W = dict(wmem_up); W[71] = float(prior71)
        pr = fit_predict(lw, T, fit_ps, W, nb)
        for (law, q), (pt, dr, k) in pr.items():
            if law != 'H_M' and prior71 != WMEM_PRIOR_71[0]: continue
            a, b = np.percentile(dr, [5, 95]); P[(law, q, prior71 if law == 'H_M' else None)] = pt
            rows.append(dict(law=law, p=q, w_mem_71_assumed=prior71 if law == 'H_M' else np.nan, slices_fitted=','.join(map(str, fit_ps)), ln_kappa=k, kappa=np.exp(k), w_pred=np.exp(pt),
                             w_pred_lo90=np.exp(a), w_pred_hi90=np.exp(b), fit_residuals=';'.join(f'p{p}:{lw[p] - law_pred(k, law, p, W):+.2f}' for p in fit_ps)))
    pr = pd.DataFrame(rows); pr.to_csv(odir + '/n5_law_predictions.csv', index=False)
    gaps = []
    for q in (43, 71):
        for prior71 in (WMEM_PRIOR_71 if q == 71 else (None,)):
            Pq = {law: np.exp(P[(law, q, prior71 if law == 'H_M' else None)] if (law != 'H_M' or q == 71) else P[(law, q, WMEM_PRIOR_71[0])]) for law in LAWS}
            for a, b in itertools.combinations(LAWS, 2):
                gaps.append(dict(p=q, w_mem_71_assumed=prior71, pair=f'{a} - {b}', ln_gap=np.log(Pq[a] / Pq[b]), ratio=Pq[a] / Pq[b], gap_over_margin=abs(np.log(Pq[a] / Pq[b])) / MARGIN))
    pd.DataFrame(gaps).to_csv(odir + '/n5_law_gaps.csv', index=False)
    sl = []
    for ps, lab in (((43, 59, 97, 113, 127), 'slices 43, 59, 97, 113, 127 (no p=71)'), ((43, 71, 97, 113, 127), 'slices 43, 71, 97, 113, 127'), ((43, 127), 's_new: slices 43, 127')):
        for p71 in (WMEM_PRIOR_71 if 71 in ps else (None,)):
            wmt = wm.copy()
            if p71 is not None: wmt.loc[71, 'w_mem'] = float(p71); wmt.loc[71, 'bracket_lo'] = float(p71)
            up, lo, cmin, cmax = hm_slope_range(wmt, list(ps))
            sl.append(dict(slices=lab, w_mem_71_assumed=p71, slope_upper_ends=up, slope_lower_ends=lo, slope_min_over_bracket_corners=cmin, slope_max_over_bracket_corners=cmax, H_P=1.0, H_N=2.0, H_K=0.0))
    sl = pd.DataFrame(sl); sl.to_csv(odir + '/n5_wmem_slopes.csv', index=False)
    return res, pr, pd.DataFrame(gaps), sl


# ------------------------------------------------------------------ stage 3: simulated power
def p43_template(d):
    """observed p=43 extended slice w >= 32: (ln widths, residuals of the cell means about their OLS quadratic, ln vertex of that quadratic)."""
    g = runs_of(d, 43, ALL_CELLS[43]); g = g[g.w >= 32]
    Y = g.pivot_table(index='rep', columns='w', values='ln_delay', aggfunc='mean'); ws = np.array(Y.columns, float); m = Y.values.mean(0); lw = np.log(ws)
    x = lw - lw.mean(); X = np.c_[np.ones_like(x), x, x ** 2]; c = np.linalg.pinv(X) @ m
    return lw, m - X @ c, float(lw.mean() - c[1] / (2 * c[2]))


def p43_informed(d):
    """the observed p=43 extended slice w >= 32 (all C): curvature and noise of the 'informed' world (data seen before N5 was designed; labelled)."""
    g = runs_of(d, 43, ALL_CELLS[43]); g = g[g.w >= 32]
    Y = g.pivot_table(index='rep', columns='w', values='ln_delay', aggfunc='mean'); ws = np.array(Y.columns, float); Y = Y.values
    R = Y - Y.mean(0); rep = R.mean(1)
    sr = np.sqrt(max(rep.var(ddof=1) - 0, 0)); se = np.sqrt(((R - rep[:, None]) ** 2).sum() / (R.size - R.shape[0] - R.shape[1] + 1))
    return float(stats_of_means(Y.mean(0), np.log(ws))[0]), float(sr), float(se)


def simulate_n5(d, preds, base127, nsim=300, nb=300, seed=21, curvature=None, noise=None, pnotc_32=0.05, wmem71_prior=WMEM_PRIOR_71, template=None):
    """Worlds: one law true (peak at its committed prediction at p=43 and p=71, a parabola in ln w with the given curvature, seed-common and idiosyncratic noise), the N5 grids and
    seed numbers (p=43: 32..320 (10 widths since addendum 1; the first power table, run on 32..256, is n5_power_simulation_grid9.csv), 8 seeds; p=71: 48..384, 6 seeds), the slice rule with simulated outcomes (P(run not C) = 0.67 (w_mem/w)^k, k set so that P(not C at w=32, p=43) = pnotc_32;
    w_mem(43)=24 known; w_mem(71) drawn from the prior), p=127 fixed at the restated slice.  The full N5 rule (floor, guard, bounds, second interval, per-p, s(43,127)) is applied.
    preds[(law, q)] = (ln pred, draws of ln pred) with H_M at p=71 given per assumed w_mem(71)."""
    sr, se = noise
    rng = np.random.default_rng(seed)
    c127, Bd127, v127 = base127
    GR = {43: np.array([32, 48, 64, 80, 96, 128, 160, 192, 256, 320.]), 71: np.array([48, 64, 96, 128, 160, 192, 256, 320, 384.])}
    NS = {43: 8, 71: 6}
    k = np.log(0.67 / pnotc_32) / np.log(32 / 24)
    rows = []
    for world in LAWS:
        for sim in range(nsim):
            wm71 = float(rng.choice(wmem71_prior)); WM = {43: 24.0, 71: wm71}
            row = dict(world=world, sim=sim, w_mem_71=wm71); cl, drw, var = {}, {}, {}
            for q in (43, 71):
                pk = np.exp(preds[(world, q, wm71 if (world == 'H_M' and q == 71) else None)][0])
                ws = GR[q]; n = NS[q]
                lwq = np.log(ws)
                if template is None: mean = 0.5 * curvature * (lwq - np.log(pk)) ** 2
                else:                # observed p=43 shape: parabola + the observed residuals of the cell means (clamped at the ends), shifted so that its vertex sits at the law's peak
                    lw_t, res_t, v_t = template; u = lwq - (np.log(pk) - v_t)
                    mean = 0.5 * curvature * (u - v_t) ** 2 + np.interp(u, lw_t, res_t)
                Y = mean + rng.normal(0, sr, (n, 1)) + rng.normal(0, se, (n, len(ws)))
                notc = rng.random((n, len(ws))) < np.minimum(0.97, 0.67 * (WM[q] / ws) ** k)
                allc = ~notc.any(0)
                first = np.nan
                for j in range(len(ws) - 1, -1, -1):
                    if allc[j]: first = ws[j]
                    else: break
                lim = max(first if np.isfinite(first) else np.inf, WM[q])
                keep = ws >= lim
                row[f'start_{q}'] = float(ws[keep][0]) if keep.any() else np.nan; row[f'peak_{q}'] = pk
                row[f'start_above_peak_{q}'] = bool(keep.any() and ws[keep][0] > pk)
                if not keep.any() or not floor_ok(ws[keep], q)[0]:
                    cl[q] = dict(status='not scored'); drw[q] = None; var[q] = []; row[f'status_{q}'] = 'not scored'; continue
                Ys, wss = Y[:, keep], ws[keep]
                c, Bq = classify(Ys, wss, nb, seed=int(rng.integers(1 << 30)))
                vr = list(variants_of(Ys, wss, q).values())
                c.update(w_peak=c.get('w_peak', np.nan)); cl[q] = c; drw[q] = Bq; var[q] = vr; row[f'status_{q}'] = c['status']
                row[f'peak_in_{q}'] = c.get('w_peak', np.nan)
            for law in LAWS:
                for q in (43, 71):
                    key = (law, q, wm71 if (law == 'H_M' and q == 71) else None)
                    row[f'p{q}_{law}'] = law_verdict(cl[q], drw[q], preds[key][0], preds[key][1], rng, var[q])[0] if cl[q]['status'] != 'not scored' else 'not scored (slice rule)'
                s_law = S_LAW.get(law) if law != 'H_M' else preds[('H_M_s', wm71)]
                row[f's_{law}'] = s_verdict(cl[43], drw[43], var[43], c127, Bd127, v127, s_law, rng)[0] if cl[43]['status'] != 'not scored' else 'not scored'
            rows.append(row)
    return pd.DataFrame(rows)


cons = lambda s: s.str.startswith('consistent')
exc = lambda s: s.str.startswith('excluded')


def summarize_n5(sim, tag):
    out = []
    for world, g in sim.groupby('world'):
        r = dict(tag=tag, true_law=world, n_sim=len(g))
        for q in (43, 71):
            r[f'p_scored_{q}'] = float((g[f'status_{q}'] != 'not scored').mean()); r[f'p_resolved_{q}'] = float((g[f'status_{q}'] == 'resolved').mean())
            r[f'p_start_above_peak_{q}'] = float(g[f'start_above_peak_{q}'].mean())
        for law in LAWS:
            r[f'p43_{law}_consistent'] = float(cons(g[f'p43_{law}']).mean()); r[f'p43_{law}_excluded'] = float(exc(g[f'p43_{law}']).mean())
            r[f'p71_{law}_consistent'] = float(cons(g[f'p71_{law}']).mean()); r[f's_{law}_consistent'] = float(cons(g[f's_{law}']).mean()); r[f's_{law}_excluded'] = float(exc(g[f's_{law}']).mean())
        for lab, f in (('s(43,127)', lambda l: g[f's_{l}']), ('p=43 per-p', lambda l: g[f'p43_{l}']), ('p=71 per-p', lambda l: g[f'p71_{l}'])):
            r[f'P[(H_P or H_M consistent) & H_K, H_N excluded] {lab}'] = float(((cons(f('H_P')) | cons(f('H_M'))) & exc(f('H_K')) & exc(f('H_N'))).mean())
            r[f'P[H_K consistent] {lab}'] = float(cons(f('H_K')).mean())
            r[f'P[H_P consistent & H_K excluded] {lab}'] = float((cons(f('H_P')) & exc(f('H_K'))).mean())
            r[f'P[H_P and H_M both consistent] {lab}'] = float((cons(f('H_P')) & cons(f('H_M'))).mean())
        r['P[both p=43 and p=71: (H_P or H_M consistent) & H_K, H_N excluded]'] = float(((cons(g.p43_H_P) | cons(g.p43_H_M)) & exc(g.p43_H_K) & exc(g.p43_H_N) & (cons(g.p71_H_P) | cons(g.p71_H_M)) & exc(g.p71_H_K) & exc(g.p71_H_N)).mean())
        out.append(r)
    return pd.DataFrame(out)


def power(d, odir):
    res, draws, mats, wm, prim, fit_ps, lw, T = existing_fit(d, odir, 400)
    c127 = prim.loc[P_REF].to_dict(); B127 = draws[P_REF]
    Yb, wsb = mats[P_REF]; v127 = list(variants_of(Yb, wsb, P_REF).values())
    base127 = (c127, B127, v127)
    wmem_up = {p: float(wm.loc[p].w_mem) for p in wm.index if np.isfinite(wm.loc[p].w_mem)}
    preds = {}
    for w71 in WMEM_PRIOR_71:
        W = dict(wmem_up); W[71] = float(w71)
        for (law, q), (pt, dr, k) in fit_predict(lw, T, fit_ps, W, 400).items():
            if law == 'H_M' and q == 71: preds[(law, q, float(w71))] = (pt, dr)
            elif law != 'H_M' or q == 43: preds[(law, q, None)] = (pt, dr)
        preds[('H_M_s', float(w71))] = float(np.log(W[P_REF] / W[43]) / np.log(P_REF / 43))
    cur_inf, sr_inf, se_inf = p43_informed(d)
    sr0, se0, cur0 = B5.noise_of(d)
    worlds = (('A: curvature and noise of the p=97/113 slices (sharp hump)', cur0, (sr0, se0), 0.05),
              ('B: informed by the observed p=43 slice w>=32 (curvature and noise of that slice; seen data)', cur_inf, (sr_inf, se_inf), 0.05),
              ('C: B with half the curvature', 0.5 * cur_inf, (sr_inf, se_inf), 0.05),
              ('D: B with P(run not C at w=32, p=43) = 0.15 (more capacity failures above w_mem)', cur_inf, (sr_inf, se_inf), 0.15),
              ('E: B with the observed shape of the p=43 cell means (parabola + their residuals), shifted to each law\'s peak', cur_inf, (sr_inf, se_inf), 0.05))
    sims, sums = [], []
    nsim = int(os.environ.get('N5_NSIM', 300))
    wm71_fixed = os.environ.get('N5_WMEM71')   # second commit: w_mem(71) fixed at the measured upper end instead of drawn from the prior; outputs get the suffix _wmem71_<w>
    for tag, cur, nz, pn in worlds:
        sim = simulate_n5(d, preds, base127, nsim=nsim, nb=300, curvature=cur, noise=nz, pnotc_32=pn, template=p43_template(d) if tag.startswith('E') else None, **({'wmem71_prior': (float(wm71_fixed),)} if wm71_fixed else {}))
        sim.insert(0, 'tag', tag); sims.append(sim)
        sums.append(summarize_n5(sim, f'{tag}; curvature {cur:.2f}, seed-common sd {nz[0]:.3f}, idiosyncratic sd {nz[1]:.3f}, P(not C at w=32) {pn}'))
    suf = f'_wmem71_{wm71_fixed}' if wm71_fixed else ''
    pd.concat(sims).to_csv(odir + f'/n5_power_simulation_runs{suf}.csv', index=False)
    R = pd.concat(sums); R.to_csv(odir + f'/n5_power_simulation{suf}.csv', index=False)
    return R


# ------------------------------------------------------------------ second commit: H_M at p=71 from the measured capacity bracket
def hm71(d, odir, nb=NB):
    res, draws, mats, wm, prim, fit_ps, lw, T = existing_fit(d, odir, nb)
    m = wm.loc[71]
    rows = []
    for lab, w71 in (('w_mem(71) = upper end of the bracket (primary)', m.w_mem), ('w_mem(71) = lower end of the bracket (sensitivity)', m.bracket_lo)):
        if not np.isfinite(w71): rows.append(dict(variant=lab, note=f'no value ({m.status})')); continue
        W = {p: float(wm.loc[p].w_mem) for p in wm.index if np.isfinite(wm.loc[p].w_mem)}
        W[71] = float(w71)
        pr = fit_predict(lw, T, fit_ps, W, nb, seed=73, qs=(43, 71))
        for q in (43, 71):
            pt, dr, k = pr[('H_M', q)]; a_, b_ = np.percentile(dr, [5, 95]); hp = pr[('H_P', q)][0]
            rows.append(dict(variant=lab, p=q, w_mem_71=w71, w_mem_status=m.status, kappa_M=np.exp(k), w_pred_H_M=np.exp(pt), lo90=np.exp(a_), hi90=np.exp(b_), w_pred_H_P=np.exp(hp), ln_gap_HP_minus_HM=hp - pt))
    out = pd.DataFrame(rows); out.to_csv(odir + '/n5_hm71.csv', index=False); return out


# ------------------------------------------------------------------ after the N5 cells: the delay slices, verdicts, s(43,127), the all-slice slope
def outcomes_table(d, p, cells):
    g = d[d.cell.str.match(cells) & (d.labels == 'true') & (d.arch == 'mlp') & (d.p == p)]
    return g.groupby('w').agg(n_runs=('rep', 'size'), n_C=('out', lambda x: int((x == 'C').sum())), n_D=('out', lambda x: int((x == 'D').sum())), n_A=('out', lambda x: int((x == 'A').sum())),
                               n_B=('out', lambda x: int((x == 'B').sum()))).reset_index().assign(p=p)


def all_slice_slope(items, nb, seed=5):
    """items: {p: (ln w_peak point, ln w_peak draws)}; unweighted OLS of ln w on ln p; seed-bootstrap interval, leave-one-p-out (point and bootstrap interval), residual sd of the points."""
    rng = np.random.default_rng(seed)
    ps = sorted(items); x = np.log(ps)
    slope = lambda xs, ys: float(np.polyfit(xs, ys, 1)[0]) if len(xs) >= 2 else np.nan
    pt = slope(x, [items[p][0] for p in ps])
    res = np.array([items[p][0] for p in ps]) - np.polyval(np.polyfit(x, [items[p][0] for p in ps], 1), x)
    bs = np.array([slope(x, [rng.choice(items[p][1]) for p in ps]) for _ in range(nb)])
    out = dict(slices=','.join(map(str, ps)), slope=pt, lo90=np.percentile(bs, 5), hi90=np.percentile(bs, 95), resid_sd_between_slices=float(res.std(ddof=2)) if len(ps) > 2 else np.nan)
    loo = []
    for q in ps:
        rest = [p for p in ps if p != q]; xr = np.log(rest)
        b = np.array([slope(xr, [rng.choice(items[p][1]) for p in rest]) for _ in range(nb)])
        loo.append(dict(left_out=q, slope=slope(xr, [items[p][0] for p in rest]), lo90=np.percentile(b, 5), hi90=np.percentile(b, 95)))
    L = pd.DataFrame(loo)
    out.update(loo_min=L.slope.min(), loo_max=L.slope.max(), envelope_lo90=min(out['lo90'], L.lo90.min()), envelope_hi90=max(out['hi90'], L.hi90.max()))
    return out, L


def final(d, odir, nb=NB):
    """the N5 result tables; requires the N5 cells (N5_CELLS) in the merged runs.  Predictions: the laws fitted on the restated p=97/113/127 slices (committed before launch);
    H_M at p=71 from the measured w_mem(71)."""
    res, draws, mats, wm, prim, fit_ps, lw, T = existing_fit(d, odir, nb)
    W = {p: float(wm.loc[p].w_mem) for p in wm.index if np.isfinite(wm.loc[p].w_mem)}
    wm.reset_index().to_csv(odir + '/n5_wmem.csv', index=False)
    pr = fit_predict(lw, T, fit_ps, W, nb, seed=71, qs=(43, 71, 127) if 71 in W else (43, 127))
    rng = np.random.default_rng(55)
    rows, dr_, mt, oc = [], {}, {}, []
    for q in P_NEW:
        g = runs_of(d, q, N5_CELLS[q])
        if not len(g):
            print(f'p={q}: no N5 runs'); continue
        oc.append(outcomes_table(d, q, N5_CELLS[q]))
        r, B, Y, ws = score_slice(g, q, W.get(q, np.nan), None, nb, seed=q + 5)
        r['cells'] = 'N5 (fresh seeds)'; r['budget'] = int(g.budget.max()); rows.append(r); dr_[q] = B; mt[q] = (Y, ws)
    sl = pd.DataFrame(rows); sl.to_csv(odir + '/n5_slices.csv', index=False)
    pd.concat(oc).to_csv(odir + '/n5_outcomes.csv', index=False)
    c127 = prim.loc[P_REF].to_dict(); B127 = draws[P_REF]
    Y127, ws127 = mats[P_REF]; v127 = list(variants_of(Y127, ws127, P_REF).values())
    hm_s = float(np.log(W[P_REF] / W[43]) / np.log(P_REF / 43))
    s_laws = dict(S_LAW, H_M=hm_s)
    vrows, gaprows = [], []
    for r in rows:
        q = int(r['p'])
        if not r['scored']:
            vrows += [dict(p=q, law=l, verdict='not scored (slice rule floor)') for l in LAWS]; continue
        vr = [r.get('variant drop lowest', np.nan), r.get('variant drop highest', np.nan)]
        for law in LAWS:
            pt, dr, _ = pr[(law, q)]
            v, so, lo, hi = law_verdict(r, dr_[q], pt, dr, rng, vr)
            vrow = dict(p=q, law=law, w_pred=np.exp(pt), w_pred_lo90=np.exp(np.percentile(dr, 5)), w_pred_hi90=np.exp(np.percentile(dr, 95)), status=r['status'], w_peak=r.get('w_peak'),
                        w_peak_lo90=r.get('w_peak_lo90'), w_peak_hi90=r.get('w_peak_hi90'), variant_range=f"{r.get('range_lo', np.nan):.0f}-{r.get('range_hi', np.nan):.0f}",
                        ln_diff_lo90=lo, ln_diff_hi90=hi, verdict_seed_only=so, verdict=v)
            if r['status'] == 'resolved': vrow['ln_diff'] = float(np.log(r['w_peak']) - pt)
            if q == 43:
                s_v, s_so, slo, shi, vmin, vmax = s_verdict(r, dr_[43], vr, c127, B127, v127, s_laws[law], rng)
                vrow.update(s_law=s_laws[law], s_verdict=s_v, s_seed_only=s_so, s_lo90=slo, s_hi90=shi, s_variant_min=vmin, s_variant_max=vmax)
            vrows.append(vrow)
        if r['status'] == 'resolved':
            dd = draws_ln(dr_[q]); pP, pM = pr[('H_P', q)][0], pr[('H_M', q)][0]; a_, b_ = min(pP, pM), max(pP, pM)
            lo90, hi90 = np.percentile(dd, [5, 95])
            gaprows.append(dict(p=q, w_peak=r['w_peak'], w_peak_lo90=r['w_peak_lo90'], w_peak_hi90=r['w_peak_hi90'], w_pred_H_P=np.exp(pP), w_pred_H_M=np.exp(pM), ln_gap_HP_minus_HM=pP - pM,
                                gap_over_margin=abs(pP - pM) / MARGIN, frac_draws_between=float(((dd >= a_) & (dd <= b_)).mean()), interval_wholly_between=bool(lo90 >= a_ and hi90 <= b_),
                                position_in_gap=float((np.log(r['w_peak']) - a_) / (b_ - a_)) if b_ > a_ else np.nan))
    pd.DataFrame(vrows).to_csv(odir + '/n5_verdicts.csv', index=False); pd.DataFrame(gaprows).to_csv(odir + '/n5_hp_hm_gap.csv', index=False)
    # secondary: the post hoc lead (w_peak(43) ~ 91 on the frozen w >= 32 slice, 101 on the extended slice)
    lead = []
    if 43 in dr_ and dr_[43] is not None and rows[0]['status'] == 'resolved':
        dd = draws_ln(dr_[43])
        for ref in (91.0, 101.0):
            lo, hi = np.percentile(dd - np.log(ref), [5, 95])
            lead.append(dict(reference=ref, w_peak=rows[0]['w_peak'], ln_diff_lo90=lo, ln_diff_hi90=hi, verdict='reproduced (inside +-0.4)' if (lo > -MARGIN and hi < MARGIN) else 'withdrawn (wholly outside +-0.4)' if (lo > MARGIN or hi < -MARGIN) else 'undecided'))
    pd.DataFrame(lead).to_csv(odir + '/n5_lead_check.csv', index=False)
    # all-slice slope
    items = {}
    for p in (59, 97, 113, 127):
        if prim.loc[p].status == 'resolved': items[p] = (float(np.log(prim.loc[p].w_peak)), draws_ln(draws[p]))
    for r in rows:
        if r['status'] == 'resolved': items[int(r['p'])] = (float(np.log(r['w_peak'])), draws_ln(dr_[int(r['p'])]))
    srows, lrows = [], []
    for lab, ps in (('p=43 (N5), 71, 97, 113, 127', (43, 71, 97, 113, 127)), ('+ p=59 restated', (43, 59, 71, 97, 113, 127)), ('p=43 (N5), 97, 113, 127 (no p=71)', (43, 97, 113, 127))):
        if all(p in items for p in ps):
            o, L = all_slice_slope({p: items[p] for p in ps}, nb); o['set'] = lab
            wmt = wm.copy(); h = hm_slope_range(wmt, list(ps)); o.update(H_M_slope_upper_ends=h[0], H_M_slope_lower_ends=h[1], H_M_slope_corner_min=h[2], H_M_slope_corner_max=h[3])
            srows.append(o); lrows.append(L.assign(set=lab))
    pd.DataFrame(srows).to_csv(odir + '/n5_all_slice_slope.csv', index=False)
    if lrows: pd.concat(lrows).to_csv(odir + '/n5_loo_slope.csv', index=False)
    cur = [dict(p=int(r['p']), cells='N5', widths=r['widths'], mean_ln_delay=r['mean_ln_delay'], n_per_width=r['n_per_width']) for r in rows if r['scored']]
    pd.DataFrame(cur).to_csv(odir + '/n5_curves.csv', index=False)
    return sl, pd.DataFrame(vrows), pd.DataFrame(gaprows), pd.DataFrame(lead), pd.DataFrame(srows)


if __name__ == '__main__':
    d = A.prep(sys.argv[1]); A.OUT = sys.argv[2]
    mode = sys.argv[3]
    pd.set_option('display.width', 250, 'display.max_columns', 80, 'display.max_colwidth', 60)
    os.makedirs(A.OUT, exist_ok=True)
    if mode == 'restate':
        print(restate(d, A.OUT)[0].T.to_string())
    elif mode == 'predict':
        for x in predict(d, A.OUT): print(x.to_string()); print()
    elif mode == 'power':
        print(power(d, A.OUT).T.round(2).to_string())
    elif mode == 'hm71':
        print(hm71(d, A.OUT).to_string())
    elif mode == 'final':
        for x in final(d, A.OUT): print(x.T.to_string() if len(x) < 4 else x.to_string()); print()
    else:
        raise SystemExit('unknown mode ' + mode)
