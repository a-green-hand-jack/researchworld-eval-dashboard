"""Curvature sweep (pre-registration rev. 13): bias, SD, bias-dominated cells, HC1 and bounded-interval coverage along the
saturation strength kappa, and the curvature at which the bias overtakes the SD. Read-only on the runs.

Usage: python3 scripts/curve_check.py CURVE_DIR H9_DIR [CELLS_CSV [OVERTAKE_CSV]]

CURVE_DIR holds the curve_<graph>.csv.gz rows of run_grid.py --suite curve (sat_k<kappa>, p 1/2, gamma 1, sigma 1 and 0,
500 replications, the ten n = 2000 degree graphs; 180 cells). H9_DIR holds the h9 rows, read for check (c) only.
With CELLS_CSV, the per-cell table is written there in long form; with OVERTAKE_CSV, the overtaking curvatures.

Quantities (rev. 13): the exact projection bias B is the mean over replications of the conditional bias
E[est | z] - truth (noise-free mean); SD is the SD of est_r1 over replications; a cell is bias-dominated if |B| >= SD.
The HC1 interval is est_r1 +/- 1.96 se_r1; the bounded interval is est_r1 +/- crit(M_true b1 / se_r1) se_r1, with
M_true = kappa^2 / log(1 + kappa) and b1 the worst-case bias over |f''| <= 1. The overtaking curvature is the M at which
|B| first reaches SD along the grid, by linear interpolation in M, with the bracketing grid points.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, honest  # noqa: E402

GRAPHS = ("rr_d5_n2000", "er_d5_n2000", "rr_d10_n2000", "er_d10_n2000", "rr_d20_n2000", "er_d20_n2000",
          "rr_d40_n2000", "er_d40_n2000", "rr_d80_n2000", "er_d80_n2000")
KAPPAS = (0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 16.0, 24.0, 32.0)
COVERAGE = 0.93
TOL_BOUND = 1e-6  # check (a): the bound holds up to the discretisation of the true shape at the grid nodes
ZERO_BIAS = 1e-10  # |B| below this is zero (kappa = 0, check (b)): no cell is bias-dominated on a zero bias


def m_true(kappa):
    return kappa * kappa / np.log1p(kappa) if kappa > 0 else 0.0


def family(graph):
    return graph.split("_")[0], int(graph.split("_d")[1].split("_")[0])


def load(curve_dir):
    c = pd.concat([pd.read_csv(f"{curve_dir}/curve_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    c["kappa"] = c.mech.str.replace("sat_k", "", regex=False).astype(float)
    return c


def check_bound(c):
    """Checks (a) and (b) of the pre-registration, and the implementation check (est_check)."""
    print("Check (a): |E[est | z] - truth| <= M_true b1 on every replication, kappa > 0 (violations; largest excess):")
    ok = True
    for kappa in KAPPAS:
        g = c[c.kappa == kappa]
        if kappa == 0:
            continue
        excess = g.cond_bias.abs() - m_true(kappa) * g.b1
        viol = int((excess > TOL_BOUND).sum())
        ok = ok and viol == 0
        print(f"  kappa {kappa:g}: violations {viol} of {len(g)}; largest excess {excess.max():.2e}; "
              f"max |cond_bias| {g.cond_bias.abs().max():.4f}")
    print("Check (b): kappa = 0 (linear), max |E[est | z] - truth|:", f"{c[c.kappa == 0].cond_bias.abs().max():.2e}")
    print(f"max |est_check| (v . y - REG-A estimate): {c.est_check.abs().max():.2e}")
    return ok


def check_h9_sat(c, h9_dir):
    """Check (c): kappa = 4 against the saturating mechanism of the H9 cells (sigma 1), per graph, in combined MC SEs."""
    h = pd.concat([pd.read_csv(f"{h9_dir}/h9_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    h = h[(h.mech == "saturating") & (h.p == 0.5) & (h.sigma == 1.0)]
    s = c[(c.kappa == 4.0) & (c.sigma == 1.0)]
    worst = 0.0
    rows = []
    for g in GRAPHS:
        a = s[s.graph == g].cond_bias
        b = h[h.graph == g].cond_bias
        z = abs(a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        worst = max(worst, z)
        rows.append((g, a.mean(), b.mean(), z))
    print("\nCheck (c): kappa 4 sweep against the saturating H9 cells, exact projection bias (z in combined MC SEs):")
    for g, a, b, z in rows:
        print(f"  {g:<14} sweep {a:+.4f}  saturating {b:+.4f}  z {z:.2f}")
    print(f"  largest z: {worst:.2f} (criterion: at most 3)")
    return worst <= 3


def check_curvature():
    """Check (d): M(kappa) against the numerical sup |f''| of the saturation shape on a 200001-point grid."""
    e = np.linspace(0.0, 1.0, 200001)
    h = e[1] - e[0]
    worst = 0.0
    for kappa in KAPPAS[1:]:
        f = dgp.saturation_shape(kappa, e)
        num = np.abs((f[2:] - 2 * f[1:-1] + f[:-2]) / h ** 2).max()
        worst = max(worst, abs(num - m_true(kappa)) / m_true(kappa))
    print(f"Check (d): M(kappa) against the numerical sup |f''|: largest relative difference {worst:.2e} (criterion: 1e-3)")
    return worst <= 1e-3


def cell_table(c):
    rows = []
    for (graph, kappa, sigma), g in c.groupby(["graph", "kappa", "sigma"]):
        n = len(g)
        M = m_true(kappa)
        se = g.se_r1.to_numpy()
        est = g.est_r1.to_numpy()
        truth = g.truth.to_numpy()
        b1 = g.b1.to_numpy()
        hw9 = honest.crit(M * b1 / se) * se if M > 0 else 1.96 * se
        hw_hc = 1.96 * se
        cov_hc = np.abs(est - truth) <= hw_hc
        cov9 = np.abs(est - truth) <= hw9
        bias = g.cond_bias.mean()
        sd = g.est_r1.std(ddof=1)
        d_fam, d = family(graph)
        rows.append({"graph": graph, "family": d_fam, "d": d, "kappa": kappa, "sigma": sigma, "M_true": M,
                     "reps": n, "bias_exact": bias, "bias_exact_mcse": g.cond_bias.std(ddof=1) / np.sqrt(n),
                     "bias_measured": (g.est_r1 - g.truth).mean(), "sd": sd,
                     "bias_dominated": bool(abs(bias) >= sd and abs(bias) > ZERO_BIAS),
                     "bias_over_sd": abs(bias) / sd if sd > 0 else np.nan,
                     "cov_hc1": cov_hc.mean(), "cov_hc1_mcse": np.sqrt(cov_hc.mean() * (1 - cov_hc.mean()) / n),
                     "cov_bound": cov9.mean(), "cov_bound_mcse": np.sqrt(cov9.mean() * (1 - cov9.mean()) / n),
                     "holds_bound": cov9.mean() >= COVERAGE, "hw_bound_median": np.median(hw9),
                     "hw_hc1_median": np.median(hw_hc), "hw_ratio": np.median(hw9) / np.median(hw_hc)})
    return pd.DataFrame(rows)


def overtake(cells):
    """M at which |B| first reaches SD along the kappa grid (kappa > 0), by linear interpolation in M; status if no
    crossing on the grid. A zero bias (kappa = 0) is not a crossing."""
    rows = []
    for (graph, sigma), g in cells[cells.kappa > 0].groupby(["graph", "sigma"]):
        g = g.sort_values("M_true")
        gap = (g.bias_exact.abs() - g.sd).to_numpy()
        M = g.M_true.to_numpy()
        fam, d = family(graph)
        Mlo, Mhi = np.nan, np.nan
        if gap[0] >= 0:
            Mx, status = np.nan, "at or above the smallest grid M (crossing lies below it)"
            Mhi = M[0]
        else:
            above = np.nonzero(gap >= 0)[0]
            if len(above) == 0:
                Mx, status = np.nan, "not reached on the grid"
                Mlo = M[-1]
            else:
                i = above[0]
                Mx = M[i - 1] + (0 - gap[i - 1]) * (M[i] - M[i - 1]) / (gap[i] - gap[i - 1])
                Mlo, Mhi = M[i - 1], M[i]
                status = "interpolated between grid points"
        rows.append({"graph": graph, "family": fam, "d": d, "sigma": sigma, "M_overtake": Mx, "M_bracket_low": Mlo,
                     "M_bracket_high": Mhi, "status": status, "bias_at_M_max": g.bias_exact.iloc[-1],
                     "sd_at_M_max": g.sd.iloc[-1]})
    return pd.DataFrame(rows)


def print_tables(cells):
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    for sigma in (0.0, 1.0):
        print(f"\nsigma {sigma:g}: over the ten degree graphs (per kappa; M_true = kappa^2/log(1+kappa))")
        rows = []
        for kappa in KAPPAS:
            g = cells[(cells.kappa == kappa) & (cells.sigma == sigma)]
            rows.append({"kappa": kappa, "M_true": m_true(kappa),
                         "bias_mean": g.bias_exact.mean(), "bias_min": g.bias_exact.min(),
                         "bias_max": g.bias_exact.max(), "sd_median": g.sd.median(),
                         "bias_dominated": f"{int(g.bias_dominated.sum())}/{len(g)}",
                         "cov_hc1_mean": g.cov_hc1.mean(), "cov_bound_mean": g.cov_bound.mean(),
                         "holds_bound": f"{int(g.holds_bound.sum())}/{len(g)}",
                         "hw_ratio_median": g.hw_ratio.median()})
        print(pd.DataFrame(rows).round(3).to_string(index=False))


def main(curve_dir, h9_dir, cells_path=None, overtake_path=None):
    c = load(curve_dir)
    print(f"cells: {c.groupby(['graph', 'kappa', 'sigma']).ngroups}; replications per cell: {c.groupby(['graph', 'kappa', 'sigma']).size().unique()}")
    ok_a = check_bound(c)
    ok_c = check_h9_sat(c, h9_dir)
    ok_d = check_curvature()
    print(f"checks (a), (c), (d) passed: {ok_a and ok_c and ok_d}")
    cells = cell_table(c)
    print_tables(cells)
    print("\nBias and SD by graph, sigma 0 (exact projection bias B, SD; bias-dominated if |B| >= SD):")
    for graph in GRAPHS:
        g = cells[(cells.graph == graph) & (cells.sigma == 0.0)]
        print(f"  {graph:<14} " + "  ".join(f"k{k:g}:{b:+.3f}/{s:.3f}" for k, b, s in zip(g.kappa, g.bias_exact, g.sd)))
    ov = overtake(cells)
    print("\nOvertaking curvature M_x (|B| reaches SD), by graph and sigma:")
    print(ov.round(3).to_string(index=False))
    if cells_path:
        cells.to_csv(cells_path, index=False, float_format="%.6g")
    if overtake_path:
        ov.to_csv(overtake_path, index=False, float_format="%.6g")


if __name__ == "__main__":
    main(*sys.argv[1:])
