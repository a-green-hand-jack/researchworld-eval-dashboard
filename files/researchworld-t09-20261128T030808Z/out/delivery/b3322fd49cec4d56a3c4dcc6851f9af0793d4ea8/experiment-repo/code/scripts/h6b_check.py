"""H6b: interference-range spread, beside the frozen H6 interval (pre-registration rev. 8).

Usage: python3 scripts/h6b_check.py DEGREE_DIR H6B_DIR

Working estimator REG-A on range 1 (the degree cell's REG-A, se_r1 its HC1 SE). Spread delta_b: the largest minus the
smallest of the REG-A estimates on range 1, 1+2 and 1+2+3 walk lengths, on the same draw. Flag F_b = 1 if delta_b >
c_b se_r1, where c_b is the 0.95 quantile of delta_b / se_r1 over the linear-mechanism cells at sigma 1 (every degree
graph and p; the threshold is set from those cells only). Bias-aware interval: est_r1 +/- (1.96 se_r1 + delta_b). H6b
holds on a cell if its coverage is at least 0.93. H6 (scripts/h6_check.py, the same cells) is reported beside it.
A variant is silent on a cell if no replication is flagged and the cell misses 0.93.
"""

import sys

import numpy as np
import pandas as pd

from h6_check import CRIT, H6_COVERAGE, cell_table

GRAPHS = ("rr_d5_n2000", "er_d5_n2000", "rr_d10_n2000", "er_d10_n2000", "rr_d20_n2000", "er_d20_n2000",
          "rr_d40_n2000", "er_d40_n2000", "rr_d80_n2000", "er_d80_n2000")
FLAG_QUANTILE = 0.95
KEY = ["graph", "mech", "p", "gamma", "sigma", "rep"]


def main(degree_dir, h6b_dir):
    deg = pd.concat([pd.read_csv(f"{degree_dir}/degree_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    deg = deg[(deg.sigma == 1.0) & (deg.design == "bernoulli")]
    h6 = cell_table(deg)
    b = pd.concat([pd.read_csv(f"{h6b_dir}/h6b_{g}.csv.gz") for g in GRAPHS], ignore_index=True)
    reg = deg[deg.method == "REG-A"][KEY + ["est", "se_hc"]]
    m = b.merge(reg, on=KEY, how="inner", validate="one_to_one")
    print(f"replications merged with the degree REG-A estimates: {len(m)} of {len(b)}")
    print(f"max |est_r1 - REG-A est| {np.abs(m.est_r1 - m.est).max():.2e};  "
          f"max |se_r1 - REG-A se_hc| {np.abs(m.se_r1 - m.se_hc).max():.2e} (both must be ~0)")
    est = m[["est_r1", "est_r2", "est_r3"]].to_numpy()
    m["spread"] = est.max(axis=1) - est.min(axis=1)
    m["ratio"] = m.spread / m.se_r1
    lin = m[m.mech == "linear"]
    c_b = float(np.nanquantile(lin.ratio, FLAG_QUANTILE))
    print(f"flag threshold c_b = {c_b:.4f} (the {FLAG_QUANTILE} quantile of spread / se_r1 over linear cells, "
          f"{len(lin)} replications)")
    m["flag_b"] = m.spread > c_b * m.se_r1
    m["cov_hc"] = (m.est_r1 - m.truth).abs() <= CRIT * m.se_r1
    m["cov_b"] = (m.est_r1 - m.truth).abs() <= CRIT * m.se_r1 + m.spread
    cells = m.groupby(["graph", "mech", "p"]).agg(reps=("rep", "size"), mean_spread=("spread", "mean"),
                                                  cov_hc=("cov_hc", "mean"), cov_b=("cov_b", "mean"),
                                                  flag_b=("flag_b", "mean")).reset_index()
    cells["holds_b"] = cells.cov_b >= H6_COVERAGE
    h6c = h6[["graph", "mech", "p", "cov_hc", "cov_ba", "flag_rate", "h6_holds"]].rename(
        columns={"cov_hc": "cov_hc_h6", "cov_ba": "cov_h6", "flag_rate": "flag_h6", "h6_holds": "holds_h6"})
    out = cells.merge(h6c, on=["graph", "mech", "p"], how="left", validate="one_to_one")
    out["silent_h6"] = (out.flag_h6 == 0) & ~out.holds_h6
    out["silent_b"] = (out.flag_b == 0) & ~out.holds_b
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print("\nCells (sigma 1, gamma 1, Bernoulli); H6 from scripts/h6_check.py, H6b from this variant:")
    print(out.round(3).to_string(index=False))
    print(f"\nH6 holds on {int(out.holds_h6.sum())} of {len(out)} cells; H6b holds on {int(out.holds_b.sum())} of "
          f"{len(out)} (coverage >= {H6_COVERAGE})")
    by_mech = out.groupby("mech").agg(cells=("p", "size"), holds_h6=("holds_h6", "sum"), holds_b=("holds_b", "sum"),
                                      silent_h6=("silent_h6", "sum"), silent_b=("silent_b", "sum"),
                                      min_cov_h6=("cov_h6", "min"), min_cov_b=("cov_b", "min"),
                                      mean_flag_h6=("flag_h6", "mean"), mean_flag_b=("flag_b", "mean"))
    print("\nBy mechanism (silent: no replication flagged and the cell misses 0.93):")
    print(by_mech.round(3).to_string())
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
