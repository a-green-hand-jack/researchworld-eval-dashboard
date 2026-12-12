"""H3: does cluster randomization help the regression GATE estimator? Contrasts every design with Bernoulli(0.5)
cell by cell (same graph instances, same outcome, same estimator) from the E4 cell summary.
Writes results/summary/E4_design_contrast.csv. Ratios are design / bern_0.5; |rbias| and rsd are relative to |tau|.
Usage: python code/analysis/designs.py [results/summary/E4_cells.csv]"""
import os
import sys

import numpy as np
import pandas as pd

KEY = ["graph", "g_K", "g_mix", "g_beta", "o_shape", "est"]


def main(path="results/summary/E4_cells.csv"):
    c = pd.read_csv(path)
    key = [k for k in KEY if k in c]
    base = c[c.design == "bern_0.5"].set_index(key)
    rows = []
    for dsg, d in c.groupby("design"):
        if dsg == "bern_0.5":
            continue
        d = d.set_index(key)
        j = d.join(base, rsuffix="_b", how="inner")
        out = pd.DataFrame(dict(
            design=dsg,
            rrmse=j.rrmse, rrmse_b=j.rrmse_b, rrmse_ratio=j.rrmse / j.rrmse_b,
            absbias=j.rbias.abs(), absbias_b=j.rbias_b.abs(),
            rsd=j.rsd, rsd_b=j.rsd_b, rsd_ratio=j.rsd / j.rsd_b,
            cover_hc=j.cover_hc, cover_hc_b=j.cover_hc_b, cover_cl=j.cover_cl, cover_cl_b=j.cover_cl_b))
        rows.append(out.reset_index())
    R = pd.concat(rows, ignore_index=True)
    R.to_csv(os.path.join(os.path.dirname(path), "E4_design_contrast.csv"), index=False)
    return R


if __name__ == "__main__":
    R = main(*sys.argv[1:])
    pd.set_option("display.width", 200); pd.set_option("display.max_rows", 300)
    R = R[R.est.isin(["dm", "reg_frac", "reg_sel", "oracle", "ht1.0"])]
    print(R.groupby(["design", "est"])[["rrmse_ratio", "rsd_ratio", "absbias", "absbias_b", "cover_hc", "cover_cl"]]
          .median().round(2))
