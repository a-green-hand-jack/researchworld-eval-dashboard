"""C4: break-even spillover share at d = 5 with the two extra shares s = 0.02, 0.05 (run lowshare_SBM_n3000_d5_p0.5, same settings as fine_SBM_n3000_d5_p0.5),
which uncensors the s* that is at the first grid point (0.1) on the fine grid.
    python analysis/c4_lowshare.py LOWDIR OUT.csv
LOWDIR holds make_cells.py output (cells.parquet, ratios.parquet) for the two d = 5 runs. s* is computed as in claims.c4_breakeven, the first s at which
Chin falls below DM stays below, linear interpolation, over s in {0.02, 0.05, 0.1, ..., 0.9}; the two runs are independent draws."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import claims  # noqa: E402


def main(low, out):
    r = pd.read_parquet(os.path.join(low, "ratios.parquet"))
    c = pd.read_parquet(os.path.join(low, "cells.parquet"))
    for x in (r, c):                                           # one run for the break-even routine
        x["run_id"] = "fine_SBM_n3000_d5_p0.5"
    t = claims.c4_breakeven(r, c)
    # the log ratio at the two new shares, for the record
    k = r[(r.estimator == "chin") & (r.mechanism != "0") & (r.s.isin([0.02, 0.05, 0.1]))][["sigma", "mechanism", "s", "log_ratio", "log_ratio_lo", "log_ratio_hi"]]
    t.to_csv(out, index=False)
    k.sort_values(["sigma", "mechanism", "s"]).to_csv(out.replace(".csv", "_logratios.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
