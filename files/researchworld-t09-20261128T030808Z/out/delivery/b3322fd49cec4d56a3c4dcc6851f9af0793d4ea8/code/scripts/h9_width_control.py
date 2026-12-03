"""H9 width-matched control (Brief rev. 18 request): HC1 inflated by a constant per cell, to the median width of H9 in that
cell, against H9 itself. Read-only on the runs; no new replications.

Usage: python3 scripts/h9_width_control.py H9_DIR H6B_DIR

Two curvatures are compared: M_true (the oracle curvature of the mechanism; saturating and sigmoid only, as in h9_check.py)
and M = 20 (every mechanism). For each cell the control interval is est_r1 +/- c 1.96 se_r1, with c the median H9
half-width of the cell divided by the median HC1 half-width, so the two have the same median width. The control is not
allowed the per-replication allowance of H9; that is the difference the Brief asks about. Bias-dominated cells are those
with |mean(est) - truth| >= SD of est over the replications (the H7 rule). Post hoc: the Brief requests this control after
the H9 run; it is not frozen and is labelled exploratory.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import honest  # noqa: E402
from h6b_check import GRAPHS, KEY  # noqa: E402
from h9_check import CELL, COVERAGE, MECH_ORDER, TRUE_NAME, curvature  # noqa: E402

CONTROL_CURVATURES = {"M_true": None, "20": "20"}


def main(h9_dir, h6b_dir):
    h = pd.concat([pd.read_csv(f"{h9_dir}/h9_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    m = h.merge(b[KEY + ["est_r1", "se_r1"]], on=KEY, how="inner", suffixes=("", "_b"), validate="one_to_one")
    print(f"replications with an H6b row: {len(m)} of {len(h)}")

    sat = honest.shape_curvature("saturating")
    sig = honest.shape_curvature("sigmoid")
    est = m.est_r1.to_numpy()
    se = m.se_r1.to_numpy()
    b1 = m.b1.to_numpy()
    truth = m.truth.to_numpy()
    m["hw_hc"] = 1.96 * se
    cell_bias = m.assign(err=est - truth).groupby(CELL)["err"]
    m["bias_dom"] = (cell_bias.transform("mean").abs() >= m.groupby(CELL)["est_r1"].transform("std")).to_numpy()

    for label, name_at in CONTROL_CURVATURES.items():
        print(f"\n=== curvature {label} ===")
        m["hw_h9"] = np.nan
        for mech in MECH_ORDER:
            g = (m.mech == mech).to_numpy()
            name = TRUE_NAME.get(mech) if name_at is None else name_at
            if name is None:
                continue
            M = curvature(name, sat, sig)
            m.loc[g, "hw_h9"] = honest.crit(M * b1[g] / se[g]) * se[g]
        m["cov_h9"] = np.abs(est - truth) <= m.hw_h9
        m["cov_hc"] = np.abs(est - truth) <= m.hw_hc
        m["c"] = m.groupby(CELL)["hw_h9"].transform("median") / m.groupby(CELL)["hw_hc"].transform("median")
        m["hw_ctrl"] = m.c * m.hw_hc
        m["cov_ctrl"] = np.abs(est - truth) <= m.hw_ctrl

        cells = m.dropna(subset=["hw_h9"]).groupby(CELL).agg(
            reps=("rep", "size"), bias_dom=("bias_dom", "first"), c=("c", "first"),
            cov_h9=("cov_h9", "mean"), cov_ctrl=("cov_ctrl", "mean"), cov_hc=("cov_hc", "mean")).reset_index()
        cells["h9_holds"] = cells.cov_h9 >= COVERAGE
        cells["ctrl_holds"] = cells.cov_ctrl >= COVERAGE
        cells["hc_holds"] = cells.cov_hc >= COVERAGE
        print("cells (mechanism rows); holds = coverage at least 0.93; bias-dominated cells in brackets")
        print(f"{'mech':<12}{'cells':>6}{'[bd]':>6}{'H9 holds':>10}{'ctrl holds':>12}{'HC1 holds':>11}"
              f"{'H9 cov':>9}{'ctrl cov':>10}{'ctrl/HC1 width':>16}")
        for mech in MECH_ORDER:
            c = cells[cells.mech == mech]
            if c.empty:
                continue
            bd = c[c.bias_dom]
            print(f"{mech:<12}{len(c):>6}{len(bd):>6}{int(c.h9_holds.sum()):>10}{int(c.ctrl_holds.sum()):>12}"
                  f"{int(c.hc_holds.sum()):>11}{c.cov_h9.mean():>9.3f}{c.cov_ctrl.mean():>10.3f}"
                  f"{c.c.median():>16.2f}")
        bd_all = cells[cells.bias_dom]
        print(f"bias-dominated cells, all mechanisms: {len(bd_all)}; H9 holds {int(bd_all.h9_holds.sum())}, "
              f"width-matched control holds {int(bd_all.ctrl_holds.sum())}, HC1 holds {int(bd_all.hc_holds.sum())}")
        print(f"H9 holds where the control does not: {int((cells.h9_holds & ~cells.ctrl_holds).sum())}; "
              f"the control holds where H9 does not: {int((~cells.h9_holds & cells.ctrl_holds).sum())}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
