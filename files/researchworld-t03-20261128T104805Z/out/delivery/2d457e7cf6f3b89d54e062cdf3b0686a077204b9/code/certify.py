"""In-run certificates for the top-k read-out, calibrated against the exact target on the reruns of run_cell.py.

Usage: FEATURE_RANKINGS_HELPER=/path/to/feature-rankings/HelperFiles/helper.py \
       python certify.py ../results/cell_*.npz --out ../results/tables/certificates.csv

Each rerun of an instance is one build: its certificate decides whether the run's top-k set is delivered as
certified. All rules read the covert_unbiased arm, whose SEs are checked in analyze.py:
- se_bonf: gap z for every pair (i in top-k, j outside) is (|phi_i| - |phi_j|) / sqrt(se_i^2 + se_j^2); the top-k is
  certified when the smallest pair z exceeds the one-sided normal quantile at level DELTA / (k (d - k)) (Bonferroni
  over the pairs; the max-t correction is at most as wide).
- plugin: the same minimum pair z against 1.96 with no correction (the uncorrected in-run test).
- shapk: SHAP@k overlap rule (Kariyappa et al. 2024, Thm 2) on the run's own SEs, eps = 0 (separated intervals);
  shapk_eps: the same with eps = EPS_REL * |phi|_(k) of the run (tolerance relative to the cut).
- gh_set: Goldwasser & Hooker Procedure 2 (set test, helper.test_top_k_set) at level DELTA on the run's SEs.
- gh_order: Goldwasser & Hooker Procedure 1 (helper.find_num_verified) at level DELTA; certifies top-k when at least
  k ranks are verified.
- split_half: two independent runs at half the budget (reruns r and r + R/2); certified when their top-k sets agree;
  delivered = top-k of the average. Costs the same rows as the full budget.
- adaptive (all rules but split_half): budgets double from the smallest level until the rule certifies or the largest
  level is reached; chain r uses rerun r at each level, so the chains are independent runs at every level.

The shapk and gh_* rules are reimplementations of the published stopping and test rules applied to one run; the GH
procedures are the authors' code (github.com/jeremy-goldwasser/feature-rankings, commit d87e3c7), loaded by path
from FEATURE_RANKINGS_HELPER without importing its package.

Outputs per (cell, rule, budget, k): share certified, P(top-k of delivered = top-k phi* | certified) with cluster
bootstrap over instances, and rows per delivered answer. No rule is tuned, so every rerun is a fresh build.
"""
import argparse
import importlib.util
import os
import warnings
import numpy as np
import pandas as pd
from scipy.stats import norm

from analyze import KS, ranking, topk

DELTA = 0.05
EPS_REL = 0.1
BOOT = 2000
ARM = "covert_unbiased"
RULES = ["se_bonf", "plugin", "shapk", "shapk_eps", "gh_set", "gh_order"]


