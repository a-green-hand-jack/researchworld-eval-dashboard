"""H6c: the noise-adjusted spread beside H6 and H6b (pre-registration rev. 9). Read-only on the runs.

Usage: python3 scripts/h6c_check.py DEGREE_DIR H6B_DIR H6C_DIR [CSV_PATH]

With CSV_PATH, the cell table is also written there in long form: one row per cell and interval (HC1, H6, H6b, H6c), with
coverage and its binomial standard error, the median half-width and its ratio to HC1. The per-cell medians and coverages
are the same quantities scripts/h6_width.py averages by mechanism, so the two agree on the widths.
Sigma 1, gamma 1, Bernoulli, the ten n = 2000 degree graphs (300 cells). Working estimator REG-A on range 1, est_r1 with
HC1 SE se_r1. Spread delta_b = largest minus smallest of the range 1, 1+2, 1+2+3 estimates. Intervals: H6 est_r1 +/-
(1.96 se_hc + |REG-Q - REG-A|) (scripts/h6_check.py); H6b est_r1 +/- (1.96 se_r1 + delta_b); H6c est_r1 +/- (1.96 se_r1 +
delta~), delta~ = max(0, delta_b - 1.96 se_diff), se_diff from H6C_DIR. A cell holds if its coverage is at least 0.93.
Widths: per cell the median half-width over replications; the tables average the cell medians over the cells of each
mechanism and degree group (d5 and d10 against d20 and above), and the ratios are of those averages. The first lines
check that H6C_DIR reproduces the H6B_DIR rows.
"""

import sys

import numpy as np
import pandas as pd

from h6_check import CRIT, H6_COVERAGE, cell_table
from h6b_check import GRAPHS, KEY

CELL = ["graph", "mech", "p"]
REPRO = ["est_r1", "se_r1", "est_r2", "est_r3"]
INTERVALS = {"HC1": ("cov_hc", "hw_hc"), "H6": ("cov_ba", "hw_h6"), "H6b": ("cov_h6b", "hw_h6b"),
             "H6c": ("cov_h6c", "hw_h6c")}


def write_cells_csv(cell, csv_path):
    """The cell table in long form: one row per cell and interval, its coverage with the binomial standard error, the
    median half-width and the ratio of that half-width to HC1's. holds: coverage at least 0.93."""
    rows = []
    for rec in cell.to_dict("records"):
        for name, (cov_col, hw_col) in INTERVALS.items():
            cov, n = rec[cov_col], rec["reps"]
            rows.append({"graph": rec["graph"], "mech": rec["mech"], "p": rec["p"], "interval": name, "reps": n,
                         "coverage": cov, "coverage_mcse": np.sqrt(cov * (1 - cov) / n),
                         "median_halfwidth": rec[hw_col], "halfwidth_ratio_hc1": rec[hw_col] / rec["hw_hc"],
                         "holds": cov >= H6_COVERAGE})
    pd.DataFrame(rows).to_csv(csv_path, index=False, float_format="%.6g")


