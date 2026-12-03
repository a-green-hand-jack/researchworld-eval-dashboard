"""Oracle-basis check of the small-k deficit of aopt and pivqr (story-repo#4, item 2).

Same seeds, outer folds, targets, pool, inner folds, predictors and tuning as common_targets.py (mode "all"). The only
change: the selectors' orders, outer and inner, come from a basis fit on all 95 models (held-out and target tasks
included, standardised on all models). This is an oracle: the selection reads test-model scores, so it is a diagnostic
of the estimated-basis error and not a method; no claim is made for it.

  python3 oracle_basis.py run <seed>   writes common_oracle_s<seed>.csv (rows as common_targets.py, selectors aopt_oracle, pivqr_oracle)
  python3 oracle_basis.py summary      writes oracle_basis_summary.csv and oracle_basis_summary.txt

The summary reads the estimated-basis rows and the random draws of common_all_s<seed>.csv, and checks that the
global-mean rows (folds, targets and standardisation) agree before it compares anything.
"""

import sys
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

sys.path.insert(0, "/hutian/repo/src")
from common import PREDICTORS, SELECTORS, load_block, standardise  # noqa: E402
from common_targets import K_GRID, OUT, PRED, design, per_model_rmse, tune  # noqa: E402

SEEDS = [0, 1, 2, 3, 4]
SEL = ["aopt", "pivqr"]
KEEP_K = [1, 2, 3, 5, 8, 12, 20]
BOOT_B = 2000
BOOT_SEED = 12345
KEY = ["seed", "fold", "model", "predictor", "k"]


