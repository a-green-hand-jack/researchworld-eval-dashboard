"""Summaries of the HELM Lite block (experiment-repo#6): a second real matrix of generative LLMs, ten scenarios.

Two designs, as on the MTEB block:
- complement: run_protocol.py with dataset "helm", seeds 0 to 4, 100 random draws per fold. Every held-out model
  is scored on the N - k tasks its k revealed tasks do not cover (the design of the MTEB primary family).
- common targets: common_targets.py with dataset "helm" (three targets per fold, seven in the pool, 100 draws), plus
  helm_s1.py (S1 Bayesian greedy and its fold-in predictors). Every selector is scored on the same targets; the floor
  and the gap-fraction k are as in common_targets_summary.py.

Selector minus random, per design: per held-out model, the mean over seeds of (selector RMSE minus the mean RMSE of
the random draws in the same fold, for the same predictor and k). Negative = the selector is better. Interval: the
percentile bootstrap over models (2000 draws, seed 12345, as in common_targets_summary.py).

Writes /hutian/work/results/helm_diff.csv (both designs), helm_curves.csv (error against k, both designs), and the
common-target gap-fraction tables helm_all_curve.csv and helm_all_kfrac.csv. Prints the three tables.
Usage: python3 helm_summary.py
"""

import glob
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/hutian/repo/src")
import common_targets_summary as cts  # noqa: E402

RES = "/hutian/work/results"
COLS = ["seed", "fold", "selector", "predictor", "k", "model", "rmse"]
SMALL_K = [1, 2, 3]


def load_complement():
    files = sorted(glob.glob(f"{RES}/protocol_helm_s*.csv"))
    df = pd.concat([pd.read_csv(f).rename(columns={"rmse_z": "rmse"}) for f in files], ignore_index=True)
    df["selector"] = df.selector.str.replace(r"^random_d\d+$", "random", regex=True)
    return df[COLS], len(files)


def load_common():
    files = sorted(glob.glob(f"{RES}/common_helm_all_s*.csv"))
    s1 = sorted(glob.glob(f"{RES}/helm_s1_s*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files + s1], ignore_index=True)
    df["selector"] = df.selector.str.replace(r"^random_d\d+$", "random", regex=True)
    df["chosen"] = df.chosen.fillna(False).astype(bool)
    return df, len(files)


def interval_rows(pm, keys, design, label):
    """Mean over models and the bootstrap interval, for each group of (keys) in pm (columns keys + model, diff)."""
    models = np.sort(pm.model.unique())
    idx = cts.boot_index(len(models))
    rows = []
    for g_key, g in pm.groupby(keys):
        x = g.sort_values("model")["diff"].values
        b = x[idx].mean(axis=1)
        lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
        verdict = "better" if hi < 0 else ("worse" if lo > 0 else "no clear difference")
        g_key = g_key if isinstance(g_key, tuple) else (g_key,)
        rows.append((design, label, *g_key, len(x), x.mean(), lo, hi, verdict))
    return pd.DataFrame(rows, columns=["design", "comparison", *keys, "n_models", "mean_diff", "ci_lo", "ci_hi",
                                       "verdict"])


def paired_diff(df, design):
    """Selector minus random, per held-out model: the mean over seeds of the selector RMSE minus the mean RMSE of
    the random draws in the same fold, for the same predictor and k."""
    d = df[~df.selector.isin(["none", "floor"])]
    cell = d.groupby(["seed", "fold", "selector", "predictor", "k", "model"]).rmse.mean().reset_index()
    rnd = cell[cell.selector == "random"].drop(columns="selector").rename(columns={"rmse": "rnd"})
    sel = cell[cell.selector != "random"]
    m = sel.merge(rnd, on=["seed", "fold", "predictor", "k", "model"], how="left", validate="many_to_one")
    assert m.rnd.notna().all(), "a selector row has no random reference"
    m["diff"] = m.rmse - m.rnd
    pm = m.groupby(["selector", "predictor", "k", "model"])["diff"].mean().reset_index()
    return interval_rows(pm, ["selector", "predictor", "k"], design, "minus random")


def pair_diff(df, a, b, design):
    """Selector a minus selector b on the same targets, per held-out model (exploratory)."""
    cell = df[df.selector.isin([a, b])].groupby(["seed", "fold", "selector", "predictor", "k", "model"]).rmse.mean()
    w = cell.unstack("selector").dropna().reset_index()
    w["diff"] = w[a] - w[b]
    pm = w.groupby(["predictor", "k", "model"])["diff"].mean().reset_index()
    return interval_rows(pm, ["predictor", "k"], design, f"{a} minus {b}")


def curves(df, design):
    """Error against k: mean over held-out models of each model's mean over seeds, folds and draws."""
    cell = df.groupby(["selector", "predictor", "k", "model"]).rmse.mean().reset_index()
    out = cell.groupby(["selector", "predictor", "k"]).rmse.mean().reset_index()
    out.insert(0, "design", design)
    return out


def main():
    comp, n_comp = load_complement()
    com, n_com = load_common()
    print(f"complement design: {n_comp} seeds; common targets: {n_com} seeds (+ S1 rows)")
    print(f"models: complement {comp.model.nunique()}, common {com.model.nunique()}")

    n_pool = int(com.n_pool.iloc[0])
    # k equal to the pool size reveals every pool task, so all selectors coincide there: not a comparison
    com_k = com[com.k < n_pool]
    diffs = pd.concat([paired_diff(comp, "complement"), paired_diff(com_k, "common"),
                       pair_diff(com_k, "S1", "facility", "common"), pair_diff(com_k, "S1", "kmedoids", "common")],
                      ignore_index=True)
    curv = pd.concat([curves(comp, "complement"), curves(com[~com.selector.isin(["floor"])], "common")],
                     ignore_index=True)
    diffs.to_csv(f"{RES}/helm_diff.csv", index=False)
    curv.to_csv(f"{RES}/helm_curves.csv", index=False)

    # gap-fraction k on the common-target design, S1 added (as in s1_gap_curve.py)
    cts.SELECTORS = ["random", "facility", "kmedoids", "pivqr", "aopt", "S1"]
    cts.PREDICTORS = ["ridge", "knn", "lowrank"]
    pm = cts.per_model(com, n_com)
    models = np.sort(pm.model.unique())
    idx = cts.boot_index(len(models))
    pm = pm.sort_values(["selector", "predictor", "k", "model"])
    cur = cts.curve_table(pm, idx, "helm_all", n_pool)
    kf = cts.kfrac_table(pm, idx, "helm_all")
    cur.to_csv(f"{RES}/helm_all_curve.csv", index=False)
    kf.to_csv(f"{RES}/helm_all_kfrac.csv", index=False)

    pd.set_option("display.width", 200)
    print("\n== selector minus random (negative = selector better), small k ==")
    small = diffs[diffs.k.isin(SMALL_K)].round(4)  # S1 against facility and k-medoids: exploratory
    print(small.to_string(index=False))
    print("\n== all k, selector minus random ==")
    print(diffs.round(4).to_string(index=False))
    print("\n== error against k (RMSE on z-scale) ==")
    print(curv.pivot_table(index=["design", "predictor", "selector"], columns="k", values="rmse").round(3).to_string())
    print("\n== common targets: curves with floor and global mean ==")
    print(cur.round(4).to_string(index=False))
    print("\n== common targets: first k reaching the gap fraction ==")
    print(kf.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
