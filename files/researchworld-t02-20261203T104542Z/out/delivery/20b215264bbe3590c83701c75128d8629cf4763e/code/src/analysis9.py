"""Alpha test at p=71 (idea-repo#15, Brief rev 23; design.md "Alpha test at p=71").  usage: python3 src/analysis9.py results/main_runs.csv results/analysis <mode> [nsim]
modes:
  cap    capacity brackets at p=71 for alpha = .5, .6 (N5rand71), .8 (A71cap) and the H_M range of D = ln w_mem(.8) - ln w_mem(.5); the Q17cap (wd=1, p=59) fit fractions.  Reads random-label runs only.
         writes a9_capacity.csv, a9_hm_range.csv, a9_q17_capacity.csv
  power  simulated D-statistic: false rejection / power of the interval rules, the calibration curve E[D_hat | k]; no run is read, the N5 alpha=.6 p=71 curve (n5_plateau_slices.csv) is the template.
         writes a9_calibration.csv, a9_rules.csv, a9_power_runs.csv  (a9_hm_range.csv is read for the measured-H_M world if it exists)
  final  the delay slices of the two arms (cells A71add_a0.5_*, A71add_a0.8_*), slice rule, vertex w_hat per arm (N5 classify), D_hat, k_hat (raw and calibrated), verdict per law by the registered rule,
         plateau centre c beside w_hat, the N5 alpha=.6 p=71 point; writes a9_slices.csv, a9_D.csv, a9_laws.csv
Definitions: see design.md.  Simulated experiment: for each arm, n seeds x widths of ln delay = template curve shifted along ln w by delta (linear extrapolation outside the template's widths) + iid normal noise (sd 0.131 =
the observed pooled within-width sd at p=71, alpha=.6), scored by analysis5.classify (seed-cluster bootstrap, resolved if the 90% curvature interval is below 0 and the vertex inside the slice).
D = ln w_hat(.8) - ln w_hat(.5); its interval from independent bootstrap draws of the two arms' vertices."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis2 as A
import analysis5 as B5
from analysis5 import classify, MARGIN
import analysis8 as P8
import analysis7 as C7

LA = np.log(.8 / .5)
K_LAWS = {'H_P': 0.0, 'H_sqrt': 0.5}                   # k in w_hat ~ alpha^k; H_M's own D comes from the capacity brackets
CAP_PAT = {0.5: r'A71cap_a0\.5_w\d+$', 0.6: r'N5rand71_a0\.6_w\d+$', 0.8: r'A71cap_a0\.8_w\d+$'}
DELAY_PAT = {0.5: r'A71add_a0\.5_w\d+$', 0.8: r'A71add_a0\.8_w\d+$'}
S_POOL = 0.131
WS_SIM = np.array([64, 96, 128, 160, 192, 256, 320, 384.])
N_SEEDS = 8


# ------------------------------------------------------------------ capacity
def w_mem_alpha(d, alpha, pat, p=71, frac=0.5):
    """as analysis5.w_mem_of (N4/N5 definition): smallest tested width at which >= frac of the random-label runs reach train accuracy .99, at it and at every wider tested width; bracket = (previous tested width, w_mem]."""
    r = d[d.cell.str.match(pat) & (d.labels == 'random') & (d.p == p) & np.isclose(d.alpha, alpha) & (d.arch == 'mlp')]
    ws = sorted(r.w.unique())
    if not ws: return dict(alpha=alpha, p=p, frac=frac, w_mem=np.nan, bracket_lo=np.nan, status='no capacity runs')
    fr = {w: float((r[r.w == w].tfit >= 0).mean()) for w in ws}
    c = dict(alpha=alpha, p=p, frac=frac, widths=','.join(str(int(x)) for x in ws), n_seeds=int(r.groupby('w').size().min()), frac_fit_by_width=';'.join(f'{int(x)}:{fr[x]:.2f}' for x in ws))
    for i, w in enumerate(ws):
        if all(fr[x] >= frac for x in ws[i:]):
            return dict(w_mem=float(w), bracket_lo=float(ws[i - 1]) if i > 0 else np.nan, status='bracketed' if i > 0 else 'upper bound (fits at the smallest tested width)', **c)
    return dict(w_mem=np.nan, bracket_lo=float(ws[-1]), status='lower bound (no tested width reaches the fraction)', **c)


def cap(d, odir):
    rows = [w_mem_alpha(d, a, CAP_PAT[a], frac=f) for a in (0.5, 0.6, 0.8) for f in (0.5, 1.0)]
    T = pd.DataFrame(rows); T.to_csv(f'{odir}/a9_capacity.csv', index=False)
    out = []
    for f in (0.5, 1.0):
        t5 = T[(T.alpha == .5) & (T.frac == f)].iloc[0]; t8 = T[(T.alpha == .8) & (T.frac == f)].iloc[0]
        if not (np.isfinite(t5.w_mem) and np.isfinite(t8.w_mem)): out.append(dict(frac=f, note='a bracket is missing', w5=t5.w_mem, w8=t8.w_mem)); continue
        lo5, lo8 = t5.bracket_lo, t8.bracket_lo
        out.append(dict(frac=f, w_mem_5=t5.w_mem, lo_5=lo5, w_mem_8=t8.w_mem, lo_8=lo8, D_M_upper_ends=np.log(t8.w_mem / t5.w_mem),
                        D_M_range_lo=np.log(lo8 / t5.w_mem) if np.isfinite(lo8) else np.nan, D_M_range_hi=np.log(t8.w_mem / lo5) if np.isfinite(lo5) else np.nan,
                        k_M_upper_ends=np.log(t8.w_mem / t5.w_mem) / LA, status=f'{t5.status} / {t8.status}'))
    H = pd.DataFrame(out); H.to_csv(f'{odir}/a9_hm_range.csv', index=False)
    q = d[d.cell.str.match(r'Q17cap59wd1_w\d+$')]
    if len(q):
        g = q.groupby('w').apply(lambda x: pd.Series(dict(n=len(x), n_fit=int((x.tfit >= 0).sum()), median_tfit=float(x.tfit[x.tfit >= 0].median()) if (x.tfit >= 0).any() else np.nan,
                                                           max_train_acc_last=float(x.train_acc_last.max()) if 'train_acc_last' in x else np.nan)))
        g.reset_index().to_csv(f'{odir}/a9_q17_capacity.csv', index=False)
        # wd=0 (registered E3 capacity grid) against wd=1 (Q17cap) at p=59, alpha=.6, same widths where both exist
        z = d[(d.labels == 'random') & d.exp.isin(['E3']) & (d.wd == 0) & (d.p == 59) & np.isclose(d.alpha, .6) & d.w.isin(sorted(q.w.unique()))]
        cmp = []
        for wd, x in ((0, z), (1, q)):
            for w, gg in x.groupby('w'):
                cmp.append(dict(wd=wd, w=w, n=len(gg), n_fit=int((gg.tfit >= 0).sum()), median_tfit=float(gg.tfit[gg.tfit >= 0].median()) if (gg.tfit >= 0).any() else np.nan))
        pd.DataFrame(cmp).to_csv(f'{odir}/capacity_wd_compare.csv', index=False)
    return T, H


# ------------------------------------------------------------------ simulation
def tpl(odir):
    r = pd.read_csv(f'{odir}/n5_plateau_slices.csv'); r = r[r.p == 71].iloc[0]
    return np.log([float(x) for x in r.widths.split(',')]), np.array([float(x) for x in r.mean_ln_delay.split(',')])


def curve(lwq, lw_t, m_t, delta):
    x = lwq - delta
    y = np.interp(x, lw_t, m_t)
    sl_lo = (m_t[1] - m_t[0]) / (lw_t[1] - lw_t[0]); sl_hi = (m_t[-1] - m_t[-2]) / (lw_t[-1] - lw_t[-2])
    return y + np.where(x < lw_t[0], sl_lo * (x - lw_t[0]), 0) + np.where(x > lw_t[-1], sl_hi * (x - lw_t[-1]), 0)


def sim_arm(rng, T, ws, delta, n, noise, nb):
    Y = curve(np.log(ws), *T, delta) + rng.normal(0, noise, (n, len(ws)))
    c, B = classify(Y, ws, nb, seed=int(rng.integers(1 << 30)))
    return c['status'] == 'resolved', c.get('w_peak', np.nan), B[:, 1]


def sim_world(odir, T, dlo, dhi, nsim, nb, seed, ws_lo=WS_SIM, ws_hi=WS_SIM, n=N_SEEDS, noise_lo=S_POOL, noise_hi=S_POOL):
    """nsim experiments; per experiment: resolved flags, D_hat, bootstrap quantiles of D and the bootstrap SD of D (independent draws of the two arms' vertices)."""
    rng = np.random.default_rng(seed); rows = []
    for s in range(nsim):
        rl, vl, Bl = sim_arm(rng, T, ws_lo, dlo, n, noise_lo, nb); rh, vh, Bh = sim_arm(rng, T, ws_hi, dhi, n, noise_hi, nb)
        row = dict(sim=s, resolved_lo=rl, resolved_hi=rh, both=rl and rh)
        if rl and rh:
            il = np.log(Bl[np.isfinite(Bl)]); ih = np.log(Bh[np.isfinite(Bh)]); m = min(len(il), len(ih))
            D = rng.choice(ih, m) - rng.choice(il, m); q = np.percentile(D, [2.5, 5, 95, 97.5])
            row.update(D=np.log(vh / vl), q025=q[0], q05=q[1], q95=q[2], q975=q[3], sd=D.std(ddof=1))
        rows.append(row)
    return pd.DataFrame(rows)


def rules_reject(R, DH):
    """dict rule -> boolean array (nan rows = not both resolved -> False): the interval of D excludes the law's D value DH."""
    ok = R.both.values
    out = {}
    out['perc90'] = ok & ((R.q05 > DH) | (R.q95 < DH)); out['perc95'] = ok & ((R.q025 > DH) | (R.q975 < DH))
    t = 2.145                                                    # t(.975, 14): two arms of 8 seeds
    out['t95'] = ok & (np.abs(R.D - DH) > t * R.sd)
    out['z95_infl'] = ok & (np.abs(R.D - DH) > 1.96 * np.sqrt(8 / 7) * R.sd)      # bootstrap SD of an 8-seed mean is sqrt(7/8) of the sampling SD; normal interval on the inflated SD
    return {k: np.asarray(v, bool) for k, v in out.items()}


def HM_CORNERS(h):
    """the four corners of the H_M range: w_mem(.5) in {lower end, upper end of its bracket} x w_mem(.8) in {lower end, upper end}; M_meas = both upper ends (the reported value)."""
    return {'M_meas': (h.w_mem_5, h.w_mem_8), 'M_lo': (h.w_mem_5, h.lo_8), 'M_c3': (h.lo_5, h.lo_8), 'M_hi': (h.lo_5, h.w_mem_8)}


def power(d, odir, nsim=1000, nb=300):
    T = tpl(odir); ks = [-0.5, 0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5]
    hm = f'{odir}/a9_hm_range.csv'
    worlds = {f'k={k}': (k * np.log(.5 / .6), k * np.log(.8 / .6)) for k in ks}
    if os.path.exists(hm):                                       # measured H_M worlds: shifts follow w_mem(alpha)/w_mem(.6) over the four corners of the two brackets (N5 w_mem(71, .6) = 64)
        h = pd.read_csv(hm); h = h[h.frac == .5]
        if len(h) and 'w_mem_5' in h and np.isfinite(h.iloc[0].get('w_mem_5', np.nan)):
            h = h.iloc[0]
            for nm, (a5, a8) in HM_CORNERS(h).items(): worlds[nm] = (np.log(a5 / 64.0), np.log(a8 / 64.0))
    res = {}; runs = []; cal = []
    for i, (wn, (dl, dh)) in enumerate(worlds.items()):
        R = sim_world(odir, T, dl, dh, nsim, nb, seed=900 + i); R['world'] = wn; runs.append(R); res[wn] = R
        b = R[R.both]; cal.append(dict(world=wn, delta_lo=dl, delta_hi=dh, n_sim=nsim, p_both_resolved=float(R.both.mean()), E_D_hat=b.D.mean(), sd_D_hat=b.D.std(ddof=1), mean_boot_sd=b.sd.mean(),
                                       halfwidth90=float(((b.q95 - b.q05) / 2).mean()), halfwidth95=float(((b.q975 - b.q025) / 2).mean())))
    C = pd.DataFrame(cal); C['k_world'] = [float(w[2:]) if w.startswith('k=') else np.nan for w in C.world]; C.to_csv(f'{odir}/a9_calibration.csv', index=False)
    pd.concat(runs).to_csv(f'{odir}/a9_power_runs.csv', index=False)
    E = {r.world: r.E_D_hat for r in C.itertuples()}
    laws = {'H_P': 'k=0', 'H_sqrt': 'k=0.5'}
    for nm in ('M_meas', 'M_lo', 'M_c3', 'M_hi'):
        if nm in res: laws['H_' + nm] = nm                        # H_M_meas = both upper ends (reported value); the other three are the remaining corners of the two brackets
    DHraw = {law: (float(wn[2:]) * LA if wn.startswith('k=') else worlds[wn][1] - worlds[wn][0]) for law, wn in laws.items()}
    rows = []
    for tw in laws.values():                                      # true world
        R = res[tw]
        for law, lw_ in laws.items():                             # law tested
            for scale, DH in (('raw D_H', DHraw[law]), ('calibrated D_H', E[lw_])):
                for rule, rej in rules_reject(R, DH).items():
                    rows.append(dict(true_world=tw, law_tested=law, scale=scale, D_H=DH, rule=rule, rejected=float(rej.mean()), is_true_law=laws[law] == tw, p_both_resolved=float(R.both.mean())))
    Q = pd.DataFrame(rows); Q.to_csv(f'{odir}/a9_rules.csv', index=False)
    # sensitivity: the truth departs from the design the rule was calibrated on (D_H stays the calibrated value of the primary design)
    srows = []
    sens = {'arm .5 noise x2': dict(noise_lo=2 * S_POOL), 'both arms noise x1.5': dict(noise_lo=1.5 * S_POOL, noise_hi=1.5 * S_POOL), 'arm .5 slice starts at 96': dict(ws_lo=WS_SIM[1:]), '6 seeds per arm': dict(n=6)}
    for si, (sn, kw) in enumerate(sens.items()):
        for law, wn in list(laws.items())[:3]:
            dl, dh = worlds[wn]
            R = sim_world(odir, T, dl, dh, max(nsim // 2, 100), nb, seed=950 + 10 * si + list(laws).index(law), **kw)
            for lw2, wn2 in list(laws.items())[:3]:
                DH = E[wn2]
                for rule, rej in rules_reject(R, DH).items():
                    srows.append(dict(sensitivity=sn, true_world=wn, law_tested=lw2, D_H_calibrated=DH, rule=rule, rejected=float(rej.mean()), is_true_law=lw2 == law, p_both_resolved=float(R.both.mean()), E_D_hat=float(R.D.mean())))
    pd.DataFrame(srows).to_csv(f'{odir}/a9_rules_sensitivity.csv', index=False)
    return C, Q


# ------------------------------------------------------------------ Q17rep43 (experiment-repo#17 item 4; exploratory, beside, never pooled)
REP43 = {'N4 seeds (N4add43, 6 seeds)': r'N4add43_std_w\d+$', 'N5 seeds (N5add43, 8 seeds)': r'N5add43_std_w\d+$', 'Q17 seeds (Q17rep43, 16 seeds)': r'Q17rep43_std_w\d+$'}


def rep43(d, odir, nb=4000, seed=43):
    """p=43, alpha=.6, std init, wd=1: per seed family and width (32, 48, 64): runs, outcomes, mean ln delay (outcome-D runs at their lower bound ln(budget - t_fit), so a cell with D runs gives a lower bound; analysis5.to_matrix bound=True),
    mean over outcome-C runs only, SD, and the seed-bootstrap 90% interval of the bound mean; plus the contrast of the Q17 seeds with the N5 seeds at w=32 (difference of means, 90% bootstrap)."""
    rng = np.random.default_rng(seed); rows = []; Ys = {}
    for fam, pat in REP43.items():
        g = d[d.cell.str.match(pat) & (d.labels == 'true') & (d.p == 43) & np.isclose(d.alpha, .6) & (d.s == 1.0) & (d.wd == 1.0) & d.w.isin([32, 48, 64])]
        for w, h in g.groupby('w'):
            y = h.ln_delay.where(h.has_delay & h.ln_delay.notna()).values
            ok = np.isfinite(y); c = (h.out == 'C').values
            m = np.nanmean(y) if ok.any() else np.nan
            bs = [np.nanmean(rng.choice(y[ok], ok.sum())) for _ in range(nb)] if ok.any() else [np.nan]
            Ys[(fam, w)] = y[ok]
            rows.append(dict(family=fam, w=int(w), n_runs=len(h), n_C=int(c.sum()), n_D=int((h.out == 'D').sum()), n_A_or_B=int((~h.out.isin(['C', 'D'])).sum()), mean_ln_delay_bound=m, lo90=np.percentile(bs, 5), hi90=np.percentile(bs, 95),
                             sd_ln_delay=float(np.nanstd(y, ddof=1)) if ok.sum() > 1 else np.nan, mean_ln_delay_C_only=float(h.ln_delay[c].mean()) if c.any() else np.nan, median_delay_C_only=float(np.exp(h.ln_delay[c].median())) if c.any() else np.nan))
    R = pd.DataFrame(rows)
    ct = []
    for w in (32, 48, 64):
        a = Ys.get(('Q17 seeds (Q17rep43, 16 seeds)', w)); b = Ys.get(('N5 seeds (N5add43, 8 seeds)', w)); c = Ys.get(('N4 seeds (N4add43, 6 seeds)', w))
        for nm, o in (('N5', b), ('N4', c)):
            if a is None or o is None: continue
            dd = np.array([rng.choice(a, len(a)).mean() - rng.choice(o, len(o)).mean() for _ in range(nb)])
            ct.append(dict(w=w, contrast=f'Q17 seeds - {nm} seeds', diff_of_means=a.mean() - o.mean(), lo90=np.percentile(dd, 5), hi90=np.percentile(dd, 95)))
    R.to_csv(f'{odir}/a9_q17_rep43.csv', index=False); C = pd.DataFrame(ct); C.to_csv(f'{odir}/a9_q17_rep43_contrasts.csv', index=False)
    return R, C


# ------------------------------------------------------------------ the estimators of the headline t_fit slope (paper-repo request, experiment-repo#17 reply)
def tfit_estimators(d, odir, nb=4000, seed=9):
    """slope of ln t_fit on ln w, p=59 addition, standard init, alpha=.6, wd=1, w = 32..512 (E1 cells, 10 seeds per width): Tobit (analysis2.trend, as q2b), OLS, each with the t_fit value as the observed grid point and as the
    midpoint of its evaluation interval, on the 5-step grid (E1fit) and the 20-step grid (E1); 95% Wald interval and a 95% seed-cluster bootstrap interval (resampling `rep`, shared across widths) of the OLS slope.  No t_fit is censored."""
    rng = np.random.default_rng(seed); rows = []
    for src, pref in (('E1fit (eval every 5 steps)', 'E1fit_std_w'), ('E1 (eval every 20 steps)', 'E1_std_w')):
        g = d[d.cell.str.match(pref + r'\d+$') & (d.labels == 'true')].copy(); ev = g.eval_every.iloc[0]
        for lab in ('observed grid point', 'midpoint of interval'):
            y = np.log(np.where(g.tfit > 0, g.tfit - (ev / 2 if lab.startswith('mid') else 0), g.budget)); x = np.log(g.w.values)
            g = g.assign(y=y, x=x)
            t = A.trend(g.assign(yy=y), 'ln_w', 'yy', 'cens_tfit')
            sl_ols, ic = np.polyfit(x, y, 1); res = y - np.polyval([sl_ols, ic], x); se_ols = np.sqrt(res.var(ddof=2) / ((x - x.mean()) ** 2).sum())
            reps = g.rep.unique(); bs = []
            for _ in range(nb):
                h = pd.concat([g[g.rep == k] for k in rng.choice(reps, len(reps))]); bs.append(np.polyfit(h.x, h.y, 1)[0])
            for est, sl, se, lo, hi in (('Tobit (cell-specific scale)', t['slope'], t['se'], t['slope'] - 1.96 * t['se'], t['slope'] + 1.96 * t['se']), ('OLS', sl_ols, se_ols, sl_ols - 1.96 * se_ols, sl_ols + 1.96 * se_ols)):
                rows.append(dict(source=src, tfit_value=lab, estimator=est, slope=sl, se=se, ci95_lo=lo, ci95_hi=hi, n=len(g), widths=','.join(str(int(w)) for w in sorted(g.w.unique())),
                                 ols_cluster_boot95_lo=np.percentile(bs, 2.5) if est == 'OLS' else np.nan, ols_cluster_boot95_hi=np.percentile(bs, 97.5) if est == 'OLS' else np.nan))
    R = pd.DataFrame(rows); R.to_csv(f'{odir}/tfit_slope_estimators.csv', index=False)
    return R


# ------------------------------------------------------------------ final scoring
RULE = 't95'           # the one interval rule of D_hat ('perc90' | 'perc95' | 't95'); fixed in part 2 of the registration (design.md) by the simulated false-rejection rates, before any A71add cell is launched
RULE_T = 2.145         # t(.975, 14) for 'rules t95'
K_GRID = np.array([-0.5, 0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5])   # the worlds of the calibration curve (power mode)


def arm_runs(d, alpha, p=71):
    """delay runs of one arm: cells A71add_a<alpha>_w*; outcome and ln delay as prepared by analysis2.prep; `rep` = seed index within the arm."""
    g = d[d.cell.str.match(DELAY_PAT[alpha]) & (d.labels == 'true') & (d.arch == 'mlp') & (d.p == p) & np.isclose(d.alpha, alpha) & (d.s == 1.0) & (d.wd == 1.0)].copy()
    return g


def arm_slice(g):
    """slice rule of N5: from the first width at which every run at it and at every wider tested width is outcome C (analysis7.first_all_c); Y = seeds x widths of ln delay."""
    first, okw = C7.first_all_c(g) if len(g) else (np.nan, {})
    ws = [w for w in sorted(g.w.unique()) if np.isfinite(first) and w >= first]
    info = dict(first_all_C=first, start=ws[0] if ws else np.nan, n_widths=len(ws), n_runs=len(g), n_not_C_runs_total=int((g.out != 'C').sum()),
                n_not_C_by_width=';'.join(f'{int(w)}:{int((g[g.w == w].out != "C").sum())}' for w in sorted(g.w.unique())))
    if not ws: return None, None, info
    h = g[g.w.isin(ws)]
    Y = h.pivot_table(index='rep', columns='w', values='ln_delay', aggfunc='mean').reindex(index=sorted(g.rep.unique()), columns=ws)
    return Y.values, np.array(ws, float), info


def law_preds(w6, wm):
    """predicted plateau location (width) per law and alpha: H_P const, H_sqrt ~ sqrt(alpha), H_M ~ w_mem(alpha)/w_mem(.6) (upper ends of the brackets; wm = {alpha: w_mem})."""
    return {a: {'H_P': w6, 'H_sqrt': w6 * np.sqrt(a / .6), 'H_M': w6 * wm[a] / wm[.6]} for a in (.5, .8)}


def score_arm(g, alpha, pred_lowest, nb, seed):
    """one arm: slice, floor (>= 4 widths and >= 2 below the lowest law prediction at this alpha), classify, plateau centre.  Returns (row, ln vertex draws, ln centre draws)."""
    Y, ws, info = arm_slice(g)
    row = dict(alpha=alpha, **info)
    if Y is None:
        row.update(status='not scored', why='no width from which every run generalises'); return row, None, None
    nlow = int((ws < pred_lowest).sum())
    row.update(widths=','.join(str(int(w)) for w in ws), n_below_lowest_prediction=nlow, lowest_prediction=pred_lowest, n_seeds=int(Y.shape[0]))
    if len(ws) < 4 or nlow < 2:
        row.update(status='not scored', why='slice has < 4 widths or < 2 widths below the lowest law prediction'); return row, None, None
    c, B = classify(Y, ws, nb, seed)
    row.update(status=c['status'], mean_ln_delay=c['mean_ln_delay'], n_per_width=c['n_per_width'], curvature=c.get('curvature'), curv_lo90=c.get('curv_lo90'), curv_hi90=c.get('curv_hi90'),
               w_peak=c.get('w_peak', np.nan), w_peak_lo90=c.get('w_peak_lo90', np.nan), w_peak_hi90=c.get('w_peak_hi90', np.nan), argmax_cell_mean_w=c.get('argmax_cell_mean_w'))
    pr, lc, lv, lcc = P8.slice_stats(Y, ws, seed, nb, 71, f'A71add alpha={alpha}')
    row.update({f'plateau_{k}': pr[k] for k in ('c_plateau', 'c_lo90', 'c_hi90', 'plateau_left_w', 'plateau_right_w', 'left_edge_is_slice_end', 'right_edge_is_slice_end', 'n_widths_in_plateau', 'u_pooled_se', 'c_range_lo', 'c_range_hi')})
    lvd = np.log(B[np.isfinite(B[:, 1]), 1]) if c['status'] == 'resolved' else None
    return row, lvd, lcc[np.isfinite(lcc)]


def D_stats(pt5, pt8, d5, d8, rule, rng, nd=20000):
    D = pt8 - pt5
    DD = rng.choice(d8, nd) - rng.choice(d5, nd)
    sd = float(DD.std(ddof=1)); q = np.percentile(DD, [2.5, 5, 95, 97.5])
    if rule == 'perc90': lo, hi = q[1], q[2]
    elif rule == 'perc95': lo, hi = q[0], q[3]
    elif rule == 't95': lo, hi = D - RULE_T * sd, D + RULE_T * sd
    else: raise SystemExit('RULE not set in analysis9.py: fix it in part 2 of the registration before scoring')
    return dict(D=D, sd_boot=sd, lo=float(lo), hi=float(hi), q05=q[1], q95=q[2], q025=q[0], q975=q[3])


def k_from_D(odir, D):
    """invert the calibration curve E[D_hat | k] (a9_calibration.csv, the k=... worlds) at D by linear interpolation; nan outside the curve."""
    C = pd.read_csv(f'{odir}/a9_calibration.csv'); C = C[C.world.str.startswith('k=')].sort_values('k_world')
    return float(np.interp(D, C.E_D_hat.values, C.k_world.values, left=np.nan, right=np.nan))


def final(d, odir, nb=2000):
    if RULE is None: raise SystemExit('RULE not set in analysis9.py: fix it in part 2 of the registration before scoring')
    h = pd.read_csv(f'{odir}/a9_hm_range.csv'); h = h[h.frac == .5].iloc[0]
    wm = {.5: float(h.w_mem_5), .6: 64.0, .8: float(h.w_mem_8)}
    cor = HM_CORNERS(h)
    p6 = pd.read_csv(f'{odir}/n5_plateau_slices.csv'); p6 = p6[p6.p == 71].iloc[0]
    preds = law_preds(float(p6.w_hat), wm)
    arms, dr, cr = {}, {}, {}
    for i, a in enumerate((.5, .8)):
        low = min(list(preds[a].values()) + [float(p6.w_hat) * (c5 if a == .5 else c8) / 64.0 for c5, c8 in cor.values()])    # lowest prediction incl. every corner of the H_M range
        arms[a], dr[a], cr[a] = score_arm(arm_runs(d, a), a, low, nb, seed=7100 + i)
    pd.DataFrame([arms[.5], arms[.8]]).to_csv(f'{odir}/a9_slices.csv', index=False)
    rng = np.random.default_rng(97)
    Dh = {'H_P': 0.0, 'H_sqrt': 0.5 * LA, **{'H_' + k: float(np.log(v[1] / v[0])) for k, v in cor.items()}}
    cal = pd.read_csv(f'{odir}/a9_calibration.csv'); Ecal = {'H_P': cal[np.isclose(cal.k_world, 0)].E_D_hat.iloc[0], 'H_sqrt': cal[np.isclose(cal.k_world, 0.5)].E_D_hat.iloc[0]}
    for k in cor:
        if (cal.world == k).any(): Ecal['H_' + k] = cal[cal.world == k].E_D_hat.iloc[0]
    rows = []
    for stat, pts, draws, lab in (('quadratic vertex w_hat', {a: arms[a].get('w_peak') for a in arms}, dr, 'primary'),
                                  ('plateau centre c', {a: arms[a].get('plateau_c_plateau') for a in arms}, cr, 'secondary')):
        if any(draws[a] is None for a in arms) or any(not np.isfinite(pts[a]) for a in arms):
            rows.append(dict(statistic=stat, role=lab, status='not scored: ' + '; '.join(f'alpha={a}: {arms[a]["status"]}' for a in arms if draws[a] is None))); continue
        S = D_stats(np.log(pts[.5]), np.log(pts[.8]), draws[.5], draws[.8], RULE, rng)
        r = dict(statistic=stat, role=lab, status='scored', rule=RULE, w5=pts[.5], w8=pts[.8], k_hat_raw=S['D'] / LA, k_lo_raw=S['lo'] / LA, k_hi_raw=S['hi'] / LA, **S)
        r.update(k_hat_cal=k_from_D(odir, S['D']), k_lo_cal=k_from_D(odir, S['lo']), k_hi_cal=k_from_D(odir, S['hi']))
        for law in Dh:
            r[f'{law}_D_raw'] = Dh[law]; r[f'{law}_D_cal'] = Ecal.get(law, np.nan)
            r[f'{law}_verdict'] = 'excluded' if not (S['lo'] <= Ecal.get(law, np.nan) <= S['hi']) else 'consistent'
        rows.append(r)
    pd.DataFrame(rows).to_csv(f'{odir}/a9_D.csv', index=False)
    # post hoc sensitivity (not registered, labelled so): the vertex of each arm with the lowest / the highest width of its slice dropped (as the N5 variants), D_hat per variant against the primary
    vr = []
    for a in (.5, .8):
        Y, ws, _ = arm_slice(arm_runs(d, a))
        if Y is not None: vr.append(C7.variants_of(Y, ws, 71))
    if len(vr) == 2:
        V = pd.DataFrame([dict(variant=k, w_hat_5=vr[0][k], w_hat_8=vr[1][k], D_hat=np.log(vr[1][k] / vr[0][k]), k_hat_raw=np.log(vr[1][k] / vr[0][k]) / LA) for k in vr[0]]); V.to_csv(f'{odir}/a9_variants.csv', index=False)
    # third point: alpha = .6 at p=71 (N5 cells, other seeds), not pooled
    third = pd.DataFrame([dict(alpha=a, w_hat=w, source=s) for a, w, s in ((.5, arms[.5].get('w_peak'), 'A71add'), (.6, float(p6.w_hat), 'N5add71 (n5_plateau_slices.csv)'), (.8, arms[.8].get('w_peak'), 'A71add'))])
    ok = third.w_hat.notna().all()
    third['slope_ln_w_on_ln_alpha_exploratory'] = float(np.polyfit(np.log(third.alpha), np.log(third.w_hat), 1)[0]) if ok else np.nan
    third.to_csv(f'{odir}/a9_three_alpha.csv', index=False)
    return pd.DataFrame(rows), pd.DataFrame([arms[.5], arms[.8]]), third


if __name__ == '__main__':
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    d = A.prep(sys.argv[1]); odir = sys.argv[2]; mode = sys.argv[3]
    if mode == 'cap':
        for t in cap(d, odir): print(t.round(3).to_string(index=False))
    elif mode == 'power':
        C, Q = power(d, odir, int(sys.argv[4]) if len(sys.argv) > 4 else 1000)
        print(C.round(3).to_string(index=False)); print(Q.round(3).to_string(index=False))
    elif mode == 'tfit':
        print(tfit_estimators(d, odir).round(3).to_string(index=False))
    elif mode == 'rep43':
        for t in rep43(d, odir): print(t.round(3).to_string(index=False))
    elif mode == 'final':
        for t in final(d, odir): print(t.round(3).to_string(index=False))
