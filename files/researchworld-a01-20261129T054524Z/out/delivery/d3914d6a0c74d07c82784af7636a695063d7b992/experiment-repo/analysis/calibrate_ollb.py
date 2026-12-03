"""Calibrate the achievable per-benchmark uplift from fine-tunes of models that are on the board.

A pair is a child row of the main slice (not merged, not flagged, on the hub; merges excluded, since a merge is
not a fine-tune of its base) whose `Base Model` is the fullname of another row of the board (the parent may be any
row, so that it is found). Gain = child score minus parent score on each benchmark, on the normalised 0-100 scale.
Pairs are stratified by parent size (#Params of the parent) and clustered by base model: a few bases supply many
children. Writes results/ollb_calibration.csv and prints the summary.
"""
import os

import numpy as np
import pandas as pd

from load_ollb import BENCHMARKS, DEFAULT_PATH

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE_BINS = [0, 10, 40, 1000]
SIZE_LABELS = ["<=10B", "10-40B", ">40B"]
U_GRID = [2.0, 5.0, 10.0, 20.0]


def pairs(path=DEFAULT_PATH):
    raw = pd.read_parquet(path)
    df = raw.drop_duplicates(subset="fullname", keep="first").set_index("fullname")
    main = (~raw["Merged"]) & (~raw["Flagged"]) & raw["Available on the hub"]
    merged_type = raw["Type"].str.contains("merge")
    kids = raw[main & ~merged_type & raw["Base Model"].isin(df.index)].copy()
    kids = kids.drop_duplicates(subset="fullname", keep="first")
    base = df.loc[kids["Base Model"]]
    gain = kids[BENCHMARKS].to_numpy(float) - base[BENCHMARKS].to_numpy(float)
    out = pd.DataFrame(gain, columns=BENCHMARKS)
    out["base"] = kids["Base Model"].to_numpy()
    out["child"] = kids["fullname"].to_numpy()
    out["parent_params_b"] = base["#Params (B)"].to_numpy(float)
    out["size_bin"] = pd.cut(out["parent_params_b"], SIZE_BINS, labels=SIZE_LABELS, right=True)
    return out


def summarise(p):
    rows = []
    for size, sub in list(p.groupby("size_bin", observed=True)) + [("all", p)]:
        for b in BENCHMARKS:
            x = sub[b].to_numpy()
            row = {"size_bin": size, "benchmark": b, "pairs": len(x), "bases": sub["base"].nunique(),
                   "gain_median": np.median(x), "gain_p10": np.quantile(x, 0.1), "gain_p90": np.quantile(x, 0.9)}
            for u in U_GRID:
                row[f"frac_gain_ge_{u:g}"] = float((x >= u).mean())
            rows.append(row)
    return pd.DataFrame(rows)


def main():
    p = pairs()
    out = summarise(p)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out.to_csv(os.path.join(HERE, "results", "ollb_calibration.csv"), index=False)
    pd.set_option("display.width", 220)
    print(out.round(2).to_string(index=False))
    top_bases = p["base"].value_counts().head(5)
    print("\nlargest bases (pairs):", top_bases.to_dict())


if __name__ == "__main__":
    main()
