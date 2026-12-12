"""C2: size of the misses |predicted - measured bias| in Monte Carlo standard errors, by mechanism, against the bound fixed in the Outline (rev. 14):
supported if the median is <= 1 MC-SE and the 90th percentile <= 3, with no mechanism whose median exceeds 2; refuted if the median exceeds 1 or a mechanism is patterned beyond 2.
    python analysis/c2_miss_sizes.py BIAS_PREDICTION.csv OUT.csv
MC-SE = half-width of the 95% interval of the measured bias (graph-draw bootstrap, analysis/agg.py) / 1.96. Cell set: the one the report quotes, mechanisms (a)-(f) on
every cell with an exact prediction (fine p grid of (c) included; null column and (g) excluded). Both the population-OLS and the finite-n prediction."""
import sys

import numpy as np
import pandas as pd


def main(src, out):
    pb = pd.read_csv(src)
    k = pb[pb.exact & pb.mechanism.isin(list("abcdef"))].copy()
    se = (k.hi - k.lo) / (2 * 1.96)
    rows = []
    for nm, col in (("population OLS", "pred_bias"), ("finite-n centring", "pred_bias_finite_n")):
        k["z"] = (k.realised_bias - k[col]) / se                         # signed: measured minus predicted
        for m, g in list(k.groupby("mechanism")) + [("all a-f", k)]:
            a = g.z.abs()
            rows.append(dict(prediction=nm, mechanism=m, n_cells=len(g), median_abs_miss_se=a.median(), p90_abs_miss_se=a.quantile(.9), max_abs_miss_se=a.max(),
                             share_within_1_96_se=(a <= 1.96).mean(), share_beyond_2_se=(a > 2).mean(), share_beyond_3_se=(a > 3).mean(), median_signed_miss_se=g.z.median(), mean_signed_miss_se=g.z.mean()))
    t = pd.DataFrame(rows)
    allr = t[t.mechanism == "all a-f"].set_index("prediction")
    permech = t[t.mechanism != "all a-f"].groupby("prediction").median_abs_miss_se.max()
    t["bound_median_le_1"] = t.prediction.map(allr.median_abs_miss_se <= 1)
    t["bound_p90_le_3"] = t.prediction.map(allr.p90_abs_miss_se <= 3)
    t["bound_no_mechanism_median_gt_2"] = t.prediction.map(permech <= 2)
    t.to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
