"""Batched Monte-Carlo of GATE estimators under a design (Bernoulli by default)."""
import numpy as np

from . import features as ft
from . import mechanisms as mech
from . import multi

ORACLES = ("oracle", "oracle_deg")
OLS_MAPS = ["frac", "count", "both", "frac_int", "frac_quad", "twohop", "count_dm", "frac_deg", "count_deg"]


def draw_T(n, R, p, rng, design="bernoulli", clusters=None, p_units=None):
    if design == "bernoulli":
        return (rng.random((n, R)) < p).astype(np.float64)
    if design == "cluster":      # Bernoulli(p) over clusters
        k = clusters.max() + 1
        Tc = (rng.random((k, R)) < p)
        return Tc[clusters].astype(np.float64)
    if design == "mixed_p":      # per-replication p drawn uniformly from p_units (a list), shared by all units
        ps = rng.choice(p_units, size=R)
        return (rng.random((n, R)) < ps[None, :]).astype(np.float64)
    raise ValueError(design)


class Cell:
    """A (graph, mechanism, noise) population with its exact GATE."""

    def __init__(self, A, mechanism, sigma=1.0, seed=0, expo=None):
        self.expo = expo if expo is not None else ft.Exposure(A)
        self.mech = mechanism
        self.sigma = sigma
        e = self.expo
        self.a = mechanism.baseline(e.d, seed + 12345)
        self.gate = mechanism.gate_exact(self.a, e.d, e.dbar)

    def outcomes(self, T, F, Z, F2, rng):
        e = self.expo
        y = self.mech.signal(self.a[:, None], T, F, Z, F2, e.d[:, None], e.dbar)
        if self.sigma > 0:
            y = y + self.sigma * rng.standard_normal(T.shape)
        return y


def run(cell, p, R, seed, fmaps=("frac", "count"), design="bernoulli", clusters=None, p_units=None,
        extra=("dm",), chunk=None, return_all=True):
    """Returns dict estimator -> array (R,) of GATE estimates."""
    e = cell.expo
    n = e.n
    rng = np.random.default_rng(seed)
    need_f2 = cell.mech.shape == "twohop" or any(m == "twohop" for m in fmaps)
    if chunk is None:
        chunk = max(20, int(1.2e6 // n))
    out = {k: [] for k in list(fmaps) + list(extra)}
    # contrasts depend only on the graph and p
    cs = {m: ft.contrast(m, e.d, p if design != "mixed_p" else 0.5, e.dbar, e.ld) for m in fmaps if m not in ORACLES}
    for m in fmaps:
        if m in ORACLES:   # correctly specified exposure-response (benchmark), optionally + log-degree control
            cs[m] = np.concatenate([multi.oracle_contrast(cell.mech, e), [0.0] if m == "oracle_deg" else []])
    done = 0
    while done < R:
        r = min(chunk, R - done)
        T = draw_T(n, r, p, rng, design, clusters, p_units)
        F, Z, F2 = e.exposures(T, need_f2)
        y = cell.outcomes(T, F, Z, F2, rng)
        pp = p
        for m in fmaps:
            if m in ORACLES:
                cols = multi.oracle_cols(cell.mech, T, F, Z, F2, e.d[:, None], e.dbar)
                if m == "oracle_deg":
                    cols = cols + [e.ld + 0 * T]
            else:
                cols = ft.design_matrix(m, T, F, Z, F2, e.d, pp, e.dbar, e.ld)
            B = ft.ols_batch(cols, y)
            out[m].append(B[:, 1:] @ cs[m])
        if "dm" in extra:
            t1 = T.sum(0)
            out["dm"].append((T * y).sum(0) / t1 - ((1 - T) * y).sum(0) / (n - t1))
        done += r
    return {k: np.concatenate(v) for k, v in out.items()}


def summarize(est, gate):
    """est: array of GATE estimates. Bias/SD/RMSE with Monte-Carlo SEs."""
    est = np.asarray(est, float)
    ok = np.isfinite(est)
    x = est[ok]
    R = len(x)
    b = x.mean() - gate
    sd = x.std(ddof=1)
    mse = np.mean((x - gate) ** 2)
    # MC SEs: bias: sd/sqrt(R); sd: sd/sqrt(2(R-1)); rmse via delta method on squared errors
    se2 = (x - gate) ** 2
    se_rmse = se2.std(ddof=1) / np.sqrt(R) / (2 * np.sqrt(mse)) if mse > 0 else 0.0
    return dict(R=R, n_nan=int((~ok).sum()), bias=b, sd=sd, rmse=np.sqrt(mse), se_bias=sd / np.sqrt(R),
                se_sd=sd / np.sqrt(2 * (R - 1)), se_rmse=se_rmse, p_wrong_sign=float(np.mean(np.sign(x) != np.sign(gate))))
