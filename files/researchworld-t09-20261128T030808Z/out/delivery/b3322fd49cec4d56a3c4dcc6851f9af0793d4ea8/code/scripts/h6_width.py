"""H6b width beside H6 and HC1, by mechanism and by degree group (pre-registration rev. 8). Read-only on the runs.

Usage: python3 scripts/h6_width.py DEGREE_DIR H6B_DIR

Sigma 1, gamma 1, Bernoulli, all ten degree graphs. Half-width per replication: HC1 1.96 se_hc; H6 1.96 se_hc + |REG-Q -
REG-A|; H6b 1.96 se_r1 + spread (the spread of scripts/h6b_check.py). Per cell the median over replications; the tables
average the cell medians over the cells of each mechanism and degree group (d5 and d10 against d20 and above). The ratios
are of those averages. A cell misses when H6b coverage is below 0.93. The degree of each graph is its d in the name.
"""

import sys

import numpy as np
import pandas as pd

from h6_check import CRIT, H6_COVERAGE
from h6b_check import GRAPHS, KEY

CELL = ["graph", "mech", "p"]


def main(degree_dir, h6b_dir):
    deg = pd.concat([pd.read_csv(f"{degree_dir}/degree_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    deg = deg[(deg.sigma == 1.0) & (deg.design == "bernoulli")]
    a = deg[deg.method == "REG-A"][KEY + ["est", "se_hc", "truth"]]
    q = deg[deg.method == "REG-Q"][KEY + ["est"]].rename(columns={"est": "est_q"})
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    b = b[KEY + ["est_r1", "se_r1", "est_r2", "est_r3"]]
    m = a.merge(q, on=KEY, how="inner", validate="one_to_one").merge(b, on=KEY, how="inner", validate="one_to_one")
    print(f"replications merged: {len(m)} (degree REG-A and REG-Q with the H6b rows)")
    est = m[["est_r1", "est_r2", "est_r3"]].to_numpy()
    m["spread"] = est.max(axis=1) - est.min(axis=1)
    m["hw_hc"] = CRIT * m.se_hc
    m["hw_h6"] = CRIT * m.se_hc + (m.est_q - m.est).abs()
    m["hw_h6b"] = CRIT * m.se_r1 + m.spread
    m["sp_se"] = m.spread / m.se_r1
    m["cov_b"] = (m.est_r1 - m.truth).abs() <= m.hw_h6b
    m["d"] = m.graph.str.extract(r"_d(\d+)_", expand=False).astype(int)
    m["group"] = np.where(m.graph.str.contains(r"_d(?:5|10)_"), "d5/d10", "d20+")
    cell = m.groupby(CELL + ["group", "d"]).agg(reps=("rep", "size"), hw_hc=("hw_hc", "median"),
                                                hw_h6=("hw_h6", "median"), hw_h6b=("hw_h6b", "median"),
                                                sp_se=("sp_se", "median"), cov_b=("cov_b", "mean")).reset_index()
    cell["holds_b"] = cell.cov_b >= H6_COVERAGE
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    both = pd.concat([cell, cell.assign(group="all")], ignore_index=True)
    s = both.groupby(["mech", "group"]).agg(cells=("p", "size"), hc1=("hw_hc", "mean"), h6=("hw_h6", "mean"),
                                            h6b=("hw_h6b", "mean"), holds_b=("holds_b", "sum"))
    s["h6b/h6"] = s.h6b / s.h6
    s["h6b/hc1"] = s.h6b / s.hc1
    print("\nMean over cells of the cell-median half-width (sigma 1, gamma 1, Bernoulli):")
    print(s.round(3).to_string())
    g = cell.groupby(["group"]).agg(cells=("p", "size"), holds_b=("holds_b", "sum"))
    print("\nH6b holds by degree group:")
    print(g.to_string())
    by_graph = cell.groupby(["d", "graph"]).agg(cells=("p", "size"), misses=("holds_b", lambda x: int((~x).sum())),
                                                min_cov_b=("cov_b", "min"), hw_hc=("hw_hc", "mean"),
                                                hw_h6b=("hw_h6b", "mean"))
    print("\nH6b misses by graph (cells below 0.93):")
    print(by_graph.round(3).to_string())
    miss = cell[~cell.holds_b]
    print(f"\nH6b misses: {len(miss)} cells; by mechanism: {miss.mech.value_counts().to_dict()}; "
          f"by graph degree: {miss.d.value_counts().sort_index().to_dict()}")
    print(miss[["graph", "mech", "p", "cov_b", "hw_hc", "hw_h6b", "sp_se"]].round(3).to_string(index=False))
    print(f"\nspread / se_r1 per cell (median over replications): misses {miss.sp_se.median():.2f}, cells that hold {cell[cell.holds_b].sp_se.median():.2f}")
    print(f"HC1 half-width per cell: misses {miss.hw_hc.min():.3f} to {miss.hw_hc.max():.3f}; all cells {cell.hw_hc.min():.3f} to {cell.hw_hc.max():.3f}")
    return s


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
