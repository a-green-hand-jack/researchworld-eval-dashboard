"""Definitions and estimators shared by every analysis script.  Each quantity of the paper is defined by exactly one function here.

Run-level quantities (columns of results/runs.csv, written by analysis/export.py from the raw run records):
  t_fit  first optimisation step at which training accuracy >= CRIT (checked at every step; NaN if never within the cap t_cap)
  t_gen  first *evaluated* step (every EVAL_EVERY = 50 steps) at which validation accuracy >= CRIT, on all p^2 - N_train held-out pairs
  delta = t_gen - t_fit ;  tau = eta*lambda*t ;  delta_tau = eta*lambda*delta
  norm_fit, norm_gen   total L2 norm of all parameters at t_fit / t_gen
"""
import os, sys
import numpy as np, pandas as pd

import json
CRIT = 0.99
EVAL_EVERY = 50
# Thresholds: provisional values of the plan, overridden by analysis/frozen.json once the seed-noise pilot has fixed them (FROZEN.md).
FROZEN = dict(dtau_min=1.0, delay_frac=0.5, margin_m=1.35, cv_max=0.05, r2_min=0.10, nats_margin=0.05, plateau_slope=0.01, plateau_window_tau=2.0, frozen=False)
_fz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen.json")
if os.path.exists(_fz): FROZEN.update(json.load(open(_fz)))
DTAU_MIN = FROZEN["dtau_min"]      # C2 if eta*lambda*(t_gen - t_fit) < DTAU_MIN
DELAY_FRAC = FROZEN["delay_frac"]  # C2 if t_fit >= DELAY_FRAC * t_gen
MARGIN = FROZEN["margin_m"]        # equivalence / effect margin m of the ratio of KM medians


def classify_row(t_fit, t_gen, eta_lam):
    """Regime class of one run.  C0: never fits (train accuracy < CRIT at the cap).  C1: fits but validation accuracy < CRIT at the cap.
    C2: generalises without delay (t_fit >= DELAY_FRAC * t_gen, or eta*lambda*(t_gen - t_fit) < DTAU_MIN).  C3: generalises with delay."""
    if pd.isna(t_fit): return "C0"
    if pd.isna(t_gen): return "C1"
    if t_fit >= DELAY_FRAC * t_gen or eta_lam * (t_gen - t_fit) < DTAU_MIN: return "C2"
    return "C3"


def load_runs(path="results/runs.csv"):
    return pd.read_csv(path)


def km_median(time, event):
    """Kaplan-Meier median of a right-censored sample (time, event: True if observed).  np.inf if the survival curve never reaches 1/2."""
    time = np.asarray(time, float); event = np.asarray(event, bool)
    order = np.argsort(time, kind="stable"); time, event = time[order], event[order]
    S, at_risk = 1.0, len(time)
    for t in np.unique(time):
        m = time == t; d = int((event & m).sum())
        if d: S *= 1 - d / at_risk
        at_risk -= int(m.sum())
        if S <= 0.5 + 1e-12 and d: return float(t)
    return float("inf")


def km_median_lb(time, event):
    """(KM median, is_lower_bound).  If the median is not reached the cell only has a lower bound: the largest censoring time."""
    m = km_median(time, event)
    return (float(np.max(time)), True) if not np.isfinite(m) else (m, False)


def sample(df, metric):
    """(durations, observed) of a cell for metric in {delta_tau, delta_steps, t_gen}.
    A run that fitted but did not generalise within the cap is right-censored at the cap: (t_cap - t_fit)*eta*lambda for delta_tau,
    t_cap - t_fit for delta_steps, t_cap for t_gen.  A run that never fitted (C0) is not part of a delay sample (capacity-limited) and is dropped here;
    cells report how many there are (n_c0)."""
    d = df[~df.t_fit.isna()]
    ev = ~d.t_gen.isna()
    if metric == "delta_tau": v = np.where(ev, d.eta_lam * (d.t_gen - d.t_fit), d.eta_lam * (d.t_cap - d.t_fit))
    elif metric == "delta_steps": v = np.where(ev, d.t_gen - d.t_fit, d.t_cap - d.t_fit)
    elif metric == "t_gen": v = np.where(ev, d.t_gen, d.t_cap)
    else: raise ValueError(metric)
    return np.asarray(v, float), np.asarray(ev, bool)


