"""Summary of the H3 inference comparison and of the H2 leverage contrast (h3_inference.py, h2_family.py).

H3 (idea-repo method_and_theory.md sec. 4), selection S1, ours = fa. For each rival class the best rival is chosen by
history alone: for each seed, fold and k, the class member with the lowest inner-CV RMSE (the rows of h3_inference.py
carry it). d = error(ours) - error(rival), positive = rival better, per test model, averaged over the seeds and the k grid
{1, 2, 3, 5, 8, 12, 20}; the statistic is the mean of d over the test models (95 models; the model is the unit, as in
h2_family_summary.py), with a percentile bootstrap over models (2000 draws, seed 12345). Three metrics, each with its
margin: RMSE on the targets (error = RMSE, delta = 0.03), per-model Spearman across the targets (error = 1 - rho,
delta = 0.03), pairwise accuracy of which history models the new model beats (error = 1 - accuracy, delta = 0.02).
Family: 5 classes x 3 metrics = 15, the CI at the Bonferroni level 0.05 / 15 (a simultaneous interval, used in place of
Holm/BH on the limits; the same family as the outcome rule). Outcome by the declared rule:
  FAILS            lower limit of d > +delta
  EQUIVALENT       limits both inside (-delta, +delta)
  SUPPORTED        upper limit of d < +delta, lower limit not inside (-delta, +delta): ours is not beaten by more than delta
  INCONCLUSIVE     otherwise
Exploratory, not in the family: each predictor against ours at each k (uncorrected), and the bootstrap half-width.

Leverage contrast (story-repo#4 ask 2): aopt (the run's unregularised rank-5 leverage greedy) minus S1 and minus random
(the mean of the 100 draws of h2_family.py), k in {1, 2, 3}, predictors fa, ridge, knn; per model, averaged over seeds;
percentile bootstrap CI over models. Exploratory: the 18 contrasts are not claims.

Check: S1 rows of h3_inference.py agree with h2_family.py (printed by h3_inference.py at run time).

Writes h3_tests.csv (one row per comparison) and h3_summary.txt.
Usage: python3 h3_summary.py
"""

import numpy as np
import pandas as pd

RES = "/hutian/work/results"
SEEDS = [10, 11, 12, 13, 14]
K_ALL = [1, 2, 3, 5, 8, 12, 20]
K_CONTRAST = [1, 2, 3]
PRED_CONTRAST = ["fa", "ridge", "knn"]
B = 2000
ALPHA = 0.05
CLASSES = {
    "regression": ["mean", "pair_best", "ridge"],
    "kNN": ["knn"],
    "matrix completion": ["lowrank"],
    "shrunk factor": ["shrunk"],
    "GBM": ["gbm"],
}
MARGIN = {"rmse": 0.03, "spearman": 0.03, "pair_acc": 0.02}
N_FAMILY = len(CLASSES) * len(MARGIN)


def load():
    return pd.concat([pd.read_csv(f"{RES}/h3_s{s}.csv") for s in SEEDS], ignore_index=True)


def error_of(value, metric):
    """Error on the common scale (smaller is better): RMSE itself; 1 - Spearman; 1 - pairwise accuracy."""
    return value if metric == "rmse" else 1.0 - value


def boot_ci(per_model, level):
    rng = np.random.default_rng(12345)
    x = per_model.values
    idx = rng.integers(0, len(x), size=(B, len(x)))
    means = x[idx].mean(axis=1)
    lo, hi = np.quantile(means, [level / 2, 1 - level / 2])
    return float(x.mean()), float(lo), float(hi)


def outcome(lo, hi, delta):
    if lo > delta:
        return "FAILS"
    if hi < delta and lo > -delta:
        return "EQUIVALENT"
    if hi < delta:
        return "SUPPORTED"
    return "INCONCLUSIVE"


def chosen_rival(df, members):
    """Per seed, fold and k, the member of the class with the lowest inner-CV RMSE (history only)."""
    sub = df[df.predictor.isin(members)]
    inner = sub.groupby(["seed", "fold", "k", "predictor"]).inner_rmse.first().reset_index()
    best = inner.loc[inner.groupby(["seed", "fold", "k"]).inner_rmse.idxmin(), ["seed", "fold", "k", "predictor"]]
    return sub.merge(best, on=["seed", "fold", "k", "predictor"])