def run(seed):
    block, families = load_block(min_models=100)
    Y = block.values
    models = block.index.values
    fam = families.reindex(block.columns).values
    N = Y.shape[1]
    Zall = standardise(Y, Y)[0]  # the oracle basis: standardised on all models
    rows = []
    t0 = time.time()
    outer = KFold(n_splits=5, shuffle=True, random_state=seed).split(Y)
    for fold, (tr, te) in enumerate(outer):
        Ztr, Zte, _, _ = standardise(Y[tr], Y[te])
        T, pool, _ = design("all", fam, N, np.random.default_rng([seed, fold, 3]))
        inner = list(KFold(n_splits=5, shuffle=True, random_state=seed + 100).split(Ztr))
        tm = models[te]
        base = dict(seed=seed, fold=fold, mode="all", n_targets=len(T), n_pool=len(pool))

        def add(pred_rmse, selector, predictor, k, hp):
            for i in range(len(tm)):
                rows.append({**base, "model": tm[i], "selector": selector, "predictor": predictor, "k": k,
                             "hp": hp, "rmse": pred_rmse[i]})

        # global mean: the same row as common_targets.py, used to check that folds, targets and scales agree
        add(per_model_rmse(np.zeros((len(te), len(T))), Zte, T), "none", "mean", 0, "{}")

        # oracle orders: the same order for the outer and every inner training set, from the all-model basis
        orders = {sel: pool[SELECTORS[sel](Zall[:, pool])] for sel in SEL}
        for sel in SEL:
            for k in K_GRID:
                S = orders[sel][:k]
                for pname in PRED:
                    hp, _ = tune(pname, Ztr, inner, [S] * len(inner), T)
                    pred = PREDICTORS[pname][0](Ztr, S, Zte[:, S], **hp)[:, T]
                    add(per_model_rmse(pred, Zte, T), f"{sel}_oracle", pname, k, str(hp))
        print(f"seed {seed} fold {fold} oracle done, {time.time() - t0:.0f}s", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/common_oracle_s{seed}.csv", index=False)
    print("rows", len(df), "wall", round(time.time() - t0), "s", flush=True)
    return df


def bootstrap_ci(d, rng):
    """Mean of per-model values d, percentile interval over models (B = BOOT_B draws)."""
    idx = rng.integers(0, len(d), size=(BOOT_B, len(d)))
    boot = d[idx].mean(axis=1)
    return d.mean(), np.percentile(boot, 2.5), np.percentile(boot, 97.5)


def summary():
    est = pd.concat([pd.read_csv(f"{OUT}/common_all_s{s}.csv") for s in SEEDS])
    ora = pd.concat([pd.read_csv(f"{OUT}/common_oracle_s{s}.csv") for s in SEEDS])

    # the folds, targets and standardisation must match the estimated-basis run before anything is compared
    mean_est = est[est.selector == "none"].set_index(["seed", "fold", "model"]).rmse.sort_index()
    mean_ora = ora[ora.selector == "none"].set_index(["seed", "fold", "model"]).rmse.sort_index()
    assert np.allclose(mean_est.values, mean_ora.values, atol=1e-12), "global-mean rows differ"
    assert (est[est.selector == "aopt"].groupby(["seed", "fold"]).n_targets.first().values
            == ora[ora.selector == "aopt_oracle"].groupby(["seed", "fold"]).n_targets.first().values).all()

    rnd = (est[est.selector.str.startswith("random_d")]
           .groupby(KEY).rmse.mean().rename("random"))
    kept = est[est.selector.isin(SEL)].set_index(KEY + ["selector"]).rmse.unstack("selector")
    oracle = ora[ora.selector != "none"].set_index(KEY + ["selector"]).rmse.unstack("selector")
    wide = pd.concat([rnd, kept, oracle], axis=1).dropna()
    wide = wide.reset_index()
    wide = wide[wide.k.isin(KEEP_K)]

    # per model: mean over the five seeds (each model is held out once per seed)
    per_model = wide.groupby(["predictor", "k", "model"])[
        ["random", "aopt", "pivqr", "aopt_oracle", "pivqr_oracle"]].mean().reset_index()

    comparisons = {
        "aopt - random": per_model.aopt - per_model.random,
        "aopt_oracle - random": per_model.aopt_oracle - per_model.random,
        "pivqr - random": per_model.pivqr - per_model.random,
        "pivqr_oracle - random": per_model.pivqr_oracle - per_model.random,
        "aopt_oracle - aopt": per_model.aopt_oracle - per_model.aopt,
        "pivqr_oracle - pivqr": per_model.pivqr_oracle - per_model.pivqr,
    }
    rng = np.random.default_rng(BOOT_SEED)
    out = []
    for name, d in comparisons.items():
        per_model["d"] = d
        for (pname, k), g in per_model.groupby(["predictor", "k"]):
            mean, lo, hi = bootstrap_ci(g.d.values, rng)
            out.append(dict(comparison=name, predictor=pname, k=k, n_models=len(g), mean_diff=mean,
                            ci_lo=lo, ci_hi=hi))
    res = pd.DataFrame(out)
    res.to_csv(f"{OUT}/oracle_basis_summary.csv", index=False)

    # RMSE levels, averaged over models, for reading the table
    levels = per_model.groupby(["predictor", "k"])[
        ["random", "aopt", "aopt_oracle", "pivqr", "pivqr_oracle"]].mean().round(3)
    lines = ["Oracle-basis check (exploratory; not a Holm family; RMSE on the common targets, z units).",
             "Per model: mean over the 5 seeds; mean over the 95 models; CI: percentile bootstrap over models, "
             f"B = {BOOT_B}, seed {BOOT_SEED}. Negative difference = the first arm is better.",
             "", "RMSE levels:", levels.to_string(), "", "Differences:"]
    for name in comparisons:
        sub = res[res.comparison == name].pivot_table(index="predictor", columns="k", values="mean_diff").round(3)
        lines += [f"{name}:", sub.to_string(), ""]
        lo = res[res.comparison == name].pivot_table(index="predictor", columns="k", values="ci_lo").round(3)
        hi = res[res.comparison == name].pivot_table(index="predictor", columns="k", values="ci_hi").round(3)
        lines += ["  CI low:", lo.to_string(), "  CI high:", hi.to_string(), ""]
    text = "\n".join(lines)
    with open(f"{OUT}/oracle_basis_summary.txt", "w") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[2]))
    elif sys.argv[1] == "summary":
        summary()
    else:
        raise SystemExit(__doc__)
