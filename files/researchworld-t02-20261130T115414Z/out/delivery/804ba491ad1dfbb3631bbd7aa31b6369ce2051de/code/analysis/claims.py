"""Pre-registered contrasts and predictions on the confirmatory runs (seeds >= 100)  ->  results/summary/*.csv and the figure tables in results/
(decision rules: results/FROZEN.md and its addenda; the prediction file PREDICTIONS.md, Amendments 2-6, in the idea role's repository)

  Estimator (A5.3c)   central value of a cell = geometric mean of Delta_tau where no fitted run is censored, Kaplan-Meier median where some are (the type is fixed per cell from the
                      observed sample and reused in every bootstrap draw); both are reported.  Cell intervals are 95 % percentile bootstrap intervals over seeds (`ci_level` says so).
  Looks (A6.1, A6.6)  P5 and P3 are read at 10 seeds in the four contrast cells (std/mu-P-like, d = 64, 256) and 5 per multiplier in the lr arm (seeds <= 109), then, if undecided, at
                      20/20 (seeds <= 119) and 30/30 (seeds <= 129); every look that has data is reported and the last one is the verdict.
  P1   p1_fit         ln Delta_tau on ln(d/64), primary cell, per run, generalising widths; exponent and quadratic coefficient with bootstrap (seeds within width) intervals (A6.4).
  P1/P2 width_predictions   d = 16, 24, 32, 48, 192, 320 against the round (A2) intervals; d = 32 has the three rows of A6.3; d = 16 the wall-candidate rule (>= 3 of 5 censored at tau = 180).
  P6   p6_noise       SD of ln Delta_tau at d = 128, 256 against d = 64 (primary cell), bootstrap interval and Levene test.
  P3/P5  joint        one resample of every cell per draw: collapse fit ln Delta_tau = a - b (ln x + gamma ln(d/64)) over the d = 64 (x = m in the window) and d = 256 (x = 1, 1/2, 1/4) arms,
                      weighted 1/sigma_hat^2 per width (equal weights if P6 fails), refitted in every draw (A6.2); b per width and b64/b256 (P3 ii); R_hat = 4^-(s - b kappa), s = minus the
                      slope of ln central value on ln d over d = 64, 128, 256 of the standard primary cell; z = ln(mu-P-like ratio 256/64) - ln R_hat; unpaired verdict (A6.5), paired as sensitivity;
                      the secondary contrast d = 96 / 320 where the cells exist.
  init_scale, p4, lr_multiplier, collapse, collapse_fit, interventions, predictions   see the functions.
usage (repo root): python3 code/analysis/claims.py [--B 4000]
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
from scipy import stats as sps
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C
from analysis import c1

PRIMARY = dict(f=0.3, eta=1e-3, lam=1.0)
ARMS = {"standard": ("t1_main", "standard"), "mup": ("t1_mup", "muP"), "mup_lr": ("t1_mup_lr", "muP_lr")}
LOOKS = (109, 119, 129)                                             # seeds <= 109: 10 per contrast cell, 5 per multiplier; <= 119: 20/20; <= 129: 30/30 (A6.1)
P1_ROUND = {48: (18, 33), 192: (6.5, 12), 320: (4.5, 8.5)}          # Delta_tau, prediction file A2: the rejection line of the exploratory P1 (A5.1)
P1_FIT = {48: (20.3, 29.9), 192: (7.8, 10.6), 320: (5.2, 7.6)}      # A3.1 95 % intervals: withdrawn as a rejection line (A5.1), kept as committed text
P2_SLACK = 1.4                                                      # A6b: row 1 needs a precise cell, inside [18/1.4, 37*1.4]
P2_LAW = (18.0, 37.0)                                               # A6.3: row 1 iff the 95 % interval of the d = 32 central value meets [18, 37]; row 2 iff entirely above 37 and >= half generalise
P1_EXPONENT_BAND = (-0.85, -0.40)                                   # A5.5(1): s inside the band is the secondary P1 check
P3A_INTERVAL = (2, 6); P4_INTERVAL = (65, 80)                       # weak P3a (A3.2) and P4
LR64 = (2.0, 3.0, 4.0, 6.0); LR128 = (2.0, 4.0); LR256 = (2.0, 4.0)  # lr multiplier m: d = 64, 128 speed up (eta*m, lambda/m); d = 256 slows down (eta/m, lambda*m)
FIT64 = ((1.0, 2.0, 4.0, 6.0), (1.0, 2.0, 4.0))                     # A5.4 d = 64 points of the collapse fit, the window shrinks if the last point leaves the line (m = 3 and d = 128 are held out)
P3_COLLAPSE_BAND = (0.75, 1.33)                                     # A3.2 (iii), reported only (A4.2)
KAPPA = 1.0                                                         # mu-P-like arm: Adam step of W1, W2 x 128/d
STD_W = (64, 96, 128, 192, 256, 320); MUP_W = (64, 96, 128, 256, 320)
COMMITTED_IN = "PREDICTIONS.md Amendments 2-6 (f4c3ff17)"
CI = 0.95


def conf(R):
    return R[(R.seed_set == "confirmatory") & (R.task == "op") & R.ev_at.isna()]


def cell(R, tag, param, width=None, **kw):
    g = R[(R.tag == tag) & (R.param == param) & np.isclose(R.f, PRIMARY["f"]) & np.isclose(R.eta, kw.get("eta", PRIMARY["eta"])) & np.isclose(R.lam, kw.get("lam", PRIMARY["lam"]))]
    return g if width is None else g[g.width == width]


def lr_cell(R, width, m, slow=False):
    """Cell of the lr arm: multiplier m (eta = m*1e-3, lambda = 1/m), or for slow=True eta = 1e-3/m, lambda = m.  m = 1 is the primary cell."""
    if m == 1.0: return cell(R, "t1_main", "standard", width)
    if slow: return cell(R, "t1_lrmult", "standard", width, eta=1e-3 / m, lam=float(m))
    return cell(R, "t1_lrmult", "standard", width, eta=m * 1e-3, lam=1 / m)


def verdict(r, m):
    """FROZEN.md rule for a ratio of central values.  'equivalent' needs both the 90 % and the 95 % interval inside [1/m, m]."""
    if not np.isfinite(r["point"]): return "undecided"
    lb = r["lower_bound_a"] or r["lower_bound_b"]
    if r["lo95"] > 1 and r["point"] >= m: return "rises" + (" (lower bound)" if lb else "")
    if r["hi95"] < 1 and r["point"] <= 1 / m: return "falls"
    inside90 = r["lo90"] >= 1 / m and r["hi90"] <= m; inside95 = r["lo95"] >= 1 / m and r["hi95"] <= m
    if lb: return "undecided (lower bound)"
    if inside90 and inside95: return "equivalent"
    if inside90: return "equivalent at 90 % only"
    return "undecided"


def ci_verdict(lo, hi, m):
    """A4.1 rule for a ratio-type quantity with a 95 % interval: holds iff inside [1/m, m]; refuted iff entirely outside; otherwise undecided."""
    if not (np.isfinite(lo) and np.isfinite(hi)): return "undecided"
    if lo >= 1 / m and hi <= m: return "holds"
    if hi < 1 / m or lo > m: return "refuted"
    return "undecided"


def _pct(x, q):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    return np.percentile(x, q) if len(x) else [np.nan] * len(q)


def cell_boot(g, metric="delta_tau", B=2000, seed=0, level=CI):
    """Central value of a cell (A5.3c estimator) with a percentile bootstrap interval over seeds; the KM median and the geometric mean (where defined) are reported too."""
    v, e = C.sample(g, metric); n = len(v); n_c0 = int(g.t_fit.isna().sum())
    if n == 0: return dict(value=np.nan, estimator="none", ci_lo=np.nan, ci_hi=np.nan, n=0, n_censored=0, n_c0=n_c0, lower_bound=False, km_median=np.nan, geomean=np.nan, ci_level=level)
    val, kind, lb = C.central(v, e); rng = np.random.default_rng(seed); draws, lbs = [], 0
    for _ in range(B):
        i = rng.integers(0, n, n); x, _, l = C.central(v[i], e[i], kind); draws.append(x); lbs += l
    a = 100 * (1 - level) / 2; lo, hi = np.percentile(draws, (a, 100 - a))
    return dict(value=val, estimator=kind, ci_lo=lo, ci_hi=(np.inf if lbs / B > a / 100 else hi), n=n, n_censored=int((~e).sum()), n_c0=n_c0, lower_bound=bool(lb), km_median=C.km_median_lb(v, e)[0],
                geomean=C.central(v, e, "geomean")[0] if e.all() else np.nan, ci_level=level)


def primary_cell(R, seedmax=109):
    g = cell(conf(R), "t1_main", "standard"); return g[g.seed <= seedmax]


# ---------------------------------------------------------------- primary contrasts (descriptive ratios of the FROZEN rule)
def primary_contrasts(R, B=4000, m=None):
    m = m or C.MARGIN; rows = []; R = conf(R)
    for arm, (tag, param) in ARMS.items():
        g = cell(R, tag, param)
        if not len(g): continue
        for seedmax in LOOKS:
            gs = g[g.seed <= seedmax]
            if seedmax > 109 and not ((g.seed > seedmax - 10) & (g.seed <= seedmax)).any(): continue
            a, b = gs[gs.width == 256], gs[gs.width == 64]
            if not len(a) or not len(b): continue
            r = C.ratio_boot(a, b, "delta_tau", B=B, estimator="auto")
            rows.append(dict(arm=arm, contrast="256_over_64", seeds=f"seeds <= {seedmax}", n_256=len(a), n_64=len(b), margin_m=m, **r, verdict=verdict(r, m),
                             class_counts_256=" ".join(f"{k}:{v}" for k, v in sorted(a.regime_class.value_counts().items())),
                             class_counts_64=" ".join(f"{k}:{v}" for k, v in sorted(b.regime_class.value_counts().items()))))
        gs = g[g.seed <= 109]; gw = c1.generalising_widths(gs)
        if len(gw) >= 2:
            r = C.ratio_boot(gs[gs.width == gw[-1]], gs[gs.width == gw[0]], "delta_tau", B=B, estimator="auto")
            rows.append(dict(arm=arm, contrast=f"largest_over_smallest_generalising ({gw[-1]}/{gw[0]})", seeds="seeds <= 109", n_256=int((gs.width == gw[-1]).sum()),
                             n_64=int((gs.width == gw[0]).sum()), margin_m=m, **r, verdict=verdict(r, m)))
        if arm in ("standard", "mup"):          # secondary pre-registered contrast d = 96 / 320 (A5.3f): no extra runs for the standard arm; the mu-P-like cells exist only if they were queued
            gs = g[g.seed <= 109]; a, b = gs[gs.width == 320], gs[gs.width == 96]
            if len(a) and len(b):
                r = C.ratio_boot(a, b, "delta_tau", B=B, estimator="auto")
                rows.append(dict(arm=arm, contrast="320_over_96 (secondary)", seeds="seeds <= 109", n_256=len(a), n_64=len(b), margin_m=m, **r, verdict=verdict(r, m)))
    return pd.DataFrame(rows)


def primary_slopes(R, B=1000):
    rows = []; R = conf(R)
    for arm, (tag, param) in ARMS.items():
        g = cell(R, tag, param); g = g[g.seed <= 109]
        if not len(g): continue
        s = c1.slopes(g.assign(), B)
        for _, r in s.iterrows():
            band = np.log(C.MARGIN) / np.log(4)
            rows.append(dict(arm=arm, n_widths=r.n_widths, d_min=r.d_min, d_max=r.d_max, slope=r.slope_lndtau_vs_lnwidth, ci90_lo=r.ci90_lo, ci90_hi=r.ci90_hi, band=band, ci_level=0.90,
                             verdict="equivalent (90 %)" if r.ci90_lo >= -band and r.ci90_hi <= band else ("falls" if r.ci90_hi < 0 else ("rises" if r.ci90_lo > 0 else "undecided"))))
    return pd.DataFrame(rows)


def primary_cells(R, B=2000):
    """One central value per cell of the primary arms (standard d = 16..320, mu-P-like d = 64..320): the A5.3c estimator (geometric mean if no run is censored, else the KM median; `estimator` says
    which) with a 95 % percentile bootstrap interval over seeds, for Delta_tau and for Delta in steps.  seeds = 'seeds <= 109' is the 10-seed look (5 for d = 16); 'seeds <= 119' repeats the cells
    that have a second block of seeds (the P5 look).  A run that fitted and did not generalise by the cap is right-censored at the cap; runs that never fitted are not in n (n_c0)."""
    rows = []; R = conf(R)
    for arm in ("standard", "mup"):
        tag, param = ARMS[arm]
        for seedmax in (109, 119):
            g = cell(R, tag, param); g = g[g.seed <= seedmax]
            for d in sorted(g.width.unique()):
                gd = g[g.width == d]
                if seedmax == 119 and not (gd.seed > 109).any(): continue
                for metric in ("delta_tau", "delta_steps"):
                    r = cell_boot(gd, metric, B); t = gd.t_cap.max()
                    rows.append(dict(arm=arm, width=int(d), seeds=f"seeds <= {seedmax}", metric=metric, value=r["value"], estimator=r["estimator"], ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], ci_level=CI,
                                     n=r["n"], n_censored=r["n_censored"], n_c0=r["n_c0"], lower_bound=r["lower_bound"], tau_cap=float(gd.tau_cap.max()), t_cap_steps=float(t) if np.isfinite(t) else np.nan,
                                     km_median=r["km_median"], geomean=r["geomean"]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P1 (A3.1, A5.5, A6.4) and P2 (A6.3)
P1_WINDOWS = (("verdict (A9.1)", 24), ("sensitivity (A9.2)", 16), ("sensitivity (A9.2)", 32), ("sensitivity (A9.2)", 48))   # lower end of the width window; every window ends at d = 320


def _p1_verdict(curved, lo95, hi95):
    in_band = lo95 >= P1_EXPONENT_BAND[0] and hi95 <= P1_EXPONENT_BAND[1]
    return in_band, ("rejected: curvature (single power law)" if curved else ("holds: no curvature; exponent interval inside the band" if in_band else "holds: no curvature; exponent interval extends outside the band (secondary check)"))


def _poly(x, y, quad):
    X = np.vander(x, 3 if quad else 2, increasing=True); beta, *_ = np.linalg.lstsq(X, y, rcond=None); res = y - X @ beta
    return beta, np.sqrt(np.diag(np.linalg.inv(X.T @ X) * (res @ res / max(len(y) - X.shape[1], 1))))


def p1_fit(R, B=2000, seed=0):
    """Exponent and curvature of ln Delta_tau against ln(d/64), primary cell (seeds <= 109).  Per run, over the runs that generalised by the cap (censored runs are not in this regression; counted).
    Both intervals are bootstrap intervals over seeds within width (A6.4); curvature is 'significant' if |c| > 2 bootstrap SD.  One row per width window: the verdict row is d = 24..320 (A9.1);
    16..320, 32..320 and 48..320 are sensitivity rows (A9.2).  fit = 'per run' above; 'per width, censoring-aware' (A9.3, sensitivity only) fits the same two models to the ln of the central
    value of each width (geometric mean if no seed is censored, else the KM median: the A5.3c estimator), widths with equal weight, bootstrap over seeds within width."""
    g = primary_cell(R); gw = c1.generalising_widths(g); g = g[g.width.isin(gw)]; rows = []
    for role, wmin in P1_WINDOWS:
        gg = g[g.width >= wmin]; obs = gg[gg.t_gen.notna() & gg.t_fit.notna()]
        if gg.width.nunique() < 3 or obs.width.nunique() < 3: continue
        byw = {w: np.log(np.maximum(obs[obs.width == w].delta_tau.values, 1e-3)) for w in sorted(obs.width.unique())}
        ng = {int(w): (int((x.t_gen.notna() & x.t_fit.notna()).sum()), int(len(x))) for w, x in gg.groupby("width")}

        def fit(draw, quad):
            x = np.concatenate([np.full(len(v), np.log(w / 64.0)) for w, v in draw.items()]); y = np.concatenate(list(draw.values()))
            return _poly(x, y, quad)
        (b1, se1), (b2, se2) = fit(byw, False), fit(byw, True)
        rng = np.random.default_rng(seed); e1, e2 = [], []
        for _ in range(B):
            d = {w: rng.choice(v, len(v)) for w, v in byw.items()}; e1.append(fit(d, False)[0][1]); e2.append(fit(d, True)[0][2])
        lo95, hi95 = _pct(e1, [2.5, 97.5]); c = b2[2]; csd = float(np.nanstd(e2)); clo, chi = _pct(e2, [2.5, 97.5])
        curved = abs(c) > 2 * csd; in_band, v = _p1_verdict(curved, lo95, hi95)
        rows.append(dict(test="P1", role=role, fit="per run", widths=" ".join(map(str, sorted(byw))), d_min=min(byw), n_runs=len(obs), n_censored_not_used=int(gg.t_gen.isna().sum()),
                         n_generalised_by_cap_per_width=json.dumps(ng), exponent=b1[1], exponent_ci95_lo=lo95, exponent_ci95_hi=hi95, intercept_dtau_d64=float(np.exp(b1[0])), quad_coef=c, quad_boot_sd=csd,
                         quad_ci95_lo=clo, quad_ci95_hi=chi, quad_ols_se=se2[2], curvature_significant=bool(curved), exponent_in_band=bool(in_band), band_lo=P1_EXPONENT_BAND[0], band_hi=P1_EXPONENT_BAND[1],
                         verdict=v, ci_level=CI, committed_in=COMMITTED_IN))
        # censoring-aware sensitivity on the same window: central value per width (A5.3c estimator), every fitted run of the width in the bootstrap
        samp = {int(w): C.sample(x, "delta_tau") for w, x in gg.groupby("width")}; kinds = {w: C.central(*s_)[1] for w, s_ in samp.items()}; ws = sorted(samp)
        x = np.log(np.array(ws) / 64.0)

        def cfit(draw, quad):
            y = np.log([C.central(samp[w][0][draw[w]], samp[w][1][draw[w]], kinds[w])[0] for w in ws]); return _poly(x, y, quad), y
        full = {w: np.arange(len(samp[w][0])) for w in ws}; ((cb1, _), y0), ((cb2, cse2), _) = cfit(full, False), cfit(full, True)
        rng = np.random.default_rng(seed); e1, e2 = [], []
        for _ in range(B):
            d = {w: rng.integers(0, len(samp[w][0]), len(samp[w][0])) for w in ws}; e1.append(cfit(d, False)[0][0][1]); e2.append(cfit(d, True)[0][0][2])
        lo95, hi95 = _pct(e1, [2.5, 97.5]); c = cb2[2]; csd = float(np.nanstd(e2)); clo, chi = _pct(e2, [2.5, 97.5])
        curved = abs(c) > 2 * csd; in_band, v = _p1_verdict(curved, lo95, hi95)
        rows.append(dict(test="P1", role="sensitivity (A9.3)", fit="per width, censoring-aware", widths=" ".join(map(str, ws)), d_min=ws[0], n_runs=int(sum(len(samp[w][0]) for w in ws)),
                         n_censored_not_used=0, n_generalised_by_cap_per_width=json.dumps(ng), exponent=cb1[1], exponent_ci95_lo=lo95, exponent_ci95_hi=hi95, intercept_dtau_d64=float(np.exp(cb1[0])),
                         quad_coef=c, quad_boot_sd=csd, quad_ci95_lo=clo, quad_ci95_hi=chi, quad_ols_se=cse2[2], curvature_significant=bool(curved), exponent_in_band=bool(in_band),
                         band_lo=P1_EXPONENT_BAND[0], band_hi=P1_EXPONENT_BAND[1], verdict=v, ci_level=CI, committed_in=COMMITTED_IN))
    return pd.DataFrame(rows)


def p2_row(r, n_gen_frac, curved):
    """A6b rows for d = 32 (10 seeds, tau cap 90).  r: cell_boot result.  Row 1 needs a precise cell: the 95% interval meets [18, 37] and lies inside [18/1.4, 37*1.4]."""
    lo, hi = P2_LAW; pl, ph = lo / P2_SLACK, hi * P2_SLACK
    if n_gen_frac < 0.5: return "row 3: capacity wall (fewer than half of the seeds generalise by tau = 90)"
    if r["ci_hi"] < lo: return "row 0: faster than the law (95%% interval below %g); a deviation opposite to curvature, not a P2 outcome" % lo
    if r["ci_lo"] > hi: row = "row 2: curvature (95%% interval above %g, at least half generalise)" % hi; disagree = curved is False
    elif r["ci_lo"] >= pl and r["ci_hi"] <= ph and r["ci_hi"] >= lo and r["ci_lo"] <= hi: row = "row 1: law holds (95%% interval meets [%g, %g] and lies inside [%.1f, %.0f])" % (lo, hi, pl, ph); disagree = curved is True
    else: return "undecided between rows 1 and 2 (95%% interval meets [%g, %g] but is not inside [%.1f, %.0f]: imprecise cell)" % (lo, hi, pl, ph)
    return row + ("; P1 curvature test disagrees: undecided between rows 1 and 2" if disagree else "")


def p1_p2(R, B=2000, p1=None):
    rows = []; R = conf(R); R = R[R.seed <= 109]
    curved = None if p1 is None or not len(p1) else bool(p1.curvature_significant.iloc[0])
    for d in (16, 24, 32, 48, 192, 320):
        g = cell(R, "t1_main", "standard", d)
        if not len(g): continue
        r = cell_boot(g, "delta_tau", B); tau_cap = float(g.tau_cap.max()); nfit = int(g.t_fit.notna().sum())
        base = dict(width=d, central=r["value"], estimator=r["estimator"], ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], ci_level=CI, km_median=r["km_median"], geomean=r["geomean"], n=r["n"], n_censored=r["n_censored"],
                    n_c0=r["n_c0"], lower_bound=r["lower_bound"], tau_cap=tau_cap, committed_in=COMMITTED_IN)
        if d == 32:
            rows.append(dict(test="P2", interval_lo=P2_LAW[0], interval_hi=P2_LAW[1], round_lo=np.nan, round_hi=np.nan, **base, verdict=p2_row(r, 1 - r["n_censored"] / max(nfit, 1), curved)))
        elif d in P1_ROUND:
            rl, rh = P1_ROUND[d]; fl, fh = P1_FIT[d]
            if r["lower_bound"]: v = "rejected: censored, lower bound above the round interval" if r["value"] > rh else "undecided: censored"
            elif rl <= r["value"] <= rh: v = "holds (inside the round interval)" + ("; inside the A3.1 text interval" if fl <= r["value"] <= fh else "; outside the withdrawn A3.1 interval")
            else: v = "rejected: outside the round interval"
            rows.append(dict(test="P1", interval_lo=fl, interval_hi=fh, round_lo=rl, round_hi=rh, **base, verdict=v))
        else:       # d = 16, 24: reported; d = 16 wall candidate needs >= 3 of 5 seeds censored at tau = 180 (A5.5 2)
            if d == 16: v = "wall candidate (>= 3 of %d censored at tau = %g)" % (nfit, tau_cap) if r["n_censored"] >= 3 else "not a wall candidate (%d of %d censored at tau = %g)" % (r["n_censored"], nfit, tau_cap)
            else: v = "no pre-registered test (reported)"
            rows.append(dict(test="P2_extra", interval_lo=np.nan, interval_hi=np.nan, round_lo=np.nan, round_hi=np.nan, **base, verdict=v))
    return pd.DataFrame(rows)


def p6_noise(R, B=2000, seedmax=109, seed=0):
    """A5.2: SD of ln Delta_tau of the generalised runs of the primary cell at each width; P6 holds iff the SD at d = 128 and at d = 256 is each at most half of that at d = 64.  A8.1: the allocation of the extension (`alloc_d64_only`) uses d = 256 alone."""
    g = primary_cell(R, seedmax); ln = {w: np.log(np.maximum(g[(g.width == w) & g.t_gen.notna() & g.t_fit.notna()].delta_tau.values, 1e-3)) for w in sorted(g.width.unique())}
    if 64 not in ln or len(ln[64]) < 3: return pd.DataFrame()
    rng = np.random.default_rng(seed); sd = lambda v: np.std(v, ddof=1) if len(v) > 1 else np.nan; rows = []
    for w, v in ln.items():
        if len(v) < 3: continue
        with np.errstate(divide="ignore", invalid="ignore"): bs = [sd(rng.choice(v, len(v))) / sd(rng.choice(ln[64], len(ln[64]))) for _ in range(B)] if w != 64 else []
        bs = [b for b in bs if np.isfinite(b)]   # resamples whose d = 64 SD is zero (identical draws) have no ratio
        lo, hi = _pct(bs, [2.5, 97.5]) if bs else (np.nan, np.nan)
        rows.append(dict(width=w, n=len(v), sd_ln_delta_tau=sd(v), ratio_to_d64=sd(v) / sd(ln[64]), ratio_ci95_lo=lo, ratio_ci95_hi=hi, levene_p_vs_d64=(sps.levene(v, ln[64], center="median").pvalue if w != 64 else np.nan),
                         seeds=f"seeds <= {seedmax}", ci_level=CI, **({"P6_holds": bool(all(sd(ln[x]) / sd(ln[64]) <= 0.5 for x in (128, 256) if x in ln and len(ln[x]) > 2) and all(x in ln and len(ln[x]) > 2 for x in (128, 256))),
                                                                                 "alloc_d64_only": bool(256 in ln and len(ln[256]) > 2 and sd(ln[256]) / sd(ln[64]) <= 0.5)} if w == 64 else {})))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- P3 (A5.4, A6.2) and P5 (A4.1, A6): one joint bootstrap per look
def build_cells(R, seedmax):
    """Samples of every cell of the joint analysis: key -> dict(v, e (Delta_tau durations and events), seed, d, x (eta multiplier relative to the primary cell), kind (estimator))."""
    R = conf(R); R = R[R.seed <= seedmax]; cells = {}

    def add(key, g, d, x):
        v, e = C.sample(g, "delta_tau")
        if len(v): cells[key] = dict(v=v, e=e, seed=g[g.t_fit.notna()].seed.values, d=d, x=x, kind=C.central(v, e)[1])
    for w in STD_W: add(f"std{w}", cell(R, "t1_main", "standard", w), w, 1.0)
    for w in MUP_W: add(f"mup{w}", cell(R, "t1_mup", "muP", w), w, 1.0)
    for m in LR64: add(f"lr64_{m:g}", lr_cell(R, 64, m), 64, m)
    for m in LR128: add(f"lr128_{m:g}", lr_cell(R, 128, m), 128, m)
    for m in LR256: add(f"lr256_{m:g}", lr_cell(R, 256, m, slow=True), 256, 1 / m)
    return cells


def lnc(c, idx):
    return np.log(C.central(c["v"][idx], c["e"][idx], c["kind"])[0])


def wls(X, y, w):
    sw = np.sqrt(w); beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None); return beta


class Joint:
    """The statistics of one look; `fixed` (window, weights) is chosen from the observed sample, then every statistic is recomputed on each resample."""

    def __init__(self, R, seedmax):
        self.seedmax = seedmax; self.cells = build_cells(R, seedmax); K = self.cells; full = {k: np.arange(len(c["v"])) for k, c in K.items()}; self.full = full
        g = primary_cell(R, seedmax); sig = {}
        for w in (64, 128, 256):
            v = np.log(np.maximum(g[(g.width == w) & g.t_gen.notna() & g.t_fit.notna()].delta_tau.values, 1e-3)); sig[w] = np.std(v, ddof=1) if len(v) > 2 else np.nan
        self.p6 = bool(all(np.isfinite(sig[w]) for w in (64, 128, 256)) and sig[128] / sig[64] <= 0.5 and sig[256] / sig[64] <= 0.5); self.sig = sig
        self.alloc_d64_only = bool(all(np.isfinite(sig[w]) for w in (64, 256)) and sig[256] / sig[64] <= 0.5)       # A8.1: the extension is allocated by sigma_256 <= sigma_64 / 2 alone
        self.weight = {k: len(c["v"]) / (sig[c["d"]] ** 2 if self.p6 and c["d"] in sig else 1.0) for k, c in K.items()}
        rng = np.random.default_rng(1); pre = [{k: rng.integers(0, len(f), len(f)) for k, f in full.items()} for _ in range(300)]
        se = {k: np.std([lnc(K[k], ix[k]) for ix in pre]) for k in K}
        self.window, self.linear_within_noise = None, None
        for cand in FIT64:
            keys = [("std64" if m == 1.0 else f"lr64_{m:g}") for m in cand if ("std64" if m == 1.0 else f"lr64_{m:g}") in K]
            if len(keys) < 3: continue
            x = np.log([K[k]["x"] for k in keys]); y = np.array([lnc(K[k], full[k]) for k in keys]); w = np.array([self.weight[k] for k in keys])
            sl, ic = np.polyfit(x, y, 1, w=np.sqrt(w)); ok = bool(np.all(np.abs(y - (ic + sl * x)) <= 2 * np.array([se[k] for k in keys])))
            self.window, self.linear_within_noise = [m for m in cand if (("std64" if m == 1.0 else f"lr64_{m:g}") in K)], ok
            if ok: break
        self.fitkeys = [("std64" if m == 1.0 else f"lr64_{m:g}") for m in (self.window or [])] + [k for k in ("std256", "lr256_2", "lr256_4") if k in K]

    def fit(self, y):
        """Weighted collapse fit over the fit cells: ln Delta_tau = a - b ln x - c ln(d/64), gamma = c / b.  Returns (a, b, gamma) or NaNs."""
        ks = [k for k in self.fitkeys if k in y]
        if len(ks) < 4 or not any(self.cells[k]["d"] == 256 for k in ks) or not any(self.cells[k]["d"] == 64 for k in ks): return np.nan, np.nan, np.nan, np.nan
        X = np.array([[1.0, -np.log(self.cells[k]["x"]), -np.log(self.cells[k]["d"] / 64.0)] for k in ks]); beta = wls(X, np.array([y[k] for k in ks]), np.array([self.weight[k] for k in ks]))
        return beta[0], beta[1], (beta[2] / beta[1] if beta[1] != 0 else np.nan), beta[2]

    def line(self, y, keys):
        """Weighted straight line ln Delta_tau on ln x within one width: (b, intercept) with b = minus the slope."""
        keys = [k for k in keys if k in y]
        if len(keys) < 3: return np.nan, np.nan
        x = np.log([self.cells[k]["x"] for k in keys]); sl, ic = np.polyfit(x, [y[k] for k in keys], 1, w=np.sqrt([self.weight[k] for k in keys])); return -sl, ic

    def stats(self, ix):
        K = self.cells; y = {k: lnc(K[k], ix[k]) for k in K if k in ix}; o = {}
        sw = [w for w in (64, 128, 256) if f"std{w}" in y]
        if len(sw) == 3: o["s"] = -np.polyfit(np.log(sw), [y[f"std{w}"] for w in sw], 1)[0]
        a, b, gam, c = self.fit(y); o.update(a=a, b=b, gamma=gam)
        b64, a64 = self.line(y, [k for k in self.fitkeys if self.cells[k]["d"] == 64]); b256, _ = self.line(y, ["std256", "lr256_2", "lr256_4"]); b128, _ = self.line(y, ["std128", "lr128_2", "lr128_4"])
        o.update(b64=b64, b128=b128, b256=b256, b64_over_b256=b64 / b256, b64_over_b128=b64 / b128)
        if np.isfinite(b64) and "std128" in y and "std256" in y:
            lm = {d: (a64 - y[f"std{d}"]) / b64 for d in (128, 256)}; o["m128"], o["m256"] = np.exp(lm[128]), np.exp(lm[256]); o["collapse_m256_over_m128sq"] = np.exp(lm[256] - 2 * lm[128])
        if "mup64" in y and "mup256" in y and "s" in o and np.isfinite(b):
            o["mup_ratio"] = np.exp(y["mup256"] - y["mup64"]); o["Rhat"] = 4.0 ** (-(o["s"] - b * KAPPA)); o["z"] = np.log(o["mup_ratio"]) - np.log(o["Rhat"]); o["exp_z"] = np.exp(o["z"])
            o["Rhat_d128"] = 2.0 ** (-(o["s"] - b * KAPPA)); o["Rhat_b0"] = 4.0 ** (-o["s"])
            if np.isfinite(b64): o["Rhat_b64only"] = 4.0 ** (-(o["s"] - b64 * KAPPA)); o["exp_z_b64only"] = o["mup_ratio"] / o["Rhat_b64only"]
            if "mup96" in y and "mup320" in y: o["mup_ratio_secondary"] = np.exp(y["mup320"] - y["mup96"]); o["exp_z_secondary"] = o["mup_ratio_secondary"] / (320 / 96.0) ** (-(o["s"] - b * KAPPA))
        if "std64" in y and "std256" in y: o["std_ratio"] = np.exp(y["std256"] - y["std64"])
        if "std96" in y and "std320" in y: o["std_ratio_secondary"] = np.exp(y["std320"] - y["std96"])
        return o

    def draws(self, B, seed=0, paired=False):
        K = self.cells; rng = np.random.default_rng(seed + (7 if paired else 0)); out = []
        union = np.array(sorted({int(s) for c in K.values() for s in c["seed"]}))
        for _ in range(B):
            if paired:
                dr = rng.choice(union, len(union)); ix = {}
                for k, c in K.items():
                    pos = np.concatenate([np.where(c["seed"] == s)[0] for s in dr]) if len(dr) else np.array([], int)
                    ix[k] = pos.astype(int) if len(pos) else rng.integers(0, len(c["v"]), len(c["v"]))
            else: ix = {k: rng.integers(0, len(f), len(f)) for k, f in self.full.items()}
            out.append(self.stats(ix))
        return out


def present_looks(R):
    cs = conf(R); out = []
    for sm in LOOKS:
        if sm == 109 and ((cs.seed <= 109).any()): out.append(sm)
        elif sm > 109 and ((cs.seed > sm - 10) & (cs.seed <= sm)).any(): out.append(sm)
    return out


def p3_p5(R, B=4000):
    rows, dec = [], []; m = C.MARGIN
    for sm in present_looks(R):
        J = Joint(R, sm); point = J.stats(J.full); draws = J.draws(B); pdr = J.draws(max(B // 2, 200), paired=True); lab = f"seeds <= {sm}"
        for k, v in point.items():
            xs = [d.get(k, np.nan) for d in draws]; lo95, hi95 = _pct(xs, [2.5, 97.5]); lo90, hi90 = _pct(xs, [5, 95])
            rows.append(dict(seeds=lab, quantity=k, value=v, ci90_lo=lo90, ci90_hi=hi90, ci95_lo=lo95, ci95_hi=hi95, frac_defined=float(np.mean(np.isfinite(xs)))))
        q = {r["quantity"]: r for r in rows if r["seeds"] == lab}
        d = dict(seeds=lab, margin_m=m, kappa=KAPPA, ci_level=CI, bootstrap="unpaired (A6.5); paired reported as sensitivity", committed_in=COMMITTED_IN, P6_holds=J.p6, alloc_sigma256_le_half_sigma64=J.alloc_d64_only,
                 weights=("1/sigma_hat^2 per width" if J.p6 else "equal per width"), fit_window_d64=json.dumps(J.window), linear_within_noise=J.linear_within_noise,
                 cells_n=json.dumps({k: len(f) for k, f in J.full.items()}), estimators=json.dumps({k: c["kind"] for k, c in J.cells.items() if k.startswith(("std", "mup"))}))
        if "exp_z" in q:
            e = q["exp_z"]; pz = _pct([x.get("exp_z", np.nan) for x in pdr], [2.5, 97.5]); sec = q.get("exp_z_secondary")
            d.update(P5_exp_z=e["value"], P5_ci95_lo=e["ci95_lo"], P5_ci95_hi=e["ci95_hi"], P5_verdict=ci_verdict(e["ci95_lo"], e["ci95_hi"], m), P5_paired_ci95_lo=pz[0], P5_paired_ci95_hi=pz[1],
                     P5_paired_verdict=ci_verdict(pz[0], pz[1], m), observed_mup_ratio=q["mup_ratio"]["value"], Rhat=q["Rhat"]["value"], Rhat_ci95_lo=q["Rhat"]["ci95_lo"], Rhat_ci95_hi=q["Rhat"]["ci95_hi"],
                     no_width_effect_claim_allowed=bool(ci_verdict(e["ci95_lo"], e["ci95_hi"], m) == "holds" and q["Rhat"]["ci95_lo"] >= 1 / m and q["Rhat"]["ci95_hi"] <= m))
            if d["P5_verdict"] == "undecided":        # A7.1: the extension that the rule would launch next (the verdict itself is the last look reached)
                d["next_extension"] = ("d=64 cells and d=64 lr points only (ext*_d64; d=256 stays at 10 / 5 seeds)" if J.alloc_d64_only else "all four cells and the lr arm, in the order ext*_d64, ext*_d256, ext*_d256lr (A8.4)")
                d["verdict_text"] = "undecided at the look reached (A8.4); seeds per cell in cells_n; the interim interval is descriptive unless the block is complete"
            if "exp_z_b64only" in q: d.update(P5_b64only_exp_z=q["exp_z_b64only"]["value"], P5_b64only_ci95_lo=q["exp_z_b64only"]["ci95_lo"], P5_b64only_ci95_hi=q["exp_z_b64only"]["ci95_hi"])
            if sec: d.update(P5_secondary_96_320_exp_z=sec["value"], P5_secondary_ci95_lo=sec["ci95_lo"], P5_secondary_ci95_hi=sec["ci95_hi"], P5_secondary_verdict=ci_verdict(sec["ci95_lo"], sec["ci95_hi"], m))
        if "b64_over_b256" in q and np.isfinite(q["b64_over_b256"]["value"]):
            e = q["b64_over_b256"]; d.update(P3_ii_b64_over_b256=e["value"], P3_ii_ci95_lo=e["ci95_lo"], P3_ii_ci95_hi=e["ci95_hi"], P3_ii_verdict=ci_verdict(e["ci95_lo"], e["ci95_hi"], m))
        if "b64_over_b128" in q and np.isfinite(q["b64_over_b128"]["value"]):
            e = q["b64_over_b128"]; d.update(P3_b64_over_b128=e["value"], P3_b64_over_b128_ci95_lo=e["ci95_lo"], P3_b64_over_b128_ci95_hi=e["ci95_hi"], P3_b64_over_b128_verdict=ci_verdict(e["ci95_lo"], e["ci95_hi"], m))
        if "collapse_m256_over_m128sq" in q:
            e = q["collapse_m256_over_m128sq"]; lo, hi = e["ci95_lo"], e["ci95_hi"]
            d.update(P3_iii_value=e["value"], P3_iii_ci95_lo=lo, P3_iii_ci95_hi=hi, P3_iii_note="curvature of ln Delta vs ln d rescaled by b; reported, not an independent test (A4.2)",
                     P3_iii_verdict=("holds" if lo >= P3_COLLAPSE_BAND[0] and hi <= P3_COLLAPSE_BAND[1] else "refuted" if hi < P3_COLLAPSE_BAND[0] or lo > P3_COLLAPSE_BAND[1] else "undecided"))
        if "m256" in q: d.update(P3a_m_star_d256=q["m256"]["value"], P3a_ci95_lo=q["m256"]["ci95_lo"], P3a_ci95_hi=q["m256"]["ci95_hi"], P3a_interval_lo=P3A_INTERVAL[0], P3a_interval_hi=P3A_INTERVAL[1], P3a_reported_only=True)
        for k in ("a", "b", "gamma", "s", "b64", "b128", "b256"):
            if k in q: d.update({k: q[k]["value"], f"{k}_ci95_lo": q[k]["ci95_lo"], f"{k}_ci95_hi": q[k]["ci95_hi"]})
        dec.append(d)
    if dec: dec[-1]["last_look"] = True
    return pd.DataFrame(rows), pd.DataFrame(dec)


def collapse_tables(R, B=2000):
    """Figure tables for P3 (Fig. 2): one point per cell on the effective-multiplier axis x_eff = x (d/64)^gamma, with the fit and the residual ln(observed / fit); `collapse_fit` has gamma, b, A with
    their 95 % intervals, per look.  Delta in steps (the lr arms and the primary cell all have eta*lambda = 1e-3).  `in_fit`: the cell entered the fit; the others are held out."""
    pts, fits = [], []
    for sm in present_looks(R):
        J = Joint(R, sm); pt = J.stats(J.full); dr = J.draws(B)
        if not np.isfinite(pt.get("b", np.nan)): continue
        gam = pt["gamma"]; ci = lambda k: _pct([d.get(k, np.nan) for d in dr], [2.5, 97.5]); res = []
        for k, c in J.cells.items():
            if k.startswith("mup") or (k.startswith("std") and c["d"] < 64): continue
            kind = "width" if k.startswith("std") else "lr"; ell = 1e-3
            if kind == "lr" and c["x"] == 1.0: continue
            val, est, lb = C.central(c["v"], c["e"]); rng = np.random.default_rng(0); draws = [C.central(c["v"][i], c["e"][i], est)[0] for i in (rng.integers(0, len(c["v"]), len(c["v"])) for _ in range(B))]
            lo, hi = np.percentile(draws, (2.5, 97.5)); xe = c["x"] * (c["d"] / 64.0) ** gam; fitv = np.exp(pt["a"] - pt["b"] * np.log(xe)); infit = k in J.fitkeys
            r = np.log(val / fitv); res += [r] if infit else []
            pts.append(dict(look=f"seeds <= {sm}", kind=kind, cell=k, width=c["d"], lr_mult=c["x"], x_eff=xe, median=val / ell, ci_lo=lo / ell, ci_hi=hi / ell, estimator=est, lower_bound=bool(lb), n=len(c["v"]),
                            n_censored=int((~c["e"]).sum()), fit=fitv / ell, resid=r, in_fit=infit, ci_level=CI, unit="steps"))
        gl, gh = ci("gamma"); bl, bh = ci("b"); al, ah = ci("a")
        fits.append(dict(look=f"seeds <= {sm}", gamma=gam, gamma_lo=gl, gamma_hi=gh, A=np.exp(pt["a"]) / 1e-3, A_lo=np.exp(al) / 1e-3, A_hi=np.exp(ah) / 1e-3, b=pt["b"], b_lo=bl, b_hi=bh,
                         resid_rms=float(np.sqrt(np.mean(np.square(res)))) if res else np.nan, b_window_d64_m=json.dumps(J.window), linear_within_noise=J.linear_within_noise,
                         weights="1/sigma_hat^2 per width" if J.p6 else "equal per width", n_fit_cells=len(J.fitkeys), d_ref=64, ci_level=CI, unit="steps"))
    return pd.DataFrame(pts), pd.DataFrame(fits)


def lr_multiplier_table(R, B=2000):
    """P3 arm (figure table): width, lr_mult (eta = lr_mult*1e-3; a slowing multiplier is 1/m), median delay in steps (KM median) with 95 % interval, n, n_censored, lower_bound, ||theta|| at t_gen and t_gen + post."""
    R = conf(R); rows = []
    spec = [(64, m, False) for m in (1.0,) + LR64] + [(128, m, False) for m in (1.0,) + LR128] + [(256, m, True) for m in (1.0,) + LR256]
    for w, m, slow in spec:
        g = lr_cell(R, w, m, slow); g = g[g.seed <= 109]
        if not len(g): continue
        r = C.km_boot(g, "delta_steps", B=B); ok = g[g.t_gen.notna()]
        rows.append(dict(width=w, lr_mult=(1 / m if slow else m), direction=("eta/m, lambda*m" if slow else "eta*m, lambda/m"), median=r["median"], ci_lo=r["ci95_lo"], ci_hi=r["ci95_hi"],
                         ci_level=CI, n=r["n"], n_censored=r["n_censored"], lower_bound=r["lower_bound"], geomean=r["geomean"], norm_gen_median=ok.norm_gen.median(), norm_post_median=ok.norm_post.median(),
                         post_steps=int(g.post.max()) if "post" in g else np.nan, seeds="seeds <= 109"))
    return pd.DataFrame(rows)


def init_scale(R, B=4000):
    """A4.4: init x0.5 and x2 (standard parametrization, d = 128) against the primary cell at d = 128; ratio of central values, 95 % interval against [1/m, m]."""
    R = conf(R); base = cell(R, "t1_main", "standard", 128); base = base[base.seed <= 109]; rows = []
    for al in (0.5, 2.0):
        g = R[(R.tag == "t1_init") & np.isclose(R.alpha_init, al) & (R.width == 128)]
        if not len(g) or not len(base): continue
        r = C.ratio_boot(g, base, "delta_tau", B=B, estimator="auto"); v = ci_verdict(r["lo95"], r["hi95"], C.MARGIN)
        rows.append(dict(test="init_scale", alpha=al, n_arm=len(g), n_primary=len(base), margin_m=C.MARGIN, **r, verdict=v, ci_level=CI,
                         reading="init alone does not move the delay" if v == "holds" else "init moves the delay or undecided"))
    return pd.DataFrame(rows)


def interventions_table(R, B=2000):
    """Fig. 4 table: treated runs (weights rescaled by s at t_fit, `rescale`; with the scale-matched twin lr x s, decay / s, `rescale_matched`) against the untreated primary-cell runs of the same seeds;
    ratio of central values of Delta_tau (A5.3c), 95 % bootstrap interval (seeds resampled independently in the two arms); x = s."""
    T = R[(R.seed_set == "confirmatory") & (R.task == "op") & (R.tag == "t1_interv") & (R.ev_at == "fit")]; rows = []
    base = primary_cell(R)
    for (w, s_, matched), g in T.groupby(["width", "ev_s", T.ev_lr_m.notna()]):
        c = base[(base.width == w) & base.seed.isin(g.seed)]
        if not len(c): continue
        r = C.ratio_boot(g, c, "delta_tau", B=B, estimator="auto"); v, e = C.sample(g, "delta_tau")
        rows.append(dict(width=w, kind="rescale_matched" if matched else "rescale", x=s_, ratio=r["point"], ci_lo=r["lo95"], ci_hi=r["hi95"], ci_level=CI, n=len(g), n_control=len(c), n_censored=int((~e).sum()),
                         lower_bound=bool(r["lower_bound_a"]), reference="untreated primary-cell runs of the same seeds, same width"))
    return pd.DataFrame(rows)


def p4(R):
    R = conf(R); R = R[~R.t_gen.isna() & R.tag.isin(["t1_main", "t1_lrmult", "t1_mup", "t1_mup_lr", "t1_etalam", "t1_init"])]
    lo, hi = P4_INTERVAL; rows = []
    for (tag, param, eta, lam), g in R.groupby(["tag", "param", "eta", "lam"]):
        rows.append(dict(test="P4", tag=tag, param=param, eta=eta, lam=lam, n_generalising_runs=len(g), norm_gen_min=g.norm_gen.min(), norm_gen_median=g.norm_gen.median(), norm_post_median=g.norm_post.median() if "norm_post" in g else np.nan,
                         norm_gen_max=g.norm_gen.max(), frac_in_interval=float(((g.norm_gen >= lo) & (g.norm_gen <= hi)).mean()), interval_lo=lo, interval_hi=hi))
    return pd.DataFrame(rows)


def predictions_table(dec=None):
    """The committed predictions as rows (for the figures): id, arch, quantity, width, lo, hi, committed_in (+ status).  The P5 R_hat rows are data-dependent (b and s come from the runs)."""
    rows = [dict(id=f"P1_d{d}", arch="mlp", quantity="delta_tau", width=d, lo=lo, hi=hi, committed_in="PREDICTIONS.md Amendment 3 (A3.1); withdrawn as a rejection line in A5.1", status="withdrawn") for d, (lo, hi) in P1_FIT.items()]
    rows += [dict(id=f"P1_d{d}_round", arch="mlp", quantity="delta_tau", width=d, lo=lo, hi=hi, committed_in="PREDICTIONS.md Amendment 2 (rejection line, A5.1)") for d, (lo, hi) in P1_ROUND.items()]
    rows += [dict(id="P2_d32", arch="mlp", quantity="delta_tau", width=32, lo=P2_LAW[0], hi=P2_LAW[1], committed_in="PREDICTIONS.md Amendment 6b"),
             dict(id="P2_d16", arch="mlp", quantity="delta_tau", width=16, lo=40.0, hi=72.0, committed_in="PREDICTIONS.md Amendment 4 (A4.3, exploratory)", status="withdrawn"),
             dict(id="delta_tau_law", arch="mlp", quantity="delta_tau_law", width=np.nan, coef=20.6, exponent=-0.72, ref_width=64, committed_in="PREDICTIONS.md Amendment 2 (central curve Delta_tau = 20.6 (d/64)^-0.72 of the exploratory scan; the P1 round boxes are its rejection line)", status="committed_curve"),
             dict(id="delta_tau_law_refit", arch="mlp", quantity="delta_tau_law", width=np.nan, coef=17.2, exponent=-0.59, ref_width=64, committed_in="PREDICTIONS.md A5.1 (refit on 14 exploratory runs; centre of the P2 row, A6.3; not a rejection line)", status="exploratory_reference"),
             dict(id="P1_exponent", arch="mlp", quantity="delta_tau_exponent", width=np.nan, lo=P1_EXPONENT_BAND[0], hi=P1_EXPONENT_BAND[1], committed_in="PREDICTIONS.md Amendment 5 (A5.5)"),
             dict(id="P3_collapse", arch="mlp", quantity="m256_over_m128_sq", width=np.nan, lo=P3_COLLAPSE_BAND[0], hi=P3_COLLAPSE_BAND[1], committed_in="PREDICTIONS.md Amendment 3 (A3.2); reported only (A4.2)"),
             dict(id="P3a_m_star", arch="mlp", quantity="lr_mult_star", width=256, lo=P3A_INTERVAL[0], hi=P3A_INTERVAL[1], committed_in="PREDICTIONS.md Amendment 2 (weak P3a)"),
             dict(id="P4_norm", arch="mlp", quantity="norm_gen", width=np.nan, lo=P4_INTERVAL[0], hi=P4_INTERVAL[1], committed_in="PREDICTIONS.md Amendment 2")]
    m = C.MARGIN; rows.append(dict(id="P5_band", arch="mlp", quantity="exp_z", width=np.nan, lo=1 / m, hi=m, committed_in="PREDICTIONS.md Amendment 4 (A4.1), margin frozen in FROZEN.md"))
    return pd.DataFrame(rows)


def rhat_rows(R, B=2000):
    """quantity = delta_tau_rhat: the E' prediction R_hat(d) = (d/64)^-(s - b kappa) of the mu-P-like arm relative to d = 64 (value 1 at d = 64), lo/hi its 95 % bootstrap interval (s and b refitted in every draw);
    delta_tau_rhat_abs: the same ratio times the observed mu-P-like central value at d = 64 (Delta_tau units), band from the ratio only.  Last look present."""
    looks = present_looks(R)
    if not looks: return pd.DataFrame()
    J = Joint(R, looks[-1]); pt = J.stats(J.full)
    if "Rhat" not in pt: return pd.DataFrame()
    dr = J.draws(B); rows = []; anchor = C.central(J.cells["mup64"]["v"], J.cells["mup64"]["e"])[0]
    for d, key in ((64, None), (128, "Rhat_d128"), (256, "Rhat")):
        v = 1.0 if key is None else pt[key]; lo, hi = (1.0, 1.0) if key is None else _pct([x.get(key, np.nan) for x in dr], [2.5, 97.5])
        for q, f in (("delta_tau_rhat", 1.0), ("delta_tau_rhat_abs", anchor)):
            rows.append(dict(id="P5", arch="mlp", quantity=q, width=d, value=v * f, lo=lo * f, hi=hi * f, committed_in=COMMITTED_IN, look=f"seeds <= {looks[-1]}", ci_level=CI))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=4000); a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); outd = os.path.join(root, "results", "summary"); os.makedirs(outd, exist_ok=True)
    R = C.load_runs(os.path.join(root, "results", "runs.csv"))
    full, dec = p3_p5(R, a.B); p1 = p1_fit(R, a.B // 2); col, colfit = collapse_tables(R, a.B // 2)
    pred = pd.concat([predictions_table(), rhat_rows(R, a.B // 2)], ignore_index=True)
    figure_tables = {"interventions": interventions_table(R, a.B // 2), "lr_multiplier": lr_multiplier_table(R, a.B // 2), "collapse": col, "collapse_fit": colfit, "predictions": pred}      # read by the figure scripts from results/
    for name, df in (("P5_primary_contrasts", primary_contrasts(R, a.B)), ("P5_primary_slopes", primary_slopes(R, max(500, a.B // 4))), ("P1_fit", p1), ("primary_cells", primary_cells(R, a.B // 2)),
                     ("P1_P2_width_predictions", p1_p2(R, a.B // 2, p1)), ("P6_noise", p6_noise(R, a.B // 2)), ("P3_P5_quantities", full), ("P3_P5_decisions", dec),
                     ("P5_init_scale", init_scale(R, a.B)), ("P4_norm_state", p4(R))):
        df.to_csv(os.path.join(outd, name + ".csv"), index=False); print(name, len(df), "rows")
    for name, df in figure_tables.items():
        df.to_csv(os.path.join(root, "results", name + ".csv"), index=False); print(name, len(df), "rows (results/)")


if __name__ == "__main__":
    main()
