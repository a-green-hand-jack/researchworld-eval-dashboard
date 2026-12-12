"""C2 (P2) reporting: within-mechanism R2 of the exact prediction, the cells outside the Monte Carlo interval by mechanism / n / graph / d, and the
bound check |exact population bias| / (s * 0.5 * M_true * ((1-p)^2 + p^2)) where M_true = max |h''| of the response in the treated fraction is known.
    python analysis/c2_r2_bound.py BIAS_PREDICTION.csv OUT_PREFIX
writes OUT_PREFIX_r2.csv, OUT_PREFIX_outside.csv, OUT_PREFIX_bound.csv. Population: the exact-prediction set (mechanisms (a)-(f), s > 0)
with the finite-n prediction `pred_bias_finite_n` as the prediction; `exact` rows only. The bound check is defined for the smooth responses of one variable
(c) and (g) (M_true = kappa^2 / (1 - exp(-kappa)), at f = 0 for (c) and f = 1 for (g)); (a), (b), (f) are linear in f given z (M_true = 0, so the bound is zero and any bias
comes from degree dispersion or the interaction, not curvature in f), (d) has no bounded second derivative and (e) is not a function of f."""
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from gate import mech  # noqa: E402


def r2(y, p):
    ss = ((y - y.mean()) ** 2).sum()
    return float(1 - ((y - p) ** 2).sum() / ss) if ss > 0 else np.nan


def main(src, prefix):
    bp = pd.read_csv(src)
    af = bp[bp.mechanism.isin(list("abcdef")) & (bp.s > 0) & bp.exact].copy()
    af["n"] = [m.group(1) if (m := re.search(r"_n(\d+)", r)) else "real graph (fixed n)" for r in af.run_id]
    af["baseline"] = ["degree-correlated" if "_deg" in r else "community-correlated" if "_comm" in r else "iid" for r in af.run_id]
    af["inside"] = (af.pred_bias_finite_n >= af.lo) & (af.pred_bias_finite_n <= af.hi)
    af["inside_pop"] = (af.pred_bias >= af.lo) & (af.pred_bias <= af.hi)
    rows = []
    for m, k in list(af.groupby("mechanism")) + [("a-f", af)]:
        y = k.realised_bias.values
        rows.append(dict(mechanism=m, n_cells=len(k), r2_bias_finite_n=r2(y, k.pred_bias_finite_n.values), r2_bias_population=r2(y, k.pred_bias.values),
                         r2_log_abs_bias_finite_n=r2(np.log(np.abs(y) + 0.01), np.log(np.abs(k.pred_bias_finite_n.values) + 0.01)),
                         sd_realised_bias=float(y.std()), rmse_miss=float(np.sqrt(((y - k.pred_bias_finite_n.values) ** 2).mean())),
                         share_inside_finite_n=float(k.inside.mean()), share_inside_population=float(k.inside_pop.mean())))
    pd.DataFrame(rows).to_csv(prefix + "_r2.csv", index=False)
    out = af[~af.inside]
    comp = []
    for by in ("mechanism", "n", "graph", "d_target", "p", "baseline"):
        a = af.groupby(by).size().rename("cells")
        b = out.groupby(by).size().rename("outside")
        t = pd.concat([a, b], axis=1).fillna(0).reset_index().rename(columns={by: "level"})
        t.insert(0, "by", by)
        t["share_outside"] = t.outside / t.cells
        t["share_of_all_outside"] = t.outside / len(out)
        comp.append(t.assign(level=t.level.astype(str)))
    pd.concat(comp).to_csv(prefix + "_outside.csv", index=False)
    kap = mech.KAPPA
    M = kap ** 2 / (1 - np.exp(-kap))
    rows = []
    for m in ("c", "g"):
        k = bp[(bp.mechanism == m) & (bp.s > 0) & bp.exact]
        bound = k.s * 0.5 * M * ((1 - k.p) ** 2 + k.p ** 2)
        ratio = np.abs(k.pred_bias) / bound
        rows.append(dict(mechanism=m, n_cells=len(k), M_true=float(M), median_ratio=float(ratio.median()), max_ratio=float(ratio.max()),
                         share_ratio_le_1=float((ratio <= 1 + 1e-9).mean()), median_ratio_realised=float((np.abs(k.realised_bias) / bound).median())))
    pd.DataFrame(rows).to_csv(prefix + "_bound.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
