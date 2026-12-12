"""H9: the honest interval under a curvature bound, beside HC1 (pre-registration rev. 10). Read-only on the runs.

Usage: python3 scripts/h9_check.py H9_DIR H6B_DIR [CSV_PATH [BY_M_PATH]]

With CSV_PATH, the per-cell table is also written there in long form (one row per degree graph, mechanism and p).
With BY_M_PATH, coverage, median half-width ratio to HC1 and median M* at every M of the grid are written per cell (one row
per degree graph, mechanism, p and M).
H9_DIR holds the h9_<graph>.csv.gz rows of run_grid.py --suite h9; H6B_DIR the H6b rows (the working estimator est_r1
and its HC1 SE se_r1). Sigma 1, gamma 1, Bernoulli, the ten n = 2000 degree graphs (300 cells, 500 replications).
Interval at curvature M: est_r1 +/- crit(M b1 / se_r1) se_r1, with b1 the worst-case bias over |f''| <= 1 and crit the
Armstrong-Kolesar non-central critical value. A cell holds at M_true (0 for linear and interaction, the sup curvature
of the shape for saturating and sigmoid) if its coverage is at least 0.93. two_hop and equilibrium are reported without
a criterion. The breakdown M* is the smallest M at which the interval includes zero (median over replications).
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import honest  # noqa: E402
from h6b_check import GRAPHS, KEY  # noqa: E402

CELL = ["graph", "mech", "p"]
COVERAGE = 0.93
M_GRID = ("0", "1", "2.5", "5", "0.5*sig", "sig", "0.5*sat", "sat", "20")
MECH_ORDER = ("linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium")
TRUE_NAME = {"linear": "0", "interaction": "0", "saturating": "sat", "sigmoid": "sig"}  # the grid name of M_true
HALF_NAME = {"linear": "0", "interaction": "0", "saturating": "0.5*sat", "sigmoid": "0.5*sig"}


def curvature(name, sat, sig):
    return {"0": 0.0, "1": 1.0, "2.5": 2.5, "5": 5.0, "0.5*sig": 0.5 * sig, "sig": sig, "0.5*sat": 0.5 * sat,
            "sat": sat, "20": 20.0}[name]


def write_cells_csv(cells, true_m, csv_path):
    """The per-cell table in long form: coverage of HC1, of the interval at M = 0, at M_true and at 0.5 M_true, each with
    its binomial standard error; the median half-width at each; the median breakdown M*. M_true is empty for two_hop and
    equilibrium, which have no criterion."""
    rows = []
    for rec in cells.to_dict("records"):
        n = rec["reps"]
        keys = {"HC1": "hc", "M0": "0", "Mtrue": TRUE_NAME.get(rec["mech"]), "half_Mtrue": HALF_NAME.get(rec["mech"])}
        row = {"graph": rec["graph"], "mech": rec["mech"], "p": rec["p"], "reps": n,
               "M_true": true_m.get(rec["mech"], np.nan)}
        for label, key in keys.items():
            cov = rec[f"cov_{key}"] if key else np.nan
            row[f"cov_{label}"] = cov
            row[f"cov_{label}_mcse"] = np.sqrt(cov * (1 - cov) / n) if key else np.nan
            row[f"hw_{label}"] = rec[f"hw_{key}"] if key else np.nan
        row["mstar_median"] = rec["mstar"]
        rows.append(row)
    pd.DataFrame(rows).to_csv(csv_path, index=False, float_format="%.6g")


def write_by_m_csv(cells, sat, sig, csv_path):
    """Coverage at every M of the grid, one row per cell and M: the coverage with its binomial standard error, the median
    half-width and its ratio to HC1's (the ratio of the cell medians), and the cell's median M*. M_true is empty for
    two_hop and equilibrium, which have no criterion."""
    rows = []
    for rec in cells.to_dict("records"):
        n = rec["reps"]
        for name in M_GRID:
            cov = rec[f"cov_{name}"]
            rows.append({"graph": rec["graph"], "mech": rec["mech"], "p": rec["p"], "reps": n, "M_name": name,
                         "M": curvature(name, sat, sig), "is_M_true": name == TRUE_NAME.get(rec["mech"]),
                         "coverage": cov, "coverage_mcse": np.sqrt(cov * (1 - cov) / n),
                         "median_halfwidth": rec[f"hw_{name}"], "halfwidth_ratio_hc1": rec[f"hw_{name}"] / rec["hw_hc"],
                         "mstar_median": rec["mstar"]})
    pd.DataFrame(rows).to_csv(csv_path, index=False, float_format="%.6g")


def main(h9_dir, h6b_dir, csv_path=None, by_m_path=None):
    h = pd.concat([pd.read_csv(f"{h9_dir}/h9_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    m = h.merge(b[KEY + ["est_r1", "se_r1"]], on=KEY, how="inner", suffixes=("", "_b"), validate="one_to_one")
    print(f"replications with an H6b row: {len(m)} of {len(h)}")
    print(f"max |est_check| (v . y - REG-A estimate): {m.est_check.abs().max():.2e}")
    print(f"max |est_r1 - H6b est_r1|: {np.abs(m.est_r1 - m.est_r1_b).max():.2e}")

    sat = honest.shape_curvature("saturating")
    sig = honest.shape_curvature("sigmoid")
    print(f"\ncurvatures (gamma 1): saturating {sat:.4f}, sigmoid {sig:.4f}")
    true_m = {"linear": 0.0, "interaction": 0.0, "saturating": sat, "sigmoid": sig}
    print("\nCheck (a): |E[est | z] - truth| <= b1 * M_true on every replication (violations, per mechanism):")
    for mech in ("saturating", "sigmoid"):
        g = m[m.mech == mech]
        viol = int((g.cond_bias.abs() > g.b1 * true_m[mech] + 1e-9).sum())
        print(f"  {mech}: violations {viol} of {len(g)}; max |cond_bias| {g.cond_bias.abs().max():.4f}")
    print("Check (b): |E[est | z] - truth| on linear and interaction (max):")
    for mech in ("linear", "interaction"):
        print(f"  {mech}: {m[m.mech == mech].cond_bias.abs().max():.2e}")

    # Half-widths and breakdown per replication. crit is monotone, so each M is one root search per replication.
    se = m.se_r1.to_numpy()
    est = m.est_r1.to_numpy()
    b1 = m.b1.to_numpy()
    truth = m.truth.to_numpy()
    for name in M_GRID:
        M = curvature(name, sat, sig)
        hw = honest.crit(M * b1 / se) * se
        m[f"hw_{name}"] = hw
        m[f"cov_{name}"] = np.abs(est - truth) <= hw
    m["hw_hc"] = 1.96 * m.se_r1
    m["cov_hc"] = np.abs(est - truth) <= m.hw_hc
    m["mstar"] = honest.breakdown_curvature(est, se, b1)

    cells = m.groupby(CELL).agg(reps=("rep", "size"), cov_hc=("cov_hc", "mean"), mstar=("mstar", "median"),
                                hw_hc=("hw_hc", "median"),
                                **{f"cov_{k}": (f"cov_{k}", "mean") for k in M_GRID},
                                **{f"hw_{k}": (f"hw_{k}", "median") for k in M_GRID}).reset_index()
    if csv_path:
        write_cells_csv(cells, true_m, csv_path)
    if by_m_path:
        write_by_m_csv(cells, sat, sig, by_m_path)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)

    print(f"\nCoverage by curvature M, mechanism (share of the cells' replications, averaged over cells):")
    rows = []
    for mech in MECH_ORDER:
        g = m[m.mech == mech]
        row = {"mech": mech, "M_true": true_m.get(mech, np.nan), "HC1": g.cov_hc.mean()}
        row.update({k: g[f"cov_{k}"].mean() for k in M_GRID})
        rows.append(row)
    print(pd.DataFrame(rows).round(3).to_string(index=False))

    print("\nHalf-width ratio to HC1 at each M (median over the cells of each mechanism; the pre-registered M grid):")
    rows = []
    for mech in MECH_ORDER:
        c = cells[cells.mech == mech]
        row = {"mech": mech}
        row.update({k: (c[f"hw_{k}"] / c.hw_hc).median() for k in M_GRID})
        rows.append(row)
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    print("\nCells holding (coverage >= 0.93) at M_true, of the cells of each mechanism:")
    for mech in ("linear", "interaction", "saturating", "sigmoid"):
        c = cells[cells.mech == mech]
        name = "0" if true_m[mech] == 0 else ("sat" if mech == "saturating" else "sig")
        print(f"  {mech} (M = {true_m[mech]:.3f}): {int((c[f'cov_{name}'] >= COVERAGE).sum())} of {len(c)}"
              f"; HC1 holds {int((c.cov_hc >= COVERAGE).sum())}")

    print("\nHalf-width ratio to HC1 (median over cells, per mechanism) at M_true:")
    for mech in ("linear", "interaction", "saturating", "sigmoid"):
        mm = m[m.mech == mech]
        name = "0" if true_m[mech] == 0 else ("sat" if mech == "saturating" else "sig")
        print(f"  {mech}: {(mm[f'hw_{name}'] / mm.hw_hc).median():.2f}")

    print("\nBreakdown M* (median over replications, per mechanism; inf if the bound is zero and the estimate is outside):")
    print(m.groupby("mech").mstar.median().reindex(MECH_ORDER).round(3).to_string())

    print("\nCells (mechanism, p, degree graph): coverage at M = 0 (HC1), M_true, 0.5 M_true, and M*:")
    tab = cells.assign(M_true=lambda c: c.mech.map(true_m))
    cols = CELL + ["reps", "cov_hc", "cov_0", "cov_sat", "cov_sig", "cov_0.5*sat", "cov_0.5*sig", "mstar", "hw_hc",
                   "hw_sat", "hw_sig"]
    print(tab[cols].round(3).to_string(index=False))

    print("\nMisses at M_true (coverage below 0.93), by graph:")
    for mech in ("linear", "interaction", "saturating", "sigmoid"):
        c = cells[cells.mech == mech]
        name = "0" if true_m[mech] == 0 else ("sat" if mech == "saturating" else "sig")
        miss = c[c[f"cov_{name}"] < COVERAGE]
        print(f"  {mech}: " + (", ".join(f"{r.graph} p={r.p} ({r[f'cov_{name}']:.3f})" for _, r in miss.iterrows())
                                or "none"))
    print("\nNot applicable (response not a function of e1), coverage at M = 20 (no criterion):")
    for mech in ("two_hop", "equilibrium"):
        c = cells[cells.mech == mech]
        print(f"  {mech}: cells holding {int((c['cov_20'] >= COVERAGE).sum())} of {len(c)}; "
              f"median M* {c.mstar.median():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
