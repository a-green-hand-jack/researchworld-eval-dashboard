"""H6: the frozen bias-aware interval against the HC interval, at sigma 1 (pre-registration rev. 7).

Usage: python3 scripts/h6_check.py FILE [FILE ...]   (suite files, e.g. results/main/*.csv.gz, results/degree/*.csv.gz)

Working estimator REG-A with HC1 standard error se_A; bias proxy delta = pooled REG-Q estimate minus REG-A on the same
draw. Flag F = 1 if |delta| > 1.96 se_A. Bias-aware interval: REG-A estimate +/- (1.96 se_A + |delta|). Per cell: the
coverage of the HC interval and of the bias-aware interval, the flag rate, and whether H6 holds on the cell (bias-aware
coverage >= 0.93). Cells with sigma != 1 are not read here.
"""

import sys

import numpy as np
import pandas as pd

CRIT = 1.96
H6_COVERAGE = 0.93
CELL = ["graph", "design", "sigma", "mech", "p", "gamma", "cluster_set"]


def cell_table(df):
    a = df[df.method == "REG-A"].set_index(CELL + ["rep"])
    q = df[df.method == "REG-Q"].set_index(CELL + ["rep"])
    m = a[["est", "se_hc", "truth"]].join(q[["est"]], rsuffix="_Q", how="inner").dropna()
    m["delta"] = m.est_Q - m.est
    m["flag"] = m.delta.abs() > CRIT * m.se_hc
    m["cov_hc"] = (m.est - m.truth).abs() <= CRIT * m.se_hc
    m["cov_ba"] = (m.est - m.truth).abs() <= CRIT * m.se_hc + m.delta.abs()
    m["err"] = m.est - m.truth
    out = m.groupby(CELL).agg(reps=("est", "size"), bias=("err", "mean"), cov_hc=("cov_hc", "mean"),
                              cov_ba=("cov_ba", "mean"), flag_rate=("flag", "mean"),
                              mean_abs_delta=("delta", lambda x: float(np.mean(np.abs(x)))))
    out["h6_holds"] = out.cov_ba >= H6_COVERAGE
    return out.reset_index()


def main(files):
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df = df[df.sigma == 1.0]
    out = cell_table(df)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print(out.round(4).to_string(index=False))
    print(f"\nH6 holds on {int(out.h6_holds.sum())} of {len(out)} cells (bias-aware coverage >= {H6_COVERAGE})")
    miss = out[(~out.h6_holds)]
    print(f"cells below {H6_COVERAGE} with the bias-aware interval: {len(miss)}; flagged in none: "
          f"{int((miss.flag_rate == 0).sum())}")
    by_mech = out.groupby("mech").agg(cells=("reps", "size"), holds=("h6_holds", "sum"),
                                      min_cov_ba=("cov_ba", "min"), min_cov_hc=("cov_hc", "min"),
                                      mean_flag_rate=("flag_rate", "mean"))
    print("\nBy mechanism:")
    print(by_mech.round(3).to_string())
    return out


if __name__ == "__main__":
    main(sys.argv[1:])
