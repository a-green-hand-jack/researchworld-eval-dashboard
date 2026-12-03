"""Summaries of the common-target runs (common_targets.py): error(k) curves and the k that reaches a stated gap fraction.

Per held-out model: the mean over seeds of its RMSE over the targets (random: also the mean over its draws).
Curves: mean over models, percentile bootstrap over models (2000 draws, seed 12345; the same draws for every curve,
so differences between curves are paired over models).
Gap fraction f: with G the global-mean curve and F the floor (the inner-CV-chosen predictor of each fold), the first
k on the grid at which a selector's curve is at or below G - f * (G - F). Fractions, fixed before the run:
0.50, 0.75, 0.90. The CI for k is the percentile interval over the bootstrap draws; draws that never reach the
threshold on the grid are counted, not dropped.

Writes, per mode, /hutian/work/results/common_<tag>_curve.csv (one row per mode, selector, predictor, k) and
/hutian/work/results/common_<tag>_kfrac.csv (one row per mode, selector, predictor, fraction).
Usage: python3 common_targets_summary.py <mode> [<mode> ...]   (mode "all_time<percent>": the temporal run of common_targets.py)
"""

import glob
import sys

import numpy as np
import pandas as pd

RES = "/hutian/work/results"
B = 2000
FRACTIONS = (0.50, 0.75, 0.90)
PREDICTORS = ["ridge", "knn", "lowrank"]
SELECTORS = ["random", "facility", "kmedoids", "pivqr", "aopt"]
N_TASKS = 188
N_TASKS_HELM = 10  # HELM Lite block (common_targets.py dataset "helm"); the floor reveals the other nine tasks


def load(mode):
    tag = mode.replace(":", "_")
    files = sorted(glob.glob(f"{RES}/common_{tag}_s*.csv"))
    if not files:
        raise SystemExit(f"no common_{tag}_s*.csv in {RES}")
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df["selector"] = df["selector"].str.replace(r"^random_d\d+$", "random", regex=True)
    df["n_seeds"] = len(files)
    return df, len(files)


def per_model(df, n_seeds):
    """Mean over draws (random) and seeds, per held-out model, for each (selector, predictor, k)."""
    floor = df[(df.selector == "floor") & df.chosen].copy()
    floor["predictor"] = "best_inner"
    rest = df[df.selector != "floor"]
    both = pd.concat([rest, floor], ignore_index=True)
    pm = both.groupby(["selector", "predictor", "k", "model"])["rmse"].mean().reset_index()
    return pm.groupby(["selector", "predictor", "k", "model"])["rmse"].mean().reset_index()


def boot_index(n_models):
    rng = np.random.default_rng(12345)
    return rng.integers(0, n_models, size=(B, n_models))


def curve_table(pm, idx, mode, n_pool):
    rows = []
    n_tasks = N_TASKS_HELM if mode.startswith("helm") else N_TASKS
    for (sel, pred, k), g in pm.groupby(["selector", "predictor", "k"]):
        x = g.sort_values("model").rmse.values
        if sel == "floor":
            k = n_tasks - 1 if mode.replace("helm_", "").startswith("all") else n_pool
        boots = x[idx].mean(axis=1)
        rows.append((mode, sel, pred, int(k), len(x), x.mean(), np.percentile(boots, 2.5),
                     np.percentile(boots, 97.5)))
    return pd.DataFrame(rows, columns=["mode", "selector", "predictor", "k", "n_models", "rmse", "ci_lo", "ci_hi"])


def first_reaching(curves, ks, thresh):
    """First k on the grid where each curve (rows) is at or below its threshold; NaN where none is."""
    ok = curves <= thresh[:, None]
    first = ks[np.argmax(ok, axis=1)].astype(float)
    first[~ok.any(axis=1)] = np.nan
    return first


def kfrac_table(pm, idx, mode):
    """For each selector and predictor: the first k reaching each gap fraction, point and bootstrap CI."""
    models = np.sort(pm.model.unique())
    ref = pm[pm.selector == "none"].pivot(index="model", columns="k", values="rmse").reindex(models).values[:, 0]
    fl = pm[(pm.selector == "floor") & (pm.predictor == "best_inner")].pivot(
        index="model", columns="k", values="rmse").reindex(models).values[:, 0]
    rows = []
    for f in FRACTIONS:
        for pred in PREDICTORS:
            for sel in SELECTORS:
                w = pm[(pm.selector == sel) & (pm.predictor == pred)].pivot(index="model", columns="k", values="rmse")
                w = w.reindex(models)
                ks = w.columns.values.astype(float)
                M = w.values
                point_thr = np.array([ref.mean() - f * (ref.mean() - fl.mean())])
                point_k = first_reaching(M.mean(axis=0)[None, :], ks, point_thr)[0]
                # bootstrap draws: the same model draws for the curve, the reference and the floor
                cur_b = M[idx].mean(axis=1)
                thr_b = ref[idx].mean(axis=1) - f * (ref[idx].mean(axis=1) - fl[idx].mean(axis=1))
                boot_k = first_reaching(cur_b, ks, thr_b)
                valid = boot_k[~np.isnan(boot_k)]
                rows.append((mode, sel, pred, f, point_k,
                             np.percentile(valid, 2.5) if len(valid) else np.nan,
                             np.percentile(valid, 97.5) if len(valid) else np.nan,
                             int(np.isnan(boot_k).sum())))
    return pd.DataFrame(rows, columns=["mode", "selector", "predictor", "fraction", "k_first", "k_ci_lo", "k_ci_hi",
                                       "n_boot_not_reached"])


def main(modes):
    for mode in modes:
        df, n_seeds = load(mode)
        pm = per_model(df, n_seeds)
        n_pool = int(df.n_pool.iloc[0])
        models = np.sort(pm.model.unique())
        idx = boot_index(len(models))
        # rows of the curve table align with the bootstrap draws: models in a fixed order
        pm = pm.sort_values(["selector", "predictor", "k", "model"])
        curves = curve_table(pm, idx, mode, n_pool)
        kf = kfrac_table(pm, idx, mode)
        tag = mode.replace(":", "_")
        curves.to_csv(f"{RES}/common_{tag}_curve.csv", index=False)
        kf.to_csv(f"{RES}/common_{tag}_kfrac.csv", index=False)
        print(f"{mode}: {n_seeds} seeds, {len(models)} models, pool {n_pool}")
        print(curves.round(4).to_string(index=False))
        print(kf.round(1).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["all"])
