"""H9 breakdown against the cell's own bias (pre-registration rev. 10, exploratory). Read-only on the runs.

Usage: python3 scripts/h9_mstar_scatter.py H6B_DIR H9_CELLS [CSV_PATH]

H6B_DIR holds the H6b rows (est_r1, se_r1, truth); H9_CELLS is the per-cell table of h9_check.py (its median M* per cell).
Per cell: the bias of est_r1, its design SD and its median HC1 SE, with the bias scaled by each. With CSV_PATH the cells
are written there. Printed: Spearman correlations of the cell median M* with |bias| / SE and with |bias| / SD, per
mechanism, so the scatter can be read against the mechanism that produces the bias.
"""

import sys

import numpy as np
import pandas as pd
from scipy import stats

from h6b_check import GRAPHS  # noqa: E402

CELL = ["graph", "mech", "p"]
MECH_ORDER = ("linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium")


def main(h6b_dir, h9_cells, csv_path=None):
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    rows = []
    for key, g in b.groupby(CELL):
        err = g.est_r1 - g.truth
        sd = g.est_r1.std(ddof=1)
        se = g.se_r1.median()
        rows.append({"graph": key[0], "mech": key[1], "p": key[2], "reps": len(g), "bias": err.mean(), "sd": sd,
                     "se_median": se, "bias_over_se": abs(err.mean()) / se, "bias_over_sd": abs(err.mean()) / sd})
    c = pd.DataFrame(rows)
    h = pd.read_csv(h9_cells)
    c = c.merge(h[CELL + ["mstar_median"]], on=CELL, validate="one_to_one")
    if csv_path:
        c.to_csv(csv_path, index=False, float_format="%.6g")

    print(f"Cell median M* against the cell's own bias ({len(c)} cells, {len(GRAPHS)} degree graphs, p in each cell)")
    print(f"{'mech':<13}{'cells':>6}{'median M*':>11}{'median |bias|/SE':>18}{'median |bias|/SD':>18}"
          f"{'rho(M*, |bias|/SE)':>21}{'rho(M*, |bias|/SD)':>21}")
    for mech in MECH_ORDER:
        g = c[c.mech == mech]
        m = g.mstar_median.to_numpy()
        finite = np.isfinite(m)
        r_se = stats.spearmanr(m[finite], g.bias_over_se.to_numpy()[finite]).correlation
        r_sd = stats.spearmanr(m[finite], g.bias_over_sd.to_numpy()[finite]).correlation
        print(f"{mech:<13}{len(g):>6}{np.median(m[finite]):>11.3f}{g.bias_over_se.median():>18.3f}"
              f"{g.bias_over_sd.median():>18.3f}{r_se:>21.3f}{r_sd:>21.3f}")
    print(f"\nAll cells: rho(M*, |bias|/SE) = {stats.spearmanr(c.mstar_median, c.bias_over_se).correlation:.3f}; "
          f"rho(M*, |bias|/SD) = {stats.spearmanr(c.mstar_median, c.bias_over_sd).correlation:.3f}")
    print(f"Cells with infinite M* (bound zero and estimate outside the interval): {int((~np.isfinite(c.mstar_median)).sum())}")
    print(f"Cells with M* = 0 (HC1 interval already includes zero): {int((c.mstar_median == 0).sum())}")
    return c


if __name__ == "__main__":
    main(*sys.argv[1:4])