def h3(df):
    ours = df[(df.selector == "S1") & (df.predictor == "fa")]
    key = ["seed", "fold", "model", "k"]
    rows, tests = [], []
    for cname, members in CLASSES.items():
        rv = chosen_rival(df[df.selector == "S1"], members)
        chosen = rv.groupby(key, as_index=False).agg(rival=("predictor", "first"), rmse=("rmse", "first"),
                                                      spearman=("spearman", "first"), pair_acc=("pair_acc", "first"))
        m = ours.merge(chosen, on=key, suffixes=("_ours", "_rival"))
        for metric in MARGIN:
            m["d"] = error_of(m[f"{metric}_ours"], metric) - error_of(m[f"{metric}_rival"], metric)
            per_model = m.groupby(["seed", "model"]).d.mean().groupby("model").mean()
            est, lo, hi = boot_ci(per_model, ALPHA / N_FAMILY)
            _, p_lo, p_hi = boot_ci(per_model, ALPHA)
            tests.append(dict(family="H3", rival_class=cname, rival_chosen=";".join(sorted(m.rival.unique())),
                              metric=metric, margin=MARGIN[metric], d_mean=est, ci_lo_bonf=lo, ci_hi_bonf=hi,
                              ci_lo_95=p_lo, ci_hi_95=p_hi, outcome=outcome(lo, hi, MARGIN[metric]),
                              n_models=len(per_model)))
            for k, g in m.groupby("k"):
                pm = g.groupby(["seed", "model"]).d.mean().groupby("model").mean()
                e, l, h = boot_ci(pm, ALPHA)
                tests.append(dict(family="exploratory k", rival_class=cname,
                                  rival_chosen=";".join(sorted(g.rival.unique())), metric=metric,
                                  margin=MARGIN[metric], k=k, d_mean=e, ci_lo_95=l, ci_hi_95=h,
                                  outcome=outcome(l, h, MARGIN[metric]), n_models=len(pm)))
    # every predictor against ours, exploratory, by k
    for pname in CLASSES_OF:
        r = df[(df.selector == "S1") & (df.predictor == pname)]
        m = ours.merge(r, on=key, suffixes=("_ours", "_r"))
        for metric in MARGIN:
            m["d"] = error_of(m[f"{metric}_r"], metric) - error_of(m[f"{metric}_ours"], metric)
            for k, g in m.groupby("k"):
                pm = g.groupby(["seed", "model"]).d.mean().groupby("model").mean()
                e, l, h = boot_ci(pm, ALPHA)
                tests.append(dict(family="exploratory predictor", rival_class=CLASSES_OF[pname], rival_chosen=pname,
                                  metric=metric, margin=MARGIN[metric], k=k, d_mean=e, ci_lo_95=l, ci_hi_95=h,
                                  outcome=outcome(l, h, MARGIN[metric]), n_models=len(pm)))
    return pd.DataFrame(tests)


def contrast(df):
    """aopt minus S1 and minus random (mean of the 100 draws), k in 1..3, fa/ridge/knn; per model over seeds."""
    h2 = pd.concat([pd.read_csv(f"{RES}/h2_family_s{s}.csv") for s in SEEDS], ignore_index=True)
    rnd = h2[h2.selector.str.startswith("random_d")].groupby(["seed", "fold", "model", "predictor", "k"]).rmse.mean()
    rnd = rnd.reset_index()
    out = []
    key = ["seed", "fold", "model", "predictor", "k"]
    aopt = df[df.selector == "aopt"][key + ["rmse"]].rename(columns={"rmse": "aopt"})
    s1 = df[df.selector == "S1"][key + ["rmse"]].rename(columns={"rmse": "S1"})
    m = aopt.merge(s1, on=key).merge(rnd.rename(columns={"rmse": "random"}), on=key)
    m = m[m.k.isin(K_CONTRAST) & m.predictor.isin(PRED_CONTRAST)]
    for pname in PRED_CONTRAST:
        for k in K_CONTRAST:
            g = m[(m.predictor == pname) & (m.k == k)]
            for ref in ["S1", "random"]:
                pm = (g.aopt - g[ref]).groupby([g.seed, g.model]).mean().groupby(level=1).mean()
                e, l, h = boot_ci(pm, ALPHA)
                out.append(dict(family="contrast (exploratory)", comparison=f"aopt minus {ref}", predictor=pname, k=k,
                                d_mean=e, ci_lo_95=l, ci_hi_95=h, n_models=len(pm)))
    return pd.DataFrame(out)


CLASSES_OF = {p: c for c, ms in CLASSES.items() for p in ms}


def main():
    df = load()
    tests = h3(df)
    cont = contrast(df)
    pd.concat([tests, cont], ignore_index=True).to_csv(f"{RES}/h3_tests.csv", index=False)
    lines = ["H3 inference comparison (selection S1; ours = fa; rivals chosen by inner CV per class, seeds 10-14, k mean)",
             f"family of {N_FAMILY}: CI at Bonferroni level {ALPHA / N_FAMILY:.4f} (two-sided); margins RMSE 0.03, Spearman 0.03,"
             " pairwise accuracy 0.02", "",
             tests[tests.family == "H3"].to_string(index=False), "",
             "H3 by k (exploratory, 95% CI, uncorrected; d positive = rival better)",
             tests[tests.family == "exploratory k"].to_string(index=False), "",
             "Every predictor against ours, by k (exploratory, 95% CI)",
             tests[tests.family == "exploratory predictor"].to_string(index=False), "",
             "Leverage contrast: aopt minus S1 and minus random, k = 1, 2, 3 (exploratory, 95% CI; negative = aopt better)",
             cont.to_string(index=False)]
    open(f"{RES}/h3_summary.txt", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
