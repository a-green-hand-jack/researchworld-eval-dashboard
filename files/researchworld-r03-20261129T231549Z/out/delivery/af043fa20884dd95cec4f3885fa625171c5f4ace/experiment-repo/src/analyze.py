"""Aggregate protocol results: error by selector, predictor and k, with bootstrap intervals over held-out models.

Estimates: for each held-out model, the mean over repetitions (seeds) of its z-scale RMSE on the
unrevealed tasks; then the mean over models. Intervals: percentile bootstrap over models (2000 draws).
Paired comparisons use the same models for both arms (difference of per-model means).
"""

import re
import sys

import numpy as np
import pandas as pd

RNG = np.random.default_rng(12345)
B = 2000


def boot_ci(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    idx = RNG.integers(0, len(x), size=(B, len(x)))
    means = x[idx].mean(axis=1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def boot_p(x):
    """Two-sided bootstrap p-value for a mean difference: 2 * min(P(boot <= 0), P(boot >= 0))."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    idx = RNG.integers(0, len(x), size=(B, len(x)))
    means = x[idx].mean(axis=1)
    return float(min(1.0, 2 * min((means <= 0).mean(), (means >= 0).mean())))


def holm(p):
    """Holm step-down adjustment of a vector of p-values."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return adj


PRIMARY_SELECTORS = ["facility", "kmedoids", "pivqr", "aopt"]  # declared in paper-repo results/README.md
PRIMARY_PREDICTORS = ["ridge", "knn"]
PRIMARY_K = [1, 2, 3, 5, 8, 12, 20]


def per_model(df, metric):
    """Per (selector, predictor, k, model): mean over seeds and folds of the metric."""
    return df.groupby(["selector", "predictor", "k", "model"])[metric].mean().reset_index()


def summary(df, metric="rmse_z"):
    pm = per_model(df, metric)
    rows = []
    for (sel, pred, k), g in pm.groupby(["selector", "predictor", "k"]):
        est, lo, hi = boot_ci(g[metric].values)
        rows.append((sel, pred, k, len(g), est, lo, hi))
    return pd.DataFrame(rows, columns=["selector", "predictor", "k", "n_models", "mean", "ci_lo", "ci_hi"])


def paired_vs(df, ref_sel, metric="rmse_z"):
    """Difference (selector minus reference selector) for each predictor and k, on the same models."""
    pm = per_model(df, metric)
    piv = pm.pivot_table(index=["predictor", "k", "model"], columns="selector", values=metric)
    rows = []
    for (pred, k), g in piv.groupby(level=[0, 1]):
        g = g.droplevel([0, 1])
        for sel in g.columns:
            if sel in (ref_sel, "none"):
                continue
            d = (g[sel] - g[ref_sel]).dropna().values
            est, lo, hi = boot_ci(d)
            rows.append((sel, pred, k, est, lo, hi))
    return pd.DataFrame(rows, columns=["selector", "predictor", "k", "diff_vs_" + ref_sel, "ci_lo", "ci_hi"])


KEY = re.compile(r"^f(\d+)_(?:rho([\d.]+)_)?(.+?)_k(\d+)(?:_(.+))?$")


def common_targets(paths, ref="random"):
    """Selector minus random on the SAME unrevealed tasks (per-task files from run_protocol.py / run_sparse.py).

    Each selector reveals a different set, so its mean error is over different targets. Here both arms are
    scored on the tasks neither revealed: RMSE over those tasks, for each model, for the selector and for
    each random draw (averaged over draws). Returns per (selector, predictor, k, rho) model-level differences.
    """
    recs = []
    for seed, path in enumerate(paths):
        z = np.load(path)
        arrays = {}  # NpzFile re-reads the array on every access: load each once
        groups = {}
        for name in z.files:
            m = KEY.match(name)
            if m is None or name.endswith("_S"):
                continue
            fold, rho, label, k, pname = m.groups()
            pname = pname or "lowrank_missing"  # sparse-history keys carry no predictor name
            groups[(int(fold), rho, label, int(k), pname)] = name
            arrays[name] = z[name]
        for (fold, rho, label, k, pname), name in groups.items():
            if label == ref or label.startswith(ref + "_d") or label == "none":
                continue
            eA = arrays[name]
            models = z[f"f{fold}_models"]
            draws = [key for key in groups if key[0] == fold and key[1] == rho and key[3] == k
                     and key[4] == pname and (key[2] == ref or key[2].startswith(ref + "_d"))]
            for i, model in enumerate(models):
                rA = []
                rD = []
                for key in draws:
                    eD = arrays[groups[key]][i]
                    common = ~np.isnan(eA[i]) & ~np.isnan(eD)
                    if not common.any():  # no task both arms leave out (small N, large k): the draw has no value
                        continue
                    rA.append(np.sqrt(np.mean(eA[i][common])))
                    rD.append(np.sqrt(np.mean(eD[common])))
                if not rA:
                    continue
                recs.append((seed, model, label, pname, k, rho, np.mean(rA) - np.mean(rD), int(common.sum()),
                             len(rA) / len(draws)))
    df = pd.DataFrame(recs, columns=["seed", "model", "selector", "predictor", "k", "rho", "diff", "n_common", "used"])
    pm = df.groupby(["selector", "predictor", "k", "rho", "model"], dropna=False)[["diff", "used"]].mean().reset_index()
    rows = []
    for key, g in pm.groupby(["selector", "predictor", "k", "rho"], dropna=False):
        est, lo, hi = boot_ci(g["diff"].values)
        rows.append(key + (len(g), est, lo, hi, boot_p(g["diff"].values), g["used"].mean()))
    cols = ["selector", "predictor", "k", "rho", "n_models", "diff_common_vs_random", "ci_lo", "ci_hi", "p",
            "share_draws_used"]
    out = pd.DataFrame(rows, columns=cols)
    # Holm over the declared primary family only (MTEB primary block, no sparse rho); everything else exploratory
    primary = (out.selector.isin(PRIMARY_SELECTORS) & out.predictor.isin(PRIMARY_PREDICTORS)
               & out.k.isin(PRIMARY_K) & out.rho.isna())
    out["family"] = np.where(primary, "primary", "exploratory")
    out["p_holm"] = np.nan
    out.loc[primary, "p_holm"] = holm(out.loc[primary, "p"].values)
    return out


def target_matched(paths, ref="random"):
    """Selection effect for one target task: does revealing A help predict task j, against random sets that also leave j out?

    For each held-out model and each task j that the selector leaves unrevealed, the squared error of the selector's
    prediction of j minus the mean squared error of the random draws that also leave j unrevealed. Built for small N
    (Open LLM block), where the target set of a selector is a single task and the mean over unrevealed tasks
    compares different targets. Returns per (selector, predictor, k, task index) the mean difference and CI.
    """
    recs = []
    for seed, path in enumerate(paths):
        z = np.load(path)
        arrays = {name: z[name] for name in z.files if KEY.match(name) and not name.endswith("_S")}
        for name, eA in arrays.items():
            fold, rho, label, k, pname = KEY.match(name).groups()
            fold, k = int(fold), int(k)
            if label == ref or label.startswith(ref + "_d") or label == "none" or rho is not None:
                continue
            draws = [n2 for n2 in arrays if n2.startswith(f"f{fold}_") and KEY.match(n2).group(3)
                     and (KEY.match(n2).group(3) == ref or KEY.match(n2).group(3).startswith(ref + "_d"))
                     and KEY.match(n2).group(4) == str(k) and KEY.match(n2).group(5) == pname]
            models = z[f"f{fold}_models"]
            for j in range(eA.shape[1]):
                if np.isnan(eA[:, j]).all():  # task j revealed by this selector
                    continue
                dj = [arrays[n2][:, j] for n2 in draws if not np.isnan(arrays[n2][:, j]).all()]
                if not dj:
                    continue
                ref_i = np.mean(dj, axis=0)
                for i, model in enumerate(models):
                    recs.append((seed, model, label, pname, k, j, eA[i, j] - ref_i[i], len(dj)))
    df = pd.DataFrame(recs, columns=["seed", "model", "selector", "predictor", "k", "task", "diff", "n_draws"])
    pm = df.groupby(["selector", "predictor", "k", "task", "model"])["diff"].mean().reset_index()
    rows = []
    for key, g in pm.groupby(["selector", "predictor", "k", "task"]):
        est, lo, hi = boot_ci(g["diff"].values)
        rows.append(key + (len(g), est, lo, hi))
    return pd.DataFrame(rows, columns=["selector", "predictor", "k", "task", "n_models", "sq_err_diff_vs_matched_random",
                                       "ci_lo", "ci_hi"])


def main(path, tag):
    df = pd.read_csv(path)
    # extra random draws (run_protocol.py, n_random) are the same selector: their mean is the random reference
    df["selector"] = df["selector"].str.replace(r"^random_d\d+$", "random", regex=True)
    if "rho" in df.columns:  # sparse-history runs: one set of rows per missingness rate
        df["predictor"] = df["predictor"] + "@rho" + df["rho"].astype(str)
    out = f"/hutian/work/results/summary_{tag}"
    s = summary(df)
    s.to_csv(out + "_rmse.csv", index=False)
    g = summary(df, metric="spearman")
    g.to_csv(out + "_spearman.csv", index=False)
    p = paired_vs(df, "random")
    p.to_csv(out + "_paired_vs_random.csv", index=False)
    base = df[df.selector == "none"].groupby("model")["rmse_z"].mean()
    print("global-mean baseline RMSE_z:", round(base.mean(), 4), "models", len(base))
    print(s.round(4).to_string())


if __name__ == "__main__":
    if sys.argv[1] in ("common", "matched"):  # analyze.py common|matched <tag> <pertask npz files...>
        tag = sys.argv[2]
        fn = common_targets if sys.argv[1] == "common" else target_matched
        out = fn(sys.argv[3:])
        out.to_csv(f"/hutian/work/results/{sys.argv[1]}_{tag}.csv", index=False)
        print(out.round(4).to_string())
    else:
        main(sys.argv[1], sys.argv[2])
