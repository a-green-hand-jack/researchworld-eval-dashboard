"""C2 diagnostic of the cells outside the 95% interval: z = (predicted - measured bias) / MC-SE by n, graph family, p, d_target, mechanism, and ER against the rest.
    python analysis/c2_z_by_n.py BIAS_PREDICTION.csv CELLS.parquet OUT.csv
Same cell set as c2_miss_sizes.py (mechanisms a-f, exact prediction, finite-n centring), MC-SE = half-width of the 95% interval of the measured bias / 1.96 (graph-draw
bootstrap). A prediction that is right and an MC-SE that is right give z with mean 0 and SD 1 in every group; SD > 1 in every group says the MC-SE is understated (draws per
cell, or an interval that omits part of the randomness), a mean different from 0 in particular groups says the predictor misses there. `se_of_mean` = SD / sqrt(cells); `z_mean_t` the
mean over its standard error (cells of a run share graph draws, so it is a guide, not a test). `sd_lo`, `sd_hi`: 95% interval of the SD of z by the chi-square rule for independent cells."""
import sys

import numpy as np
import pandas as pd
from scipy import stats


def main(src, cells, out):
    pb = pd.read_csv(src)
    k = pb[pb.exact & pb.mechanism.isin(list("abcdef"))].copy()
    c = pd.read_parquet(cells)
    meta = c.groupby("run_id").agg(n=("n", "first"), family=("graph", "first"), G=("G", "first"), R=("R", "first")).reset_index()
    k = k.merge(meta[["run_id", "n", "G", "R"]], on="run_id", how="left")
    se = (k.hi - k.lo) / (2 * 1.96)
    k["z"] = (k.pred_bias_finite_n - k.realised_bias) / se
    nom = pd.cut(k.n, [0, 2000, 5000, 1e9], labels=["1000", "3000", "10000"]).astype(str)     # nominal n (the realised mean n is a little below it: largest component)
    k["n_group"] = np.where(k.graph.isin(["Stanford3", "ego-Facebook"]), "real graph (n fixed)", nom)
    k["er_vs_rest"] = np.where(k.graph == "ER", "ER", "other")
    k["G_R"] = k.G.astype("Int64").astype(str) + "x" + k.R.astype("Int64").astype(str)
    rows = []
    for by, keys in (("all", None), ("n", ["n_group"]), ("graph", ["graph"]), ("p", ["p"]), ("d_target", ["d_target"]), ("mechanism", ["mechanism"]), ("ER_vs_rest", ["er_vs_rest"]),
                     ("draws G x R", ["G_R"]), ("n x ER_vs_rest", ["n_group", "er_vs_rest"]), ("n x graph", ["n_group", "graph"]), ("n x graph x d_target", ["n_group", "graph", "d_target"]), ("n x p=0.5", ["n_group", "p_half"]),
                     ("n x mechanism", ["n_group", "mechanism"])):
        k["p_half"] = np.where(k.p == 0.5, "p=0.5", "p!=0.5")
        groups = [("all", k)] if keys is None else [(" | ".join(map(str, g if isinstance(g, tuple) else (g,))), x) for g, x in k.groupby(keys)]
        for lv, x in groups:
            z = x.z.dropna()
            m = len(z)
            sd = float(z.std(ddof=1)) if m > 1 else np.nan
            lo = sd * np.sqrt((m - 1) / stats.chi2.ppf(.975, m - 1)) if m > 1 else np.nan
            hi = sd * np.sqrt((m - 1) / stats.chi2.ppf(.025, m - 1)) if m > 1 else np.nan
            rows.append(dict(by=by, level=lv, n_cells=m, z_mean=float(z.mean()), se_of_mean=sd / np.sqrt(m) if m > 1 else np.nan, z_mean_t=float(z.mean() / (sd / np.sqrt(m))) if m > 1 and sd > 0 else np.nan,
                             z_sd=sd, sd_lo=lo, sd_hi=hi, z_rms=float(np.sqrt((z ** 2).mean())), share_beyond_2_se=float((z.abs() > 2).mean()), share_beyond_1_96_se=float((z.abs() > 1.96).mean())))
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(*sys.argv[1:4])