def central(v, e, kind=None):
    """Central value of a cell (PREDICTIONS A5.3c): the geometric mean where no run is censored, the Kaplan-Meier median where some are.
    kind (\"geomean\" or \"km_median\") is fixed per cell from the observed sample and reused for every bootstrap draw.  Returns (value, kind, lower_bound).
    Delta_tau below 1e-3 is set to 1e-3 inside the logarithm (a generalisation before the fit would otherwise give log of a non-positive number)."""
    v = np.asarray(v, float); e = np.asarray(e, bool)
    if kind is None: kind = "geomean" if len(v) and e.all() else "km_median"
    if kind == "geomean": return float(np.exp(np.mean(np.log(np.maximum(v, 1e-3))))), kind, False
    m, lb = km_median_lb(v, e); return m, kind, lb


def km_boot(df, metric="delta_tau", B=2000, seed=0, q=(5, 95)):
    """KM median of a cell with a percentile bootstrap interval; resampling unit = run (one seed is one run), B draws, q percentiles (90 % interval).
    Returns dict(median, ci_lo, ci_hi, n, n_censored, n_c0, lower_bound).  Draws whose median is not reached are set to the draw's largest censoring
    time (lower bound); the interval's upper end is np.inf if more than 5 % of draws are of that kind."""
    v, e = sample(df, metric); n = len(v); n_c0 = int(df.t_fit.isna().sum())
    if n == 0: return dict(median=np.nan, ci_lo=np.nan, ci_hi=np.nan, n=0, n_censored=0, n_c0=n_c0, lower_bound=False)
    rng = np.random.default_rng(seed); meds, lbs = [], 0
    for _ in range(B):
        i = rng.integers(0, n, n); m, lb = km_median_lb(v[i], e[i]); meds.append(m); lbs += lb
    pt, lb0 = km_median_lb(v, e)
    lo, hi = np.percentile(meds, q); lo95, hi95 = np.percentile(meds, (2.5, 97.5))
    return dict(median=pt, ci_lo=lo, ci_hi=(np.inf if lbs / B > 0.05 else hi), n=n, n_censored=int((~e).sum()), n_c0=n_c0, lower_bound=bool(lb0),
                ci95_lo=lo95, ci95_hi=(np.inf if lbs / B > 0.025 else hi95), geomean=(central(v, e)[0] if e.all() else np.nan))


def ratio_boot(dfa, dfb, metric="delta_tau", B=4000, seed=0, q=(2.5, 5, 95, 97.5), floor_a=None, floor_b=None, estimator="km"):
    """KM-median ratio a/b, bootstrap resampling the runs of both arms independently (jointly in one draw).
    floor_a/floor_b: optional (df of floor runs) arms subtracted from the numerator/denominator medians (E1': (median - median_floor) ratios),
    resampled in the same draw.  Returns dict(point, lo90, hi90, lo95, hi95, lower_bound_a, lower_bound_b, frac_undefined)."""
    arms = [dfa, dfb] + ([floor_a] if floor_a is not None else []) + ([floor_b] if floor_b is not None else [])
    S = [sample(d, metric) for d in arms]
    kinds = [central(v, e)[1] if estimator == "auto" else "km_median" for v, e in S]       # estimator "auto": A5.3c rule per cell
    rng = np.random.default_rng(seed)

    def stat(draw):
        meds = [central(v[i], e[i], k)[::2] for (v, e), i, k in zip(S, draw, kinds)]
        a, b = meds[0][0], meds[1][0]; k = 2
        if floor_a is not None: a -= meds[k][0]; k += 1
        if floor_b is not None: b -= meds[k][0]
        return (a / b if b > 0 and a > 0 else np.nan), meds[0][1], meds[1][1]
    pt, lba, lbb = stat([np.arange(len(v)) for v, _ in S])
    out = []
    for _ in range(B): out.append(stat([rng.integers(0, len(v), len(v)) for v, _ in S])[0])
    out = np.array(out); ok = out[np.isfinite(out)]
    p = np.percentile(ok, q) if len(ok) else [np.nan] * 4
    return dict(point=pt, lo95=p[0], lo90=p[1], hi90=p[2], hi95=p[3], lower_bound_a=bool(lba), lower_bound_b=bool(lbb), frac_undefined=float(1 - len(ok) / B))
