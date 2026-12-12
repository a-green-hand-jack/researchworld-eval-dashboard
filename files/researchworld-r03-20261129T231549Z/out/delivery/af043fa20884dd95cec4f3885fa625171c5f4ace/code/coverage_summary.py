"""Summaries of the E8 runs (coverage_stop.py): coverage of the intervals, interval widths and the chosen k.

Coverage per held-out model: the mean over its targets (coverage_stop.py), then over seeds. Curves: mean over held-out
models, percentile bootstrap over models (2000 draws, seed 12345; the same draws for every row). Nominal coverage 0.90.
Stopping: k_hat (model-based and conformal, from training data only) and k_first (first k on the grid whose held-out
RMSE over targets is at most TAU = 0.6 z-units), per split, seed, fold and selector.

Writes /hutian/work/results/e8_coverage.csv (one row per split, selector, k: coverage and widths with CI columns),
/hutian/work/results/e8_stop.csv (one row per split, seed, fold, selector: k_hat_model, k_hat_conformal, k_first) and
prints the summary of the chosen k (median and range over folds, and the share of folds where k_hat is the first k).
Usage: python3 coverage_summary.py
"""

import glob
import sys

import numpy as np
import pandas as pd

RES = "/hutian/work/results"
B = 2000
NOMINAL = 0.90
SPLITS = ["kfold", "time", "group"]


def load(split):
    cov = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/coverage_s*_{split}.csv"))], ignore_index=True)
    wid = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/width_s*_{split}.csv"))], ignore_index=True)
    stop = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/stop_s*_{split}.csv"))], ignore_index=True)
    return cov, wid, stop


def coverage_table(split, cov, wid):
    """Per held-out model (mean over seeds and targets), bootstrap CI over models for each (selector, k)."""
    pm = cov.groupby(["selector", "k", "model"])[["coverage_model", "coverage_conformal"]].mean().reset_index()
    n_models = pm.model.nunique()
    idx = np.random.default_rng(12345).integers(0, n_models, size=(B, n_models))
    rows = []
    for (sel, k), g in pm.groupby(["selector", "k"]):
        g = g.sort_values("model")
        row = {"split": split, "selector": sel, "k": int(k), "n_models": len(g), "nominal": NOMINAL}
        for col, name in [("coverage_model", "model"), ("coverage_conformal", "conformal")]:
            x = g[col].values
            boots = x[idx].mean(axis=1)
            row[f"coverage_{name}"] = x.mean()
            row[f"coverage_{name}_ci_lo"] = np.percentile(boots, 2.5)
            row[f"coverage_{name}_ci_hi"] = np.percentile(boots, 97.5)
        w = wid[(wid.selector == sel) & (wid.k == k)]
        row["width_model"] = w.width_model.mean()
        row["width_conformal"] = w.width_conformal.mean()
        row["q_conformal"] = w.q_conformal.mean()
        rows.append(row)
    return pd.DataFrame(rows)


def stop_summary(split, stop):
    """Distribution of k_hat and k_first over folds (and seeds), per selector."""
    rows = []
    for sel, g in stop.groupby("selector"):
        first = g.k_first
        rows.append({
            "split": split, "selector": sel, "n_folds": len(g),
            "k_hat_model_median": g.k_hat_model.median(), "k_hat_model_min": g.k_hat_model.min(),
            "k_hat_model_max": g.k_hat_model.max(),
            "k_hat_conformal_median": g.k_hat_conformal.median(), "k_hat_conformal_min": g.k_hat_conformal.min(),
            "k_hat_conformal_max": g.k_hat_conformal.max(),
            "k_first_median": first.median(), "k_first_min": first.min(), "k_first_max": first.max(),
            "k_first_not_reached": int(first.isna().sum()),
            "model_minus_first_median": (g.k_hat_model - first).median(),
            "conformal_minus_first_median": (g.k_hat_conformal - first).median(),
        })
    return pd.DataFrame(rows)


def main():
    cov_all, stop_all, out_cov = [], [], []
    for split in SPLITS:
        cov, wid, stop = load(split)
        if len(cov) == 0:
            print(f"no {split} runs", file=sys.stderr)
            continue
        out_cov.append(coverage_table(split, cov, wid))
        stop_all.append(stop.assign(split=split))
        print(f"{split}: seeds {sorted(cov.seed.unique())}, held-out models {cov.model.nunique()}")
    coverage = pd.concat(out_cov, ignore_index=True)
    stops = pd.concat(stop_all, ignore_index=True)
    coverage.to_csv(f"{RES}/e8_coverage.csv", index=False)
    stops.to_csv(f"{RES}/e8_stop.csv", index=False)
    print(coverage.round(3).to_string(index=False))
    summ = pd.concat([stop_summary(s, stops[stops.split == s]) for s in stops.split.unique()], ignore_index=True)
    print(summ.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
