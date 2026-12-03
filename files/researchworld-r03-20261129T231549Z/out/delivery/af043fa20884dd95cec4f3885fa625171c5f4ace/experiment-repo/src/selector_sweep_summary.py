"""Summary of H2c (selector_sweep.py): paired difference to random by k, for each rank r of aopt and pivqr.

Difference = selector RMSE minus the random reference, the mean of the 20 random draws of the same fold, model,
predictor and k (each draw with its own tuned hyperparameters, as in common_targets.py). Positive: the selector is
worse than random. Per seed: mean over folds and models. Across seeds: mean, min and max over the seeds present.
H2c passes for a selector when the first k at which its mean difference is negative is r_sel - 1, r_sel or r_sel + 1.

Writes /hutian/work/results/selector_sweep_summary.csv (one row per selector, predictor and k) and prints the sign
change per selector and predictor.
Usage: python3 selector_sweep_summary.py
"""

import glob
import re

import pandas as pd

RES = "/hutian/work/results"
KEYS = ["fold", "model", "predictor", "k"]
COLS = ["fold", "model", "selector", "predictor", "k", "rmse"]


def seed_diffs(seed):
    sw = pd.read_csv(f"{RES}/common_sweep_s{seed}.csv", usecols=COLS)
    al = pd.read_csv(f"{RES}/common_all_s{seed}.csv", usecols=COLS)
    ref = al[al.selector.str.startswith("random_d")].groupby(KEYS).rmse.mean().rename("ref").reset_index()
    m = sw.merge(ref, on=KEYS, validate="many_to_one")
    m["diff"] = m.rmse - m.ref
    out = m.groupby(["selector", "predictor", "k"])["diff"].mean().reset_index()
    out["seed"] = seed
    return out


def main():
    seeds = sorted(int(re.search(r"_s(\d+)\.csv", f).group(1)) for f in glob.glob(f"{RES}/common_sweep_s*.csv"))
    df = pd.concat([seed_diffs(s) for s in seeds], ignore_index=True)
    res = df.groupby(["selector", "predictor", "k"])["diff"].agg(["mean", "min", "max", "count"]).reset_index()
    res.columns = ["selector", "predictor", "k", "diff_mean", "diff_min", "diff_max", "seeds"]
    res.round(6).to_csv(f"{RES}/selector_sweep_summary.csv", index=False)
    print(f"seeds: {seeds}")
    for sel in sorted(res.selector.unique()):
        r_sel = int(sel.split("_r")[1])
        for pname in sorted(res.predictor.unique()):
            d = res[(res.selector == sel) & (res.predictor == pname)].sort_values("k")
            neg = d[d.diff_mean < 0]
            first = int(neg.k.iloc[0]) if len(neg) else None
            ok = first is not None and abs(first - r_sel) <= 1
            print(f"{sel:9s} {pname:8s} first k with mean difference < 0: {first}  (r_sel = {r_sel}, "
                  f"{'within 1 of r_sel' if ok else 'NOT within 1 of r_sel'})")
    show = res[res.k.isin([1, 2, 3, 5, 8, 12, 20])]
    print(show.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
