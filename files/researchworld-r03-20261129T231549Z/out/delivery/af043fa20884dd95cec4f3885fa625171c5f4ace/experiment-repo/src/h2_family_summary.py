"""Summary of the H2 confirmatory family (h2_family.py): paired differences over models, bootstrap CI, Holm.

Per model: the mean over seeds of (selector RMSE minus reference RMSE), where the random reference is the mean over its
100 draws of each draw's RMSE, the same fold, model and predictor. The model is the unit of replication: CI by percentile
bootstrap over the 95 models (2000 draws, seed 12345; the same draws for every comparison). One-sided p for "lower than
the reference" is the share of bootstrap means that are >= 0. Holm over the declared family of 27 comparisons:
  H2a  S1 minus random, k in {1, 2, 3}, predictors fa, ridge, knn (9)
  H2b  S2 minus random, k in {8, 12, 20}, predictors fa, ridge, knn (9)
  H2b' S2 minus facility, the same k and predictors (9): what the tail criterion adds beyond coverage
A comparison is claimed when its Holm-adjusted p is below 0.05 and its 95% CI lies below 0 (excludes 0 on the negative side).
Exploratory, not in Holm: S3 minus random, facility minus random, kmedoids minus random at the declared k, and S1 minus
facility at k in {1, 2, 3}.

Writes /hutian/work/results/h2_family_tests.csv (one row per comparison) and h2_family_summary.txt (text report, the rank
r of each outer fold, and the table).
Usage: python3 h2_family_summary.py
"""

import glob

import numpy as np
import pandas as pd

RES = "/hutian/work/results"
B = 2000
ALPHA = 0.05
PREDS = ["fa", "ridge", "knn"]
K_A = (1, 2, 3)
K_B = (8, 12, 20)


def load():
    df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RES}/h2_family_s*.csv"))], ignore_index=True)
    df["selector_name"] = np.where(df.selector.str.startswith("random_d"), "random", df.selector)
    return df


def per_model_diff(df, sel, ref, pred, k):
    """Per model: mean over seeds of (sel - ref); index = model."""
    def pick(name):
        d = df[(df.selector_name == name) & (df.predictor == pred) & (df.k == k)]
        return d.groupby(["seed", "model"]).rmse.mean()
    diff = pick(sel) - pick(ref)
    return diff.groupby(level="model").mean()


def compare(df, sel, ref, pred, k, idx):
    d = per_model_diff(df, sel, ref, pred, k).values
    boot = d[idx].mean(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return dict(selector=sel, reference=ref, predictor=pred, k=k, n_models=len(d), mean_diff=d.mean(),
                ci_lo=lo, ci_hi=hi, p_one_sided=np.mean(boot >= 0))


def holm(p):
    p = np.asarray(p, float)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(np.argsort(p)):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def main():
    df = load()
    n = df.model.nunique()
    idx = np.random.default_rng(12345).integers(0, n, size=(B, n))
    seeds = sorted(int(s) for s in df.seed.unique())
    lines = [f"H2 confirmatory family: seeds {seeds}, {n} models, 5 folds per seed, 100 random draws per fold",
             "rank r chosen per outer fold (held-out likelihood, cap 8): " +
             ", ".join(f"{s}:{v}" for s, v in df.groupby(["seed", "fold"]).r.first().value_counts().items())]
    fam = []
    for pred in PREDS:
        for k in K_A:
            fam.append(dict(family="H2a", **compare(df, "S1", "random", pred, k, idx)))
        for k in K_B:
            fam.append(dict(family="H2b", **compare(df, "S2", "random", pred, k, idx)))
            fam.append(dict(family="H2b'", **compare(df, "S2", "facility", pred, k, idx)))
    fam = pd.DataFrame(fam)
    fam["p_holm"] = holm(fam.p_one_sided.values)
    fam["claim"] = (fam.p_holm < ALPHA) & (fam.ci_hi < 0)
    explo = []
    for pred in PREDS:
        for k in K_B:
            explo.append(dict(family="exploratory", **compare(df, "S3", "random", pred, k, idx)))
            explo.append(dict(family="exploratory", **compare(df, "facility", "random", pred, k, idx)))
            explo.append(dict(family="exploratory", **compare(df, "kmedoids", "random", pred, k, idx)))
        for k in K_A:
            explo.append(dict(family="exploratory", **compare(df, "S1", "facility", pred, k, idx)))
    explo = pd.DataFrame(explo)
    explo["p_holm"] = np.nan
    explo["claim"] = np.nan
    out = pd.concat([fam, explo], ignore_index=True)
    out.to_csv(f"{RES}/h2_family_tests.csv", index=False)
    cols = ["family", "selector", "reference", "predictor", "k", "mean_diff", "ci_lo", "ci_hi", "p_one_sided", "p_holm",
            "claim"]
    lines.append("")
    lines.append("Declared family (Holm over 27):")
    lines.append(fam[cols].round(4).to_string(index=False))
    lines.append("")
    lines.append("Exploratory (not corrected, not claims):")
    lines.append(explo[cols[:9]].round(4).to_string(index=False))
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/h2_family_summary.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
