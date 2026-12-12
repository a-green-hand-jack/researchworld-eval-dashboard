"""Relaxed-exposure Hajek family on a delta-grid with a linearised iid standard error, and the declared data-driven
delta rules of PREREG.md (addendum 2, A): Lepski(c=2) and plug-in MSE.  Bernoulli(p) designs only.

delta=0 is the exact-exposure Hajek estimator, delta=1 is the difference in means (all units exposed, constant weights)."""
import numpy as np
from scipy.stats import binom

DELTAS = (0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0)
MIN_EXPOSED = 20


def _qprobs(deg, p, dl):
    d = deg.astype(int)
    k1 = np.ceil((1 - dl) * d - 1e-9)
    k0 = np.floor(dl * d + 1e-9)
    return p * binom.sf(k1 - 1, d, p), (1 - p) * binom.cdf(k0, d, p)


def _arm(mask, q, y):
    if mask.sum() == 0:
        return np.nan, np.nan, 0
    v = mask / np.maximum(q, 1e-300)
    sv = v.sum()
    m = (v * y).sum() / sv
    var = (v ** 2 * (y - m) ** 2).sum() / sv ** 2
    return m, var, int(mask.sum())


def family(ctx, p, st, y, deltas=DELTAS):
    z, g = st["z"], st["g1"]
    out = {}
    for dl in deltas:
        q1, q0 = _qprobs(ctx.deg, p, dl)
        r1 = (z == 1) & (g >= 1 - dl - 1e-9)
        r0 = (z == 0) & (g <= dl + 1e-9)
        m1, v1, n1 = _arm(r1, q1, y)
        m0, v0, n0 = _arm(r0, q0, y)
        out[dl] = (m1 - m0, float(np.sqrt(v1 + v0)) if n1 and n0 else np.nan, n1, n0)
    return out


def lepski(fam, c=2.0, nmin=MIN_EXPOSED):
    el = [dl for dl in sorted(fam) if fam[dl][2] >= nmin and fam[dl][3] >= nmin and np.isfinite(fam[dl][0])]
    if not el:
        return 1.0
    best = el[0]
    for k, dk in enumerate(el):
        if all(abs(fam[dk][0] - fam[dj][0]) <= c * np.hypot(fam[dj][1], fam[dk][1]) for dj in el[:k]):
            best = dk
    return best


def plugin_mse(fam, nmin=MIN_EXPOSED):
    el = [dl for dl in sorted(fam) if fam[dl][2] >= nmin and fam[dl][3] >= nmin and np.isfinite(fam[dl][0])]
    if not el:
        return 1.0
    ref = fam[el[0]]
    best, bv = el[0], np.inf
    for dl in el:
        e, s = fam[dl][0], fam[dl][1]
        v = s ** 2 + max(0.0, (e - ref[0]) ** 2 - s ** 2 - ref[1] ** 2)
        if v < bv:
            best, bv = dl, v
    return best


def estimates(ctx, p, st, y):
    fam = family(ctx, p, st, y)
    row = {}
    for dl, (e, s, n1, n0) in fam.items():
        row[f"HJ-{dl:g}"] = e
        row[f"HJse-{dl:g}"] = s
        row[f"HJn1-{dl:g}"] = n1
        row[f"HJn0-{dl:g}"] = n0
    dl_l, dl_m = lepski(fam), plugin_mse(fam)
    row["HJ-lepski"], row["HJ-lepski_delta"] = fam[dl_l][0], dl_l
    row["HJ-mse"], row["HJ-mse_delta"] = fam[dl_m][0], dl_m
    return row