def load_gh():
    """The authors' helper module, loaded by file path (its checkout is not part of this repository)."""
    path = os.environ.get("FEATURE_RANKINGS_HELPER")
    if not path:
        raise SystemExit("set FEATURE_RANKINGS_HELPER to HelperFiles/helper.py of github.com/jeremy-goldwasser/feature-rankings")
    spec = importlib.util.spec_from_file_location("gh_helper", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def min_pair_z(phi, se, k):
    """Smallest standardised gap between the k selected features and the rest (|phi| ranking)."""
    rk = ranking(phi)
    top, rest = rk[:k], rk[k:]
    gap = np.abs(phi[top])[:, None] - np.abs(phi[rest])[None, :]
    scale = np.sqrt(se[top][:, None] ** 2 + se[rest][None, :] ** 2)
    return np.min(gap / scale)


def shapk_ok(phi, se, k, d, eps_rel):
    """Overlap stop of SHAP@k on |phi|: intervals at level DELTA / d per feature (two-sided), stop when
    beta_l - alpha_h <= eps, with alpha_h the lowest lower bound in the top-k and beta_l the highest upper bound outside."""
    a = np.abs(phi)
    z = norm.ppf(1 - DELTA / (2 * d))
    lo = np.maximum(a - z * se, 0.0)
    hi = a + z * se
    rk = ranking(phi)
    eps = eps_rel * a[rk[k - 1]]
    return hi[rk[k:]].max() - lo[rk[:k]].min() <= eps


def certified(rule, phi, se, k, d, gh):
    if rule == "se_bonf":
        return min_pair_z(phi, se, k) > norm.ppf(1 - DELTA / (k * (d - k)))
    if rule == "plugin":
        return min_pair_z(phi, se, k) > 1.96
    if rule == "shapk":
        return shapk_ok(phi, se, k, d, 0.0)
    if rule == "shapk_eps":
        return shapk_ok(phi, se, k, d, EPS_REL)
    if rule == "gh_set":
        return gh.test_top_k_set(phi, se ** 2, k, DELTA) == "reject"
    if rule == "gh_order":
        return gh.find_num_verified(phi, se ** 2, alpha=DELTA, abs=True) >= k
    raise ValueError(rule)


def cluster_ratio(num, den, rng):
    """Ratio of summed counts over instances with a cluster bootstrap interval over instances."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    if den.sum() == 0:
        return np.nan, np.nan, np.nan
    idx = rng.integers(0, len(num), size=(BOOT, len(num)))
    boots = num[idx].sum(axis=1) / np.maximum(den[idx].sum(axis=1), 1e-12)
    return num.sum() / den.sum(), *np.quantile(boots, [0.025, 0.975])


def record(rows, cell, rule, budget, k, cert, correct, cost, rng):
    """cert, correct: (n_inst, R) arrays of 0/1 for the builds; cost: (n_inst, R) rows of the delivered answer."""
    num = (cert * correct).sum(axis=1)
    den = cert.sum(axis=1)
    p, lo, hi = cluster_ratio(num, den, rng)
    rows.append(dict(cell=cell, rule=rule, budget=budget, k=k, certified_share=cert.mean(),
                     p_correct_given_certified=p, lo=lo, hi=hi, n_certified=int(den.sum()),
                     rows_per_answer=cost.mean()))


def analyse(path, rng, gh):
    z = np.load(path, allow_pickle=True)
    arms, budgets = list(z["arms"]), [int(b) for b in z["budgets"]]
    a = arms.index(ARM)
    phi, se, rows, target = z["phi"][:, a], z["se"][:, a], z["rows"][:, a], z["target"]
    n, B, R, d = phi.shape
    cell = os.path.basename(path).replace(".npz", "")
    out = []
    for k in KS:
        tk = [topk(target[i], k) for i in range(n)]
        # fixed budget, one build per rerun
        for b, M in enumerate(budgets):
            hit = np.array([[topk(phi[i, b, r], k) == tk[i] for r in range(R)] for i in range(n)], float)
            cost = rows[:, b]
            for rule in RULES:
                cert = np.array([[float(certified(rule, phi[i, b, r], se[i, b, r], k, d, gh))
                                  for r in range(R)] for i in range(n)])
                record(out, cell, rule, M, k, cert, hit, cost, rng)
            if b > 0:
                # split-half: runs at budget M/2 (reruns r and r + R/2) pooled into one answer at budget M
                agree = np.array([[float(topk(phi[i, b - 1, r], k) == topk(phi[i, b - 1, r + R // 2], k))
                                   for r in range(R // 2)] for i in range(n)])
                pooled = np.array([[float(topk(phi[i, b - 1, r] + phi[i, b - 1, r + R // 2], k) == tk[i])
                                    for r in range(R // 2)] for i in range(n)])
                cost_h = 2 * rows[:, b - 1][:, : R // 2]
                record(out, cell, "split_half", M, k, agree, pooled, cost_h, rng)
        # adaptive: double the budget until the rule certifies; chain r is rerun r at every level
        for rule in RULES:
            stop_cert = np.zeros((n, R))
            stop_correct = np.zeros((n, R))
            stop_cost = np.zeros((n, R))
            for i in range(n):
                for r in range(R):
                    spent = 0
                    for b in range(B):
                        spent += rows[i, b, r]
                        ok = certified(rule, phi[i, b, r], se[i, b, r], k, d, gh)
                        if ok or b == B - 1:
                            stop_cert[i, r] = float(ok)
                            stop_correct[i, r] = float(topk(phi[i, b, r], k) == tk[i])
                            break
                    stop_cost[i, r] = spent
            record(out, cell, f"adaptive_{rule}", "adaptive", k, stop_cert, stop_correct, stop_cost, rng)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rng = np.random.default_rng(0)
    warnings.filterwarnings("ignore", category=RuntimeWarning)  # 0/0 in the authors' test_for_max, read as reject there
    gh = load_gh()
    recs = []
    for path in args.cells:
        recs += analyse(path, rng, gh)
    df = pd.DataFrame(recs)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df)} rows to {args.out}")


if __name__ == "__main__":
    main()
