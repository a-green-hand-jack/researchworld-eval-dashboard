"""N4 (idea-repo#8, Brief rev 12 -> 13 -> 14): where is the delay hump at alpha=.6, as a function of p?
usage: python3 src/analysis5.py results/main_runs.csv results/analysis [prereg|power|full]
   prereg -> n4_peaks_existing.csv, n4_law_predictions.csv, n4_law_gaps.csv   (existing slices p=59, 97, 113; written before any N4 result was read)
   power  -> n4_power_simulation.csv, n4_power_simulation_verdicts.csv        (simulated rule outcomes under each law; needs no N4 cell)
   full   -> n4_peaks.csv, n4_verdicts.csv, n4_snew.csv, n4_wpeak_over_wmem.csv, n4_wmem.csv, n4_law_fits.csv, n4_sensitivity.csv, n4_curves.csv

Statistic: w_peak = argmax of the OLS quadratic (unweighted) of the cell-mean ln delay (outcome-C runs) on ln w over the slice's widths.  Guard (rev 13): reported
as a peak only if (i) the 90% interval of the curvature (5-95 percentile of a cluster bootstrap over the seed index) lies below 0 and (ii) the vertex lies inside
the tested widths.  Rev 14: otherwise the slice is a BOUND when the end-point slope says so (w_peak > w_max if the mean ln delay rises over the last two widths
with the 5th percentile of that slope above 0; w_peak < w_min symmetric on the first two widths), else 'no resolved hump' (the laws are silent).
Bootstrap: the seed index is shared across widths in every slice used here (seed_init = seed_split = seed, the same seeds at every width of E1, E6add97, N1add97,
N1add113 and the N4 cells), so seeds are resampled as clusters (all widths of a seed together).
Laws (ln space, one parameter, unweighted mean of the log-ratios over the slices with a resolved peak):  H_P w=kp, H_N w=k*alpha*p^2, H_K w=const, H_M w=k*w_mem(p).
Per-p rule (secondary): ln w_obs - ln w_pred (joint bootstrap) 90% interval inside +-0.4 consistent, wholly outside excluded, else undecided; a bound excludes a law
whose prediction widened by +-0.4 lies on the other side and never makes a law consistent.
Primary statistic: s_new = (ln w_127 - ln w_43)/ln(127/43); laws predict 1, 2, 0 and the slope of the bracketed w_mem; margin +-0.5 in slope (same rule; a bound on
one slice gives a one-sided bound on s_new).
"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A

MARGIN = 0.4            # per-p margin, ln w
S_MARGIN = 0.5          # margin on s_new
NB = 2000
ALPHA = 0.6
LAWS = ('H_P', 'H_N', 'H_K', 'H_M')
S_LAW = {'H_P': 1.0, 'H_N': 2.0, 'H_K': 0.0}
P_LO, P_HI = 43, 127
SLICES = {59: r'(E1_std|N4fill59_std)_w\d+$', 97: r'(E6add97_std|N1add97_std|N4fill97_std)_w\d+$', 113: r'(N1add113_std|N4fill113_std)_w\d+$',
          127: r'N4add127_std_w\d+$', 43: r'N4add43_std_w\d+$'}
BASE_CELL = {59: r'E1_std_w\d+$', 97: r'(E6add97_std|N1add97_std)_w\d+$', 113: r'N1add113_std_w\d+$', 127: r'N4add127_std_w\d+$', 43: r'N4add43_std_w\d+$'}


# ------------------------------------------------------------------ slice statistic
P43_FROZEN_MAX = 192      # frozen p=43 grid 16..192 (51820e9); the extension (rev 15) adds w=256, 320 and is a secondary result


def slice_frame(d, p, filled=False, extended=False):
    g = d[d.cell.str.match(SLICES[p] if filled else BASE_CELL[p]) & (d.labels == 'true') & (d.arch == 'mlp') & (d.p == p) & np.isclose(d.alpha, ALPHA)
          & (d.s == 1.0) & (d.wd == 1.0)]
    return g if (p != P_LO or extended) else g[g.w <= P43_FROZEN_MAX]


def to_matrix(g, bound=True):
    """(seeds x widths) matrix of ln delay (nan where a run has none), the widths, the seed ids.  bound=True (the code that produced the registered stage-1 numbers and
    all verdicts): outcome-D runs (fit, not generalised in the budget) enter at their lower bound ln(budget - t_fit), so the cell mean of a width with D runs is
    itself a lower bound; the design.md text of stage 1 said 'outcome-C runs', which is true of every width except p=59 w=32 (2 D runs) and p=43 w=16/24.
    bound=False keeps the outcome-C runs only (variant, reported beside)."""
    h = g[g.has_delay & g.ln_delay.notna() & (True if bound else ~g.cens)]
    Y = h.pivot_table(index='rep', columns='w', values='ln_delay', aggfunc='mean')
    Y = Y.reindex(index=sorted(g.rep.unique()), columns=sorted(g.w.unique()))
    return Y.values, np.array(Y.columns, float), np.array(Y.index)


def stats_of_means(M, lw):
    """M: (..., nw) cell means -> curvature, vertex (nan if not concave), first-two-widths slope, last-two-widths slope (vectorised over leading axes)."""
    x = lw - lw.mean()
    X = np.c_[np.ones_like(x), x, x ** 2]
    coef = M @ np.linalg.pinv(X).T                      # (..., 3): c0, c1, c2 of the OLS quadratic
    c1, c2 = coef[..., 1], coef[..., 2]
    with np.errstate(divide='ignore', invalid='ignore'):
        vert = np.where(c2 < 0, np.exp(np.clip(lw.mean() - c1 / (2 * c2), -50, 50)), np.nan)
    return 2 * c2, vert, (M[..., 1] - M[..., 0]) / (lw[1] - lw[0]), (M[..., -1] - M[..., -2]) / (lw[-1] - lw[-2])


def boot_matrix(Y, nb, rng):
    """cluster bootstrap over the rows (seeds) of Y: (nb, nw) matrix of resampled cell means (nan if a width has no value in the draw)."""
    n = Y.shape[0]
    V = Y[rng.integers(0, n, size=(nb, n))]             # (nb, n, nw)
    cnt = np.isfinite(V).sum(1)
    s = np.nansum(V, 1)
    return np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan)


def classify(Y, ws, nb=NB, seed=0):
    """one slice: observed statistics, bootstrap intervals, status resolved / bound_high / bound_low / none; returns (dict, draws (nb x 2: curvature, vertex))."""
    rng = np.random.default_rng(seed)
    lw = np.log(ws)
    with np.errstate(invalid='ignore'):
        m = np.nanmean(Y, 0)
    r = dict(widths=','.join(str(int(w)) for w in ws), mean_ln_delay=','.join(f'{v:.2f}' for v in m),
             n_per_width=','.join(str(int(np.isfinite(Y[:, j]).sum())) for j in range(len(ws))), n_seeds=int(Y.shape[0]), w_min=float(ws.min()), w_max=float(ws.max()))
    if len(ws) < 3 or not np.isfinite(m).all():
        r.update(status='none', resolved=False, note='fewer than 3 widths with a finite mean log-delay')
        return r, np.full((nb, 2), np.nan)
    curv, wq, s_first, s_last = [float(x) for x in stats_of_means(m, lw)]
    M = boot_matrix(Y, nb, rng)
    M = M[np.isfinite(M).all(1)]
    bc, bv, bf, bl = stats_of_means(M, lw)
    c_lo, c_hi = np.percentile(bc, [5, 95])
    conc = np.isfinite(bv)
    inside = bool(ws.min() <= wq <= ws.max()) if np.isfinite(wq) else False
    r.update(curvature=curv, curv_lo90=c_lo, curv_hi90=c_hi, frac_concave_draws=float(conc.mean()), w_peak_quad=wq, vertex_inside_tested_widths=inside,
             slope_last_two=s_last, slope_last_lo90=np.percentile(bl, 5), slope_last_hi90=np.percentile(bl, 95),
             slope_first_two=s_first, slope_first_lo90=np.percentile(bf, 5), slope_first_hi90=np.percentile(bf, 95), argmax_cell_mean_w=float(ws[np.nanargmax(m)]))
    if c_hi < 0 and inside:
        r.update(status='resolved', w_peak=wq, w_peak_lo90=float(np.percentile(bv[conc], 5)), w_peak_hi90=float(np.percentile(bv[conc], 95)))
    elif r['slope_last_lo90'] > 0 and not r['slope_first_hi90'] < 0:
        r.update(status='bound_high', note=f'w_peak > {int(ws.max())}: the mean ln delay still rises over the last two widths (90%)')
    elif r['slope_first_hi90'] < 0 and not r['slope_last_lo90'] > 0:
        r.update(status='bound_low', note=f'w_peak < {int(ws.min())}: the mean ln delay falls over the first two widths (90%)')
    else:
        r.update(status='none', note='no resolved hump: curvature interval not below 0 or vertex outside the tested widths, and no end-point slope resolved')
    r['resolved'] = r['status'] == 'resolved'
    return r, np.c_[bc, bv]


def describe(g, p, nb=NB, seed=0):
    Y, ws, reps = to_matrix(g)
    r, draws = classify(Y, ws, nb, seed)
    r = dict(p=p, alpha=ALPHA, n_runs=len(g), n_not_C=int((~(g.has_delay & g.ln_delay.notna())).sum()), **r)
    r.setdefault('w_peak', np.nan)
    return r, draws


def draws_ln(dr):
    """ln vertex draws of the concave draws."""
    v = dr[:, 1]
    return np.log(v[np.isfinite(v)])


# ------------------------------------------------------------------ laws
def fit_laws(lw_obs, ps, wmem=None):
    """ln-space one-parameter fits: dict law -> ln kappa (H_K: ln const) from {p: ln w_peak} on the slices ps."""
    ps = list(ps)
    out = {'H_P': np.mean([lw_obs[p] - np.log(p) for p in ps]), 'H_N': np.mean([lw_obs[p] - np.log(ALPHA * p * p) for p in ps]), 'H_K': np.mean([lw_obs[p] for p in ps])}
    if wmem is not None and all(p in wmem and np.isfinite(wmem[p]) for p in ps):
        out['H_M'] = np.mean([lw_obs[p] - np.log(wmem[p]) for p in ps])
    return out


def law_pred(k, law, p, wmem=None):
    if law == 'H_P': return k + np.log(p)
    if law == 'H_N': return k + np.log(ALPHA * p * p)
    if law == 'H_K': return k
    if law == 'H_M': return k + np.log(wmem[p])


def w_mem_of(d, p, frac=0.5):
    """w_mem: the smallest tested width such that >= frac of the random-label runs (alpha=.6, wd=0) reach train acc .99 at it and at every wider tested width;
    bracket = (previous tested width, w_mem]."""
    r = d[(d.labels == 'random') & (d.wd == 0) & (d.p == p) & np.isclose(d.alpha, ALPHA) & (d.arch == 'mlp')]
    ws = sorted(r.w.unique())
    if not ws:
        return dict(p=p, w_mem=np.nan, bracket_lo=np.nan, widths='', n_seeds=0, status='no capacity runs')
    fr = {w: float((r[r.w == w].tfit >= 0).mean()) for w in ws}
    common = dict(widths=','.join(str(int(x)) for x in ws), n_seeds=int(r.groupby('w').size().min()), frac_fit_by_width=';'.join(f'{int(x)}:{fr[x]:.2f}' for x in ws))
    for i, w in enumerate(ws):
        if all(fr[x] >= frac for x in ws[i:]):
            return dict(p=p, w_mem=float(w), bracket_lo=float(ws[i - 1]) if i > 0 else np.nan,
                        status='bracketed' if i > 0 else 'upper bound (fits at the smallest tested width)', **common)
    return dict(p=p, w_mem=np.nan, bracket_lo=float(ws[-1]), status='lower bound (no tested width reaches 50%)', **common)


# ------------------------------------------------------------------ rules
def per_p_rule(status, w_pred_ln, diff_draws, wmin=None, wmax=None):
    """verdict of one law at one p.  status: resolved / bound_high / bound_low / none; diff_draws: draws of ln w_obs - ln w_pred (resolved only)."""
    if status == 'resolved':
        lo, hi = np.percentile(diff_draws, [5, 95])
        return ('consistent' if (lo > -MARGIN and hi < MARGIN) else 'excluded' if (lo > MARGIN or hi < -MARGIN) else 'undecided'), lo, hi
    if status == 'bound_high':
        return ('excluded (bound: w_peak > w_max)' if w_pred_ln + MARGIN < np.log(wmax) else 'not excluded (bound)'), np.nan, np.nan
    if status == 'bound_low':
        return ('excluded (bound: w_peak < w_min)' if w_pred_ln - MARGIN > np.log(wmin) else 'not excluded (bound)'), np.nan, np.nan
    return 'not scored (no resolved hump)', np.nan, np.nan


def s_rule(st_lo, st_hi, d_lo, d_hi, c_lo, c_hi, s_law, rng):
    """verdict of one law on s_new = (ln w_hi - ln w_lo) / ln(P_HI/P_LO).  st_*: status at p=43 (lo) and p=127 (hi); d_*: draws of ln w_peak (resolved slices);
    c_*: (w_min, w_max) of the slice.  Returns (verdict, s_lo, s_hi, kind): a two-sided 90% interval of s_new, or a one-sided bound."""
    L = np.log(P_HI / P_LO)
    ex = lambda cond: 'excluded (s_new bound)' if cond else 'not excluded (s_new bound)'
    if st_lo == 'resolved' and st_hi == 'resolved':
        n = min(len(d_lo), len(d_hi))
        s = (rng.choice(d_hi, n) - rng.choice(d_lo, n)) / L
        lo, hi = np.percentile(s, [5, 95])
        return ('consistent' if (lo - s_law > -S_MARGIN and hi - s_law < S_MARGIN) else 'excluded' if (lo - s_law > S_MARGIN or hi - s_law < -S_MARGIN)
                else 'undecided'), lo, hi, 'two-sided'
    if st_hi == 'resolved' and st_lo == 'bound_high':     # w_43 > max_lo  ->  s < (ln w_127 - ln max_lo)/L
        ub = np.percentile((d_hi - np.log(c_lo[1])) / L, 95); return ex(s_law - S_MARGIN > ub), np.nan, ub, 'upper bound'
    if st_hi == 'resolved' and st_lo == 'bound_low':      # w_43 < min_lo  ->  s > (ln w_127 - ln min_lo)/L
        lb = np.percentile((d_hi - np.log(c_lo[0])) / L, 5); return ex(s_law + S_MARGIN < lb), lb, np.nan, 'lower bound'
    if st_lo == 'resolved' and st_hi == 'bound_high':     # w_127 > max_hi -> s > (ln max_hi - ln w_43)/L
        lb = np.percentile((np.log(c_hi[1]) - d_lo) / L, 5); return ex(s_law + S_MARGIN < lb), lb, np.nan, 'lower bound'
    if st_lo == 'resolved' and st_hi == 'bound_low':      # w_127 < min_hi -> s < (ln min_hi - ln w_43)/L
        ub = np.percentile((np.log(c_hi[0]) - d_lo) / L, 95); return ex(s_law - S_MARGIN > ub), np.nan, ub, 'upper bound'
    if st_hi == 'bound_high' and st_lo == 'bound_low':
        lb = (np.log(c_hi[1]) - np.log(c_lo[0])) / L; return ex(s_law + S_MARGIN < lb), lb, np.nan, 'lower bound'
    if st_hi == 'bound_low' and st_lo == 'bound_high':
        ub = (np.log(c_hi[0]) - np.log(c_lo[1])) / L; return ex(s_law - S_MARGIN > ub), np.nan, ub, 'upper bound'
    return 'not scored (a slice without a resolved hump or bound)', np.nan, np.nan, 'none'


# ------------------------------------------------------------------ stage 1 (pre-registration)
def prereg(d, odir, nb=NB):
    """Existing alpha=.6 slices under the rev 13 guard; the w_mem-free laws fitted on the resolved ones; predictions for p=127 and p=43; the ln-gap of each law pair."""
    rows, draws = [], {}
    for p in (59, 97, 113):
        r, B = describe(slice_frame(d, p), p, nb, seed=p)
        rows.append(r); draws[p] = B
    pk = pd.DataFrame(rows); pk.to_csv(odir + '/n4_peaks_existing.csv', index=False)
    used = [r['p'] for r in rows if r['status'] == 'resolved']
    lw_obs = {p: np.log(pk[pk.p == p].w_peak.iloc[0]) for p in used}
    rng = np.random.default_rng(7)
    T = {p: draws_ln(draws[p]) for p in used}
    k0 = fit_laws(lw_obs, used)
    laws = list(k0)
    boot = {law: {q: [] for q in (P_HI, P_LO)} for law in laws}
    for _ in range(nb):
        k = fit_laws({p: rng.choice(T[p]) for p in used}, used)
        for law in laws:
            for q in (P_HI, P_LO):
                boot[law][q].append(law_pred(k[law], law, q))
    out = []
    for law in laws:
        for q in (P_HI, P_LO):
            pr = law_pred(k0[law], law, q); lo, hi = np.percentile(boot[law][q], [5, 95])
            out.append(dict(law=law, p=q, alpha=ALPHA, slices_used=','.join(map(str, used)), ln_kappa=k0[law], kappa=np.exp(k0[law]), w_pred=np.exp(pr),
                            w_pred_lo90=np.exp(lo), w_pred_hi90=np.exp(hi), ln_w_pred=pr, ln_lo90=lo, ln_hi90=hi,
                            fit_residual_ln_w_by_p=';'.join(f'p{p}:{lw_obs[p] - law_pred(k0[law], law, p):+.2f}' for p in used)))
    pr = pd.DataFrame(out); pr.to_csv(odir + '/n4_law_predictions.csv', index=False)
    gaps = []
    for q in (P_HI, P_LO):
        for i, a in enumerate(laws):
            for b in laws[i + 1:]:
                ga = pr[(pr.law == a) & (pr.p == q)].ln_w_pred.iloc[0] - pr[(pr.law == b) & (pr.p == q)].ln_w_pred.iloc[0]
                gaps.append(dict(p=q, pair=f'{a} - {b}', ln_gap=ga, ratio=np.exp(ga), gap_over_margin=abs(ga) / MARGIN))
    for a, b in (('H_P', 'H_K'), ('H_P', 'H_N'), ('H_N', 'H_K')):
        gaps.append(dict(p='s_new', pair=f'{a} - {b}', ln_gap=S_LAW[a] - S_LAW[b], ratio=np.nan, gap_over_margin=abs(S_LAW[a] - S_LAW[b]) / S_MARGIN))
    gp = pd.DataFrame(gaps); gp.to_csv(odir + '/n4_law_gaps.csv', index=False)
    return pk, pr, gp


def prereg_hm(d, odir, nb=NB):
    """H_M (second pre-registration commit): w_mem from the capacity bracket (capacity runs only; no N4 delay cell is read), kappa_M fitted on the resolved
    slices p=97 and 113, predictions and slope for p=127 and p=43, with the same bootstrap as the other laws.  Sensitivity: w_mem at the lower end of its bracket."""
    wm = pd.DataFrame([w_mem_of(d, p) for p in (59, 97, 113, 127, 43)]); wm.to_csv(odir + '/n4_wmem.csv', index=False)
    br = {int(r.p): r.w_mem for r in wm.itertuples() if r.status == 'bracketed'}
    lo = {int(r.p): r.bracket_lo for r in wm.itertuples() if r.status == 'bracketed'}
    rows, draws = [], {}
    for p in (97, 113):
        r, B = describe(slice_frame(d, p), p, nb, seed=p); draws[p] = draws_ln(B); rows.append(r)
    used = [97, 113]; lw_obs = {r['p']: np.log(r['w_peak']) for r in rows}
    out = []
    for lab, W in (('w_mem = upper end of bracket (primary)', br), ('w_mem = lower end of bracket (sensitivity)', lo)):
        k0 = fit_laws(lw_obs, used, W)['H_M']; rng = np.random.default_rng(9)
        bd = {q: [] for q in (P_HI, P_LO)}
        for _ in range(nb):
            k = fit_laws({p: rng.choice(draws[p]) for p in used}, used, W)['H_M']
            for q in bd: bd[q].append(law_pred(k, 'H_M', q, W))
        for q in (P_HI, P_LO):
            a, b = np.percentile(bd[q], [5, 95]); out.append(dict(variant=lab, law='H_M', p=q, w_mem_used=W[q], kappa=np.exp(k0), w_pred=np.exp(law_pred(k0, 'H_M', q, W)),
                                                                   w_pred_lo90=np.exp(a), w_pred_hi90=np.exp(b), fit_residual_ln_w_by_p=';'.join(f'p{p}:{lw_obs[p] - law_pred(k0, "H_M", p, W):+.2f}' for p in used)))
        out.append(dict(variant=lab, law='H_M slope s_new', p='127 vs 43', w_pred=np.log(W[P_HI] / W[P_LO]) / np.log(P_HI / P_LO)))
    r = pd.DataFrame(out); r.to_csv(odir + '/n4_hm_predictions.csv', index=False)
    return wm, r


# ------------------------------------------------------------------ simulated power of the rule (no N4 cell needed)
def noise_of(d):
    """seed-common and idiosyncratic SD of ln delay around the cell means, pooled over the p=97 and p=113 slices (6 seeds, a resolved hump), and the mean curvature."""
    sr, se, curv = [], [], []
    for p in (97, 113):
        Y, ws, reps = to_matrix(slice_frame(d, p))
        R = Y - np.nanmean(Y, 0)
        rep = R.mean(1)
        sr.append(rep.var(ddof=1)); se.append(((R - rep[:, None]) ** 2).sum() / (R.size - R.shape[0] - R.shape[1] + 1))
        curv.append(float(stats_of_means(np.nanmean(Y, 0), np.log(ws))[0]))
    return float(np.sqrt(np.mean(sr))), float(np.sqrt(np.mean(se))), float(np.mean(curv))


GRIDS = {P_HI: np.array([96, 128, 192, 256, 320, 384, 512, 640.]), P_LO: np.array([16, 24, 32, 48, 64, 96, 128, 192.])}


def simulate_power(d, preds, nsim=300, nb=300, seed=11, curvature=None):
    """Worlds in which one law is true (peak at its pre-registered prediction at each p; the curve a parabola in ln w with the observed curvature; the observed
    seed-common and idiosyncratic noise; 6 seeds; the N4 grids).  The whole rule (guard, bounds, per-p and s_new) is applied to each simulated world."""
    sr, se, curv_obs = noise_of(d)
    curv = curv_obs if curvature is None else curvature
    rng = np.random.default_rng(seed)
    rows = []
    for world in ('H_P', 'H_N', 'H_K'):
        for sim in range(nsim):
            cls, drw = {}, {}
            for q in (P_HI, P_LO):
                ws = GRIDS[q]; lw = np.log(ws)
                mean = 0.5 * curv * (lw - np.log(preds[(world, q)])) ** 2
                Y = mean[None, :] + rng.normal(0, sr, (6, 1)) + rng.normal(0, se, (6, len(ws)))
                cls[q], drw[q] = classify(Y, ws, nb, seed=int(rng.integers(1 << 30)))
            row = dict(world=world, sim=sim, st_127=cls[P_HI]['status'], st_43=cls[P_LO]['status'])
            for law in ('H_P', 'H_N', 'H_K'):
                for q in (P_HI, P_LO):
                    c = cls[q]; pl = np.log(preds[(law, q)])
                    row[f'p{q}_{law}'] = per_p_rule('resolved', pl, draws_ln(drw[q]) - pl)[0] if c['status'] == 'resolved' else per_p_rule(c['status'], pl, None, c['w_min'], c['w_max'])[0]
                lo_ = draws_ln(drw[P_LO]) if cls[P_LO]['status'] == 'resolved' else None
                hi_ = draws_ln(drw[P_HI]) if cls[P_HI]['status'] == 'resolved' else None
                row[f's_{law}'] = s_rule(cls[P_LO]['status'], cls[P_HI]['status'], lo_, hi_, (GRIDS[P_LO].min(), GRIDS[P_LO].max()), (GRIDS[P_HI].min(), GRIDS[P_HI].max()),
                                         S_LAW[law], rng)[0]
            rows.append(row)
    return pd.DataFrame(rows), dict(sr=sr, se=se, curvature=curv)


def summarize_power(sim, tag):
    """verdict frequencies per world, rule and law; and the two requested probabilities (literal and bound-aware) for s_new and for the per-p rule (both p)."""
    cons = lambda s: s.str.startswith('consistent')
    exc = lambda s: s.str.startswith('excluded')
    out = []
    for world, g in sim.groupby('world'):
        for rule, cols in (('s_new', lambda l: f's_{l}'), ('p127', lambda l: f'p{P_HI}_{l}'), ('p43', lambda l: f'p{P_LO}_{l}')):
            for law in ('H_P', 'H_N', 'H_K'):
                v = g[cols(law)]
                out.append(dict(tag=tag, world=world, rule=rule, law=law, p_consistent=float(cons(v).mean()), p_excluded=float(exc(v).mean()),
                                p_other=float((~cons(v) & ~exc(v)).mean())))
    key = []
    for world, a, b in (('H_P', 'H_P', 'H_K'), ('H_K', 'H_K', 'H_P'), ('H_N', 'H_N', 'H_P')):
        g = sim[sim.world == world]
        for rule in ('s_new', 'per-p (both p)'):
            if rule == 's_new':
                A_, B_ = g[f's_{a}'], g[f's_{b}']
                lit = (cons(A_) & exc(B_)).mean(); lax = (~exc(A_) & exc(B_)).mean(); only_a = (cons(A_)).mean()
            else:
                A1, A2, B1, B2 = g[f'p{P_HI}_{a}'], g[f'p{P_LO}_{a}'], g[f'p{P_HI}_{b}'], g[f'p{P_LO}_{b}']
                lit = (cons(A1) & cons(A2) & (exc(B1) | exc(B2))).mean(); lax = (~exc(A1) & ~exc(A2) & (exc(B1) | exc(B2))).mean(); only_a = (cons(A1) & cons(A2)).mean()
            key.append(dict(tag=tag, rule=rule, true_law=world, event=f'{a} consistent and {b} excluded', probability=float(lit),
                            event_bound_aware=f'{a} not excluded and {b} excluded', probability_bound_aware=float(lax), p_true_law_consistent=float(only_a)))
    return pd.DataFrame(out), pd.DataFrame(key)



# ------------------------------------------------------------------ p=43 extension (Brief rev 15/16): scoring, precedence, simulated power
GRID43_EXT = np.array([16, 24, 32, 48, 64, 96, 128, 192, 256, 320.])
LAWS3 = ('H_P', 'H_N', 'H_K')


def score_p(c, B, preds, q, laws):
    """per-p verdicts of the laws on one slice classification c (draws B): dict law -> verdict string (guard, bounds, +-0.4 margin as registered)."""
    out = {}
    for law in laws:
        pl = np.log(preds[(law, q)])
        out[law] = per_p_rule('resolved', pl, draws_ln(B) - pl)[0] if c['status'] == 'resolved' else per_p_rule(c['status'], pl, None, c['w_min'], c['w_max'])[0]
    return out


def score_s(c43, B43, c127, B127, laws, rng, s_laws=S_LAW):
    lo_ = draws_ln(B43) if c43['status'] == 'resolved' else None
    hi_ = draws_ln(B127) if c127['status'] == 'resolved' else None
    return {law: s_rule(c43['status'], c127['status'], lo_, hi_, (c43['w_min'], c43['w_max']), (c127['w_min'], c127['w_max']), s_laws[law], rng)[0] for law in laws}


def is_cons(v): return v.startswith('consistent')
def is_exc(v): return v.startswith('excluded')


def precedence(c_fr, B_fr, c_ex, B_ex, v_fr, v_ex):
    """Brief rev 16 (c): a conflict is (i) resolved vertices on both grids whose 90% intervals in ln w_peak do not overlap, or (ii) a law that one grid excludes and the other
    scores consistent (v_*: dict (rule, law) -> verdict).  A frozen bound_high with a resolved extended peak above w=192 is not a conflict.  Returns (conflict, why)."""
    why = []
    if c_fr['status'] == 'resolved' and c_ex['status'] == 'resolved':
        if c_fr['w_peak_lo90'] > c_ex['w_peak_hi90'] or c_ex['w_peak_lo90'] > c_fr['w_peak_hi90']:
            why.append('resolved vertices with non-overlapping 90% intervals')
    for k in v_fr:
        if (is_exc(v_fr[k]) and is_cons(v_ex[k])) or (is_exc(v_ex[k]) and is_cons(v_fr[k])):
            why.append(f'{k[1]} {k[0]}: {v_fr[k]} vs {v_ex[k]}')
    return bool(why), '; '.join(why)


def simulate_extended(d, preds, nsim=300, nb=300, seed=13, curvature=None, capacity_lift=False):
    """Worlds as in simulate_power, p=43 on the frozen grid and on the extended grid (the same simulated seeds: the frozen slice is the first 8 columns of the extended one),
    p=127 on its grid; the rule applied to each grid; the precedence classification applied to the pair.  capacity_lift=True (a world informed by the *frozen p=43 data, which had
    been seen*): the mean ln delay at w=16 and 24 is the observed 10.66 / 10.25 instead of the parabola (the capacity-limited regime), the parabola above."""
    sr, se, curv_obs = noise_of(d)
    curv = curv_obs if curvature is None else curvature
    rng = np.random.default_rng(seed)
    rows = []
    for world in LAWS3:
        for sim in range(nsim):
            ws127 = GRIDS[P_HI]; Y127 = 0.5 * curv * (np.log(ws127) - np.log(preds[(world, P_HI)])) ** 2 + rng.normal(0, sr, (6, 1)) + rng.normal(0, se, (6, len(ws127)))
            mean = 0.5 * curv * (np.log(GRID43_EXT) - np.log(preds[(world, P_LO)])) ** 2
            if capacity_lift:
                mean = mean.copy(); mean[0], mean[1] = 10.66, 10.25
            Y43 = mean[None, :] + rng.normal(0, sr, (6, 1)) + rng.normal(0, se, (6, len(GRID43_EXT)))
            c127, B127 = classify(Y127, ws127, nb, seed=int(rng.integers(1 << 30)))
            c_fr, B_fr = classify(Y43[:, :8], GRID43_EXT[:8], nb, seed=int(rng.integers(1 << 30)))
            c_ex, B_ex = classify(Y43, GRID43_EXT, nb, seed=int(rng.integers(1 << 30)))
            row = dict(world=world, sim=sim, st_127=c127['status'], st_43_frozen=c_fr['status'], st_43_ext=c_ex['status'])
            v_fr, v_ex = {}, {}
            c_32, B_32 = classify(Y43[:, 2:], GRID43_EXT[2:], nb, seed=int(rng.integers(1 << 30)))      # post-design secondary: widths above w_mem(43)=24 only
            row['st_43_ext32'] = c_32['status']
            pp = score_p(c_32, B_32, preds, P_LO, LAWS3); ss = score_s(c_32, B_32, c127, B127, LAWS3, rng)
            for law in LAWS3:
                row[f'ext32_p43_{law}'] = pp[law]; row[f'ext32_s_{law}'] = ss[law]
            for tag, c, B, vv in (('frozen', c_fr, B_fr, v_fr), ('ext', c_ex, B_ex, v_ex)):
                pp = score_p(c, B, preds, P_LO, LAWS3); ss = score_s(c, B, c127, B127, LAWS3, rng)
                for law in LAWS3:
                    row[f'{tag}_p43_{law}'] = pp[law]; row[f'{tag}_s_{law}'] = ss[law]; vv[('p43', law)] = pp[law]; vv[('s_new', law)] = ss[law]
            row['conflict'], row['conflict_why'] = precedence(c_fr, B_fr, c_ex, B_ex, v_fr, v_ex)
            rows.append(row)
    return pd.DataFrame(rows), dict(sr=sr, se=se, curvature=curv, capacity_lift=capacity_lift)


def summarize_extended(sim, tag):
    """per true law and rule (s_new, p43 per-p): P(extended: H_K consistent), P(extended: H_P consistent), P(frozen: H_K consistent) [= 0 by design], P(the other law consistent
    on the extended grid), P(conflict), P(no conflict and the extended grid scores the true law consistent), P(extended resolved)."""
    out = []
    for world, g in sim.groupby('world'):
        for rule, f in (('s_new', 's'), ('p43 per-p', 'p43')):
            r = dict(tag=tag, true_law=world, rule=rule, n_sim=len(g), p_ext_resolved=float((g.st_43_ext == 'resolved').mean()), p_frozen_resolved=float((g.st_43_frozen == 'resolved').mean()),
                     p_conflict=float(g.conflict.mean()))
            for law in LAWS3:
                r[f'p_ext_{law}_consistent'] = float(g[f'ext_{f}_{law}'].map(is_cons).mean()); r[f'p_ext_{law}_excluded'] = float(g[f'ext_{f}_{law}'].map(is_exc).mean())
                r[f'p_frozen_{law}_consistent'] = float(g[f'frozen_{f}_{law}'].map(is_cons).mean()); r[f'p_frozen_{law}_excluded'] = float(g[f'frozen_{f}_{law}'].map(is_exc).mean())
            r['p_ext32_resolved'] = float((g.st_43_ext32 == 'resolved').mean())
            for law in LAWS3:
                r[f'p_ext32_{law}_consistent'] = float(g[f'ext32_{f}_{law}'].map(is_cons).mean()); r[f'p_ext32_{law}_excluded'] = float(g[f'ext32_{f}_{law}'].map(is_exc).mean())
            r['p_ext_true_consistent_no_conflict'] = float((g[f'ext_{f}_{world}'].map(is_cons) & ~g.conflict).mean())
            r['p_ext_true_consistent_and_others_excluded_no_conflict'] = float((g[f'ext_{f}_{world}'].map(is_cons) & ~g.conflict &
                                                                               np.all([g[f'ext_{f}_{l}'].map(is_exc) for l in LAWS3 if l != world], axis=0)).mean())
            out.append(r)
    return pd.DataFrame(out)


def ext_full(d, odir, nb=NB):
    """p=43 on the frozen grid (16..192, registered), the extended grid (+256, 320; secondary, Brief rev 15) and, post hoc, the extended grid above w_mem (w >= 32): the same
    guard / bound / per-p / s_new rules, the laws of stage 1 (+ H_M of the second commit) and the precedence classification of Brief rev 16.  Needs n4_law_fits.csv and n4_wmem.csv
    (written by `full`); p=127 is the registered slice."""
    lf = pd.read_csv(odir + '/n4_law_fits.csv').set_index('law').ln_kappa.to_dict()
    wm = pd.read_csv(odir + '/n4_wmem.csv'); wmem = {int(r.p): r.w_mem for r in wm.itertuples() if r.status == 'bracketed'}
    laws = list(lf)
    fit_ps = [97, 113]; T = {}
    for p in fit_ps:
        r, B = describe(slice_frame(d, p), p, nb, seed=p); T[p] = draws_ln(B)
    rng = np.random.default_rng(5)

    def pred_draws(law, q, n):
        return np.array([law_pred(fit_laws({p: rng.choice(T[p]) for p in fit_ps}, fit_ps, wmem)[law], law, q, wmem) for _ in range(n)])
    s_laws = dict(S_LAW); s_laws['H_M'] = float(np.log(wmem[P_HI] / wmem[P_LO]) / np.log(P_HI / P_LO))
    c127, B127 = classify(*to_matrix(slice_frame(d, P_HI))[:2], nb, seed=P_HI)
    g_ext = slice_frame(d, P_LO, extended=True)
    variants = (('frozen (registered, headline)', g_ext[g_ext.w <= P43_FROZEN_MAX], True), ('extended (+256, 320; secondary)', g_ext, True),
                ('extended, w >= 32 (post hoc)', g_ext[g_ext.w >= 32], False))
    pk, vd, ver, cls = [], [], {}, {}
    for lab, g, bound in variants:
        Y, ws, reps = to_matrix(g, True); c, B = classify(Y, ws, nb, seed=43); cls[lab] = (c, B)
        pk.append(dict(grid=lab, p=P_LO, **{k: c.get(k) for k in ('widths', 'mean_ln_delay', 'n_per_width', 'status', 'curvature', 'curv_lo90', 'curv_hi90', 'w_peak', 'w_peak_lo90', 'w_peak_hi90',
                                                                    'slope_first_two', 'slope_last_two', 'argmax_cell_mean_w')}))
        dhi = draws_ln(B127)
        for law in laws:
            pred0 = law_pred(lf[law], law, P_LO, wmem)
            if c['status'] == 'resolved':
                dd = draws_ln(B); v, lo, hi = per_p_rule('resolved', pred0, rng.choice(dd, len(dd)) - pred_draws(law, P_LO, len(dd)))
            else:
                v, lo, hi = per_p_rule(c['status'], pred0, None, c['w_min'], c['w_max'])
            lo_ = draws_ln(B) if c['status'] == 'resolved' else None
            hi_ = dhi if c127['status'] == 'resolved' else None
            sv, slo, shi, kind = s_rule(c['status'], c127['status'], lo_, hi_, (c['w_min'], c['w_max']), (c127['w_min'], c127['w_max']), s_laws[law], rng)
            vd.append(dict(grid=lab, law=law, w_pred=np.exp(pred0), status=c['status'], w_peak=c.get('w_peak'), verdict_p43=v, ln_diff_lo90=lo, ln_diff_hi90=hi,
                           s_law=s_laws[law], verdict_s_new=sv, s_lo90=slo, s_hi90=shi, s_kind=kind))
            ver[(lab, 'p43', law)] = v; ver[(lab, 's_new', law)] = sv
    fr, ex = variants[0][0], variants[1][0]
    conflict, why = precedence(cls[fr][0], cls[fr][1], cls[ex][0], cls[ex][1], {k[1:]: v for k, v in ver.items() if k[0] == fr}, {k[1:]: v for k, v in ver.items() if k[0] == ex})
    prec = pd.DataFrame([dict(frozen_status=cls[fr][0]['status'], extended_status=cls[ex][0]['status'], conflict=conflict, why=why,
                              rule='Brief rev 16 (c): non-overlapping 90% vertex intervals on both grids, or a law excluded on one grid and consistent on the other')])
    pd.DataFrame(pk).to_csv(odir + '/n4_ext_peaks.csv', index=False); pd.DataFrame(vd).to_csv(odir + '/n4_ext_verdicts.csv', index=False); prec.to_csv(odir + '/n4_precedence.csv', index=False)
    return pd.DataFrame(pk), pd.DataFrame(vd), prec


# ------------------------------------------------------------------ full analysis
def full(d, odir, nb=NB):
    """All N4 outputs on the grids frozen at 51820e9 (the pre-registered grids for p=59/97/113 and the planned N4 cells for p=127/43); the E1-style fill-in cells
    are reported separately as exploratory and never enter the laws or verdicts."""
    rows, draws = [], {}
    for p in (59, 97, 113, 127, 43):
        base = slice_frame(d, p, False)
        for filled in (False, True):
            g = slice_frame(d, p, True) if filled else base
            if not len(g) or (filled and set(g.w) == set(base.w)):
                continue
            r, B = describe(g, p, nb, seed=p + (1000 if filled else 0))
            r['grid'] = 'exploratory (filled)' if filled else ('N4 (planned)' if p in (P_HI, P_LO) else 'frozen 51820e9')
            rows.append(r); draws[(p, r['grid'])] = B
    pk = pd.DataFrame(rows)
    pd.DataFrame([dict(p=r['p'], grid=r['grid'], w=int(w), mean_ln_delay=float(m)) for r in rows for w, m in zip(r['widths'].split(','), r['mean_ln_delay'].split(','))]
                 ).to_csv(odir + '/n4_curves.csv', index=False)
    sens = []
    for p in (59, 97, 113, 127, 43):
        g = slice_frame(d, p)
        if not len(g):
            continue
        Y, ws, reps = to_matrix(g)
        for lab, sl in (('drop lowest width', slice(1, None)), ('drop highest width', slice(None, -1))):
            if len(ws[sl]) >= 4:
                r, _ = classify(Y[:, sl], ws[sl], nb // 2, seed=p + 77)
                sens.append(dict(p=p, variant=lab, widths=r['widths'], status=r['status'], w_peak=r.get('w_peak'), w_peak_lo90=r.get('w_peak_lo90'),
                                 w_peak_hi90=r.get('w_peak_hi90'), curvature=r.get('curvature'), curv_hi90=r.get('curv_hi90')))
    pd.DataFrame(sens).to_csv(odir + '/n4_sensitivity.csv', index=False)
    # variants (only the first row of a p is the registered statistic; the others are labelled): C runs only, and w >= 32 / 48 at p=43, which drops the widths at or below
    # w_mem(43)=24 where 6/12 runs do not generalise inside 100 000 steps (post hoc).
    var = []
    for pp, lab, bound, wmin in ((P_LO, 'D runs at their lower bound (the registered statistic)', True, 0), (P_LO, 'C runs only', False, 0),
                                 (P_LO, 'C runs only, w >= 32 (post hoc: widths above w_mem=24)', False, 32), (P_LO, 'C runs only, w >= 48 (post hoc)', False, 48),
                                 (59, 'D runs at their lower bound (the registered statistic)', True, 0), (59, 'C runs only', False, 0)):
        h = slice_frame(d, pp); h = h[h.w >= wmin]
        Y, ws, reps = to_matrix(h, bound)
        r, B = classify(Y, ws, NB, seed=pp)
        var.append(dict(p=pp, variant=lab, n_D=int(h.cens.sum()), n_A=int((h.out == 'A').sum()), **{k: r.get(k) for k in ('widths', 'mean_ln_delay', 'n_per_width', 'status', 'curvature', 'curv_lo90', 'curv_hi90', 'w_peak_quad', 'w_peak',
                                                                    'w_peak_lo90', 'w_peak_hi90', 'slope_first_two', 'slope_last_two', 'argmax_cell_mean_w')}, frac_concave_draws=r.get('frac_concave_draws')))
    pd.DataFrame(var).to_csv(odir + '/n4_variants.csv', index=False)
    wm = pd.DataFrame([w_mem_of(d, p) for p in (59, 97, 113, 127, 43)]); wm.to_csv(odir + '/n4_wmem.csv', index=False)
    wmem = {int(r.p): r.w_mem for r in wm.itertuples() if r.status == 'bracketed'}
    fz = pk[pk.grid.isin(['frozen 51820e9', 'N4 (planned)'])].set_index('p')
    fit_ps = [p for p in (59, 97, 113) if fz.loc[p].status == 'resolved']
    lw_obs = {p: np.log(fz.loc[p].w_peak) for p in fit_ps}
    k0 = fit_laws(lw_obs, fit_ps, wmem)
    laws = list(k0)
    pd.DataFrame([dict(law=l, fitted_on=','.join(map(str, fit_ps)), ln_kappa=k0[l], kappa=np.exp(k0[l])) for l in laws]).to_csv(odir + '/n4_law_fits.csv', index=False)
    rng = np.random.default_rng(5)
    T = {p: draws_ln(draws[(p, 'frozen 51820e9')]) for p in fit_ps}

    def pred_draws(law, q, n):
        return np.array([law_pred(fit_laws({p: rng.choice(T[p]) for p in fit_ps}, fit_ps, wmem)[law], law, q, wmem) for _ in range(n)])
    vrows, srows = [], []
    for q in (P_HI, P_LO):
        if q not in fz.index:
            continue
        o = fz.loc[q]
        for law in laws:
            if law == 'H_M' and q not in wmem:
                vrows.append(dict(p=q, law=law, verdict='no prediction (w_mem not bracketed at this p)')); continue
            pred0 = law_pred(k0[law], law, q, wmem)
            rr = dict(p=q, law=law, w_pred=np.exp(pred0), status=o.status, widths=o.widths, w_peak=o.get('w_peak'), w_peak_lo90=o.get('w_peak_lo90'),
                      w_peak_hi90=o.get('w_peak_hi90'), w_min=o.w_min, w_max=o.w_max, margin=MARGIN)
            if o.status == 'resolved':
                dd = draws_ln(draws[(q, 'N4 (planned)')])
                v, lo, hi = per_p_rule('resolved', pred0, rng.choice(dd, len(dd)) - pred_draws(law, q, len(dd)))
                rr.update(ln_diff=float(np.log(o.w_peak) - pred0), ln_diff_lo90=lo, ln_diff_hi90=hi)
            else:
                v, lo, hi = per_p_rule(o.status, pred0, None, o.w_min, o.w_max)
            rr['verdict'] = v
            vrows.append(rr)
    if P_HI in fz.index and P_LO in fz.index:
        a, b = fz.loc[P_LO], fz.loc[P_HI]
        dlo = draws_ln(draws[(P_LO, 'N4 (planned)')]) if a.status == 'resolved' else None
        dhi = draws_ln(draws[(P_HI, 'N4 (planned)')]) if b.status == 'resolved' else None
        s_laws = dict(S_LAW)
        if P_LO in wmem and P_HI in wmem:
            s_laws['H_M'] = float(np.log(wmem[P_HI] / wmem[P_LO]) / np.log(P_HI / P_LO))
        s_obs = float((np.log(b.w_peak) - np.log(a.w_peak)) / np.log(P_HI / P_LO)) if (a.status == 'resolved' and b.status == 'resolved') else np.nan
        for law, sl in s_laws.items():
            v, lo, hi, kind = s_rule(a.status, b.status, dlo, dhi, (a.w_min, a.w_max), (b.w_min, b.w_max), sl, rng)
            srows.append(dict(law=law, s_law=sl, s_new=s_obs, s_lo90=lo, s_hi90=hi, kind=kind, verdict=v, status_p43=a.status, status_p127=b.status, margin=S_MARGIN))
    vd, sd_ = pd.DataFrame(vrows), pd.DataFrame(srows)
    # post hoc p=43 verdicts on the w >= 32 slice (all runs outcome C), by the same per-p and s_new rules; labelled, never the registered verdict
    g43 = slice_frame(d, P_LO); h32 = g43[g43.w >= 32]; Y32, ws32, _ = to_matrix(h32, False); r32, B32 = classify(Y32, ws32, NB, seed=43)
    ph = []
    if r32['status'] == 'resolved':
        dd = draws_ln(B32); dhi = draws_ln(draws[(P_HI, 'N4 (planned)')]); LL = np.log(P_HI / P_LO)
        for law in laws:
            if law == 'H_M' and P_LO not in wmem: continue
            pred0 = law_pred(k0[law], law, P_LO, wmem)
            v, lo, hi = per_p_rule('resolved', pred0, rng.choice(dd, len(dd)) - pred_draws(law, P_LO, len(dd)))
            sl = s_laws[law]; n = min(len(dd), len(dhi)); sdr = (rng.choice(dhi, n) - rng.choice(dd, n)) / LL; slo, shi = np.percentile(sdr, [5, 95])
            sv = 'consistent' if (slo - sl > -S_MARGIN and shi - sl < S_MARGIN) else 'excluded' if (slo - sl > S_MARGIN or shi - sl < -S_MARGIN) else 'undecided'
            ph.append(dict(p=P_LO, widths=r32['widths'], w_peak=r32['w_peak'], w_peak_lo90=r32['w_peak_lo90'], w_peak_hi90=r32['w_peak_hi90'], law=law, w_pred=np.exp(pred0),
                           ln_diff=float(np.log(r32['w_peak']) - pred0), ln_diff_lo90=lo, ln_diff_hi90=hi, verdict_p43=v, s_law=sl, s_post_hoc=float(np.mean(sdr)), s_lo90=slo, s_hi90=shi,
                           verdict_s_new=sv, note='POST HOC (w>=32 only); not the registered verdict'))
    pd.DataFrame(ph).to_csv(odir + '/n4_p43_posthoc_verdicts.csv', index=False)
    rat = []
    for r in pk[pk.status == 'resolved'].itertuples():
        m = wm[wm.p == r.p].iloc[0]
        if m.status == 'bracketed':
            rat.append(dict(p=r.p, grid=r.grid, w_peak=r.w_peak, w_peak_lo90=r.w_peak_lo90, w_peak_hi90=r.w_peak_hi90, w_mem=m.w_mem, w_mem_bracket_lo=m.bracket_lo,
                            ratio=r.w_peak / m.w_mem, ratio_lo=r.w_peak_lo90 / m.w_mem, ratio_hi=r.w_peak_hi90 / m.w_mem, ratio_if_wmem_at_bracket_lo=r.w_peak / m.bracket_lo))
    pk.to_csv(odir + '/n4_peaks.csv', index=False); vd.to_csv(odir + '/n4_verdicts.csv', index=False); sd_.to_csv(odir + '/n4_snew.csv', index=False)
    pd.DataFrame(rat).to_csv(odir + '/n4_wpeak_over_wmem.csv', index=False)
    return pk, vd, sd_, pd.DataFrame(rat), wm, pd.DataFrame(sens), pd.DataFrame(var)


if __name__ == '__main__':
    d = A.prep(sys.argv[1]); A.OUT = sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else 'prereg'
    os.makedirs(A.OUT, exist_ok=True)
    pd.set_option('display.width', 250, 'display.max_columns', 60)
    if mode == 'prereg':
        for x in prereg(d, A.OUT):
            print(x.T.to_string() if len(x) < 5 else x.to_string()); print()
    elif mode == 'ext':
        for x in ext_full(d, A.OUT):
            print(x.to_string()); print()
    elif mode == 'extpower':
        pr = pd.read_csv(A.OUT + '/n4_law_predictions.csv')
        preds = {(r.law, int(r.p)): r.w_pred for r in pr.itertuples()}
        sr, se, c0 = noise_of(d); sums, sims = [], []
        for tag, c, lift in (('curvature as observed (p=97/113)', None, False), ('curvature halved', 0.5 * c0, False), ('capacity-limited low widths at the observed p=43 values (informed by the frozen p=43 data, seen)', None, True)):
            sim, par = simulate_extended(d, preds, nsim=int(os.environ.get('N4_NSIM', 300)), nb=300, curvature=c, capacity_lift=lift)
            sim.insert(0, 'tag', tag); sims.append(sim); sums.append(summarize_extended(sim, f"{tag} (curvature {par['curvature']:.2f}, seed-common sd {par['sr']:.3f}, idiosyncratic sd {par['se']:.3f}, 6 seeds)"))
        pd.concat(sims).to_csv(A.OUT + '/n4_ext_power_simulation_runs.csv', index=False)
        R = pd.concat(sums); R.to_csv(A.OUT + '/n4_ext_power_simulation.csv', index=False); print(R.round(2).T.to_string())
    elif mode == 'hm':
        for x in prereg_hm(d, A.OUT):
            print(x.to_string()); print()
    elif mode == 'power':
        pr = pd.read_csv(A.OUT + '/n4_law_predictions.csv')
        preds = {(r.law, int(r.p)): r.w_pred for r in pr.itertuples()}
        keys, sums = [], []
        sr, se, c0 = noise_of(d)
        for tag, c in (('curvature as observed', None), ('curvature halved', 0.5 * c0)):
            sim, par = simulate_power(d, preds, nsim=int(os.environ.get('N4_NSIM', 300)), nb=300, curvature=c)
            sm, key = summarize_power(sim, f"{tag} (curvature {par['curvature']:.2f}, seed-common sd {par['sr']:.3f}, idiosyncratic sd {par['se']:.3f}, 6 seeds)")
            sums.append(sm); keys.append(key)
        pd.concat(keys).to_csv(A.OUT + '/n4_power_simulation.csv', index=False)
        pd.concat(sums).to_csv(A.OUT + '/n4_power_simulation_verdicts.csv', index=False)
        print(pd.concat(keys).to_string()); print(pd.concat(sums).round(2).to_string())
    else:
        for x in full(d, A.OUT):
            print(x.to_string()); print()
