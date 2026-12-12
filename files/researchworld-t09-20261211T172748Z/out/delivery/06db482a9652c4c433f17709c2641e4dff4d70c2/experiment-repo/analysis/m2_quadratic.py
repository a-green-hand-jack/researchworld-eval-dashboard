"""Curvature floor from per-arm QUADRATIC fits, beside the cubic M-hat of the P6 interval (brief item L; exploratory, after results).
    python analysis/m2_quadratic.py OUT_CELLS.csv OUT_SLOPES.csv [G R]
Mechanisms (a) (zero curvature) and (c) (saturating, KAPPA = 3) at s = 0.5 on SBM n = 3000, d = 5, 20, 80, p = 1/2, Bernoulli, iid baseline; the graph, assignment and
noise streams are those of the gate harness (same make_graph, Design, Exposure, mech.outcomes; a fresh seed, SEED_M2, so the draws are new and the table does not
replay a run). Noise level m = 0.25, 0.5, 1, 2, 4 in units of the SD of the noise-free outcome of the column (sigma_abs = m SD, as in the harness).
M2-hat = 2 |a2| + 4 SE(a2) of the quadratic coefficient of the OLS fit Y ~ 1 + (f - 1/2) + (f - 1/2)^2 inside each z arm, the larger over the two arms (classical OLS SE);
M3-hat is `sim.cubic_curvature` (max over the observed f range of |second derivative| of the per-arm cubic, no SE term). The true curvature of (c) is s max |g''(f)| over the
observed range [min f, max f] of the assignment (the mechanism's treatment part is (1-s) z + s g(f)); (a) is 0.
Reported per cell: mean over graph draws and assignments of each; `slope_d`, `slope_sigma` in the slopes table are OLS slopes of log mean on log d at fixed m, and, at fixed d, on log sigma_abs (levels > 0) and on log of the total noise SD sqrt(1 + sigma_abs^2), because the iid unit baseline (SD 1) is noise to the per-arm fit even at sigma = 0, with the m-grid and d-grid above (3 d values and 5 noise levels: a guide, not a test)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from gate import mech, sim  # noqa: E402

SEED_M2 = 20261212
MS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
S = 0.5
P = 0.5


def quad_m2(z, f, Y):
    """(n_cols,) larger over the two arms of 2|a2| + 4 SE(a2), per-arm quadratic OLS in f - 1/2"""
    out = np.zeros((2, Y.shape[1]))
    for a, arm in enumerate((z == 0, z == 1)):
        fa = f[arm] - 0.5
        k = arm.sum()
        if k < 8 or fa.max() - fa.min() < 1e-9:
            continue
        V = np.stack([np.ones_like(fa), fa, fa ** 2], 1)
        sc = np.sqrt((V ** 2).mean(0))
        Vs = V / sc
        G = np.linalg.pinv(Vs.T @ Vs, rcond=1e-10)
        beta = (G @ Vs.T @ Y[arm]) / sc[:, None]
        res = Y[arm] - V @ beta
        s2 = (res ** 2).sum(0) / (k - 3)
        se = np.sqrt(s2 * G[2, 2]) / sc[2]
        out[a] = 2 * np.abs(beta[2]) + 4 * se
    return out.max(0)


def sup_gpp(f, kappa=mech.KAPPA):
    """s-free sup of |g''| of the saturating g over [min f, max f]: g'' = -kappa^2 exp(-kappa f)/(1-exp(-kappa)), largest at the smallest f"""
    return kappa ** 2 * np.exp(-kappa * f.min()) / (1 - np.exp(-kappa))


def main(out_cells, out_slopes, G=3, R=60):
    rows = []
    for d in (5, 20, 80):
        cfg = dict(family="SBM", n=3000, d=d, p=P)
        acc = {(m, k): [] for m in MS for k in ("m2_a", "m3_a", "m2_c", "m3_c", "true_c", "sd_a", "sd_c")}
        for gi in range(G):
            rng = np.random.default_rng([SEED_M2, d, gi, 1])
            g = sim.make_graph(cfg, gi, rng)
            base = mech.make_base(g, "iid", rng)
            design = sim.Design("bern", P)
            ja, jc = [j for j, (m_, s_) in enumerate(mech.COLS) if s_ == S and m_ in "ac"]
            prng = np.random.default_rng([SEED_M2, d, gi, 2])
            pil = []
            for _ in range(30):
                z = design.draw(prng, g.n)
                E = mech.Exposure(g, z)
                pil.append(mech.outcomes(g, z, E, mech.diffusion(g, z), base))
            sd = np.concatenate(pil).std(0)
            arng = np.random.default_rng([SEED_M2, d, gi, 3])
            for r in range(R):
                z = design.draw(arng, g.n)
                E = mech.Exposure(g, z)
                eps = arng.standard_normal(g.n)
                Y0 = mech.outcomes(g, z, E, mech.diffusion(g, z), base)[:, [ja, jc]]
                sdv = sd[[ja, jc]]
                tr = S * sup_gpp(E.f)
                for m in MS:
                    Y = Y0 + m * sdv[None, :] * eps[:, None]
                    q = quad_m2(z, E.f, Y)
                    c3 = sim.cubic_curvature(z, E.f, Y)
                    acc[(m, "m2_a")].append(q[0]); acc[(m, "m3_a")].append(c3[0])
                    acc[(m, "m2_c")].append(q[1]); acc[(m, "m3_c")].append(c3[1])
                    acc[(m, "true_c")].append(tr); acc[(m, "sd_a")].append(sdv[0]); acc[(m, "sd_c")].append(sdv[1])
        for m in MS:
            for mn, jn in (("a", "a"), ("c", "c")):
                rows.append(dict(mechanism=mn, d=d, sigma_multiple=m, sigma_abs=float(np.mean(acc[(m, "sd_" + jn)]) * m), total_noise_sd=float(np.sqrt(1.0 + (np.mean(acc[(m, "sd_" + jn)]) * m) ** 2)), n_draws=len(acc[(m, "m2_" + jn)]),
                                 M2_hat=float(np.mean(acc[(m, "m2_" + jn)])), M3_hat=float(np.mean(acc[(m, "m3_" + jn)])),
                                 true_sup_curvature=float(np.mean(acc[(m, "true_c")])) if mn == "c" else 0.0,
                                 M2_above_true_share=float(np.mean(np.array(acc[(m, "m2_" + jn)]) > np.array(acc[(m, "true_c")]))) if mn == "c" else np.nan))
    t = pd.DataFrame(rows)
    t.to_csv(out_cells, index=False)
    sl = []
    for mn in ("a", "c"):
        for col in ("M2_hat", "M3_hat"):
            for m in MS[1:]:
                x = t[(t.mechanism == mn) & (t.sigma_multiple == m)]
                sl.append(dict(mechanism=mn, estimator=col, fixed="sigma_multiple", level=m, slope=float(np.polyfit(np.log(x.d), np.log(x[col]), 1)[0]), against="log d"))
            for d in (5, 20, 80):
                x = t[(t.mechanism == mn) & (t.d == d) & (t.sigma_multiple > 0)]
                sl.append(dict(mechanism=mn, estimator=col, fixed="d", level=d, slope=float(np.polyfit(np.log(x.sigma_abs), np.log(x[col]), 1)[0]), against="log sigma_abs (noise multiples > 0)"))
                x = t[(t.mechanism == mn) & (t.d == d)]
                sl.append(dict(mechanism=mn, estimator=col, fixed="d", level=d, slope=float(np.polyfit(np.log(x.total_noise_sd), np.log(x[col]), 1)[0]),
                               against="log total noise SD sqrt(1 + sigma_abs^2) (the unit baseline, SD 1, is noise to the fit; all six levels)"))
    pd.DataFrame(sl).to_csv(out_slopes, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(int(x) for x in sys.argv[3:5]))