def main(degree_dir, h6b_dir, h6c_dir, csv_path=None):
    deg = pd.concat([pd.read_csv(f"{degree_dir}/degree_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    deg = deg[(deg.sigma == 1.0) & (deg.design == "bernoulli")]
    h6 = cell_table(deg)[CELL + ["cov_ba"]]
    a = deg[deg.method == "REG-A"][KEY + ["est", "se_hc", "truth"]]
    q = deg[deg.method == "REG-Q"][KEY + ["est"]].rename(columns={"est": "est_q"})
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    c = pd.concat([pd.read_csv(f"{h6c_dir}/h6c_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    rep = c.merge(b, on=KEY, how="inner", suffixes=("", "_b"), validate="one_to_one")
    print(f"replications with an H6b row: {len(rep)} of {len(c)}")
    for col in REPRO:
        print(f"max |{col} - H6b {col}| {np.abs(rep[col] - rep[col + '_b']).max():.2e} (stored to 6 significant digits)")
    m = a.merge(q, on=KEY, how="inner", validate="one_to_one").merge(
        c[KEY + REPRO + ["se_diff"]], on=KEY, how="inner", validate="one_to_one")
    est = m[["est_r1", "est_r2", "est_r3"]].to_numpy()
    m["spread"] = est.max(axis=1) - est.min(axis=1)
    m["delta_c"] = np.maximum(0.0, m.spread - CRIT * m.se_diff)
    m["hw_hc"] = CRIT * m.se_hc
    m["hw_h6"] = CRIT * m.se_hc + (m.est_q - m.est).abs()
    m["hw_h6b"] = CRIT * m.se_r1 + m.spread
    m["hw_h6c"] = CRIT * m.se_r1 + m.delta_c
    m["cov_hc"] = (m.est_r1 - m.truth).abs() <= m.hw_hc
    m["cov_h6b"] = (m.est_r1 - m.truth).abs() <= m.hw_h6b
    m["cov_h6c"] = (m.est_r1 - m.truth).abs() <= m.hw_h6c
    m["zero_c"] = m.delta_c == 0
    m["d"] = m.graph.str.extract(r"_d(\d+)_", expand=False).astype(int)
    m["group"] = np.where(m.graph.str.contains(r"_d(?:5|10)_"), "d5/d10", "d20+")
    cell = m.groupby(CELL + ["group", "d"]).agg(reps=("rep", "size"), hw_hc=("hw_hc", "median"),
                                                hw_h6=("hw_h6", "median"), hw_h6b=("hw_h6b", "median"),
                                                hw_h6c=("hw_h6c", "median"), cov_hc=("cov_hc", "mean"),
                                                cov_h6b=("cov_h6b", "mean"), cov_h6c=("cov_h6c", "mean"),
                                                zero_c=("zero_c", "mean")).reset_index()
    cell = cell.merge(h6, on=CELL, how="left", validate="one_to_one")
    cell["holds_h6"] = cell.cov_ba >= H6_COVERAGE
    cell["holds_b"] = cell.cov_h6b >= H6_COVERAGE
    cell["holds_c"] = cell.cov_h6c >= H6_COVERAGE
    if csv_path:
        write_cells_csv(cell, csv_path)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print("\nCells (sigma 1, gamma 1, Bernoulli):")
    print(cell[CELL + ["cov_ba", "cov_h6b", "cov_h6c", "hw_hc", "hw_h6", "hw_h6b", "hw_h6c", "zero_c"]]
          .round(3).to_string(index=False))
    print(f"\nholds (coverage >= {H6_COVERAGE}) of {len(cell)} cells: H6 {int(cell.holds_h6.sum())}, "
          f"H6b {int(cell.holds_b.sum())}, H6c {int(cell.holds_c.sum())}")
    both = pd.concat([cell, cell.assign(group="all")], ignore_index=True)
    s = both.groupby(["mech", "group"]).agg(cells=("p", "size"), holds_h6=("holds_h6", "sum"),
                                            holds_b=("holds_b", "sum"), holds_c=("holds_c", "sum"),
                                            hc1=("hw_hc", "mean"), h6=("hw_h6", "mean"), h6b=("hw_h6b", "mean"),
                                            h6c=("hw_h6c", "mean"), zero_c=("zero_c", "mean"))
    s["h6c/hc1"] = s.h6c / s.hc1
    s["h6c/h6"] = s.h6c / s.h6
    s["h6c/h6b"] = s.h6c / s.h6b
    print("\nBy mechanism and degree group (half-widths: means of cell medians; zero_c: share of replications with delta~ = 0):")
    print(s.round(3).to_string())
    g = both.groupby("group").agg(cells=("p", "size"), holds_h6=("holds_h6", "sum"), holds_b=("holds_b", "sum"),
                                  holds_c=("holds_c", "sum"))
    print("\nHolds by degree group:")
    print(g.to_string())
    by_graph = cell.groupby(["d", "graph"]).agg(cells=("p", "size"), misses_c=("holds_c", lambda x: int((~x).sum())),
                                                min_cov_c=("cov_h6c", "min"), hw_h6c=("hw_h6c", "mean"),
                                                hw_h6b=("hw_h6b", "mean"), hw_hc=("hw_hc", "mean"))
    print("\nH6c misses by graph:")
    print(by_graph.round(3).to_string())
    miss = cell[~cell.holds_c]
    print(f"\nH6c misses: {len(miss)} cells; by mechanism: {miss.mech.value_counts().to_dict()}")
    print(miss[["graph", "mech", "p", "cov_h6c", "hw_hc", "hw_h6c", "zero_c"]].round(3).to_string(index=False))
    return s


if __name__ == "__main__":
    main(*sys.argv[1:5])
