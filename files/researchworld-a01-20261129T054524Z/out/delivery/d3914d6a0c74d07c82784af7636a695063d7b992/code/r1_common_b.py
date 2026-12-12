"""Pre-registered check R1 (Brief, section 3) on HELM MMLU at a common boost budget.

B_common is the median over targets of the minimal feasible boost of the mean (macro) rule, B*_mean(t)
(results/helm_bstar.csv). At u = B_common, each rule's cheapest plan is computed for every target (targets
ordered by the official macro mean; the top-30 subset is the R1 population). Reported: for each rule pair
(median-type vs mean-family), the share of targets, among those feasible under both, where the first rule
needs strictly more breadth, with a 95% percentile bootstrap over targets. Writes results/helm_r1_common_b.csv.
"""
import csv
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_helm import load  # noqa: E402
from sweep_helm import solve, RULES  # noqa: E402

R1_RULES = RULES + ["plurality", "copeland"]  # plurality and Copeland are solved in sweep_helm.solve; not in the main sweep
from rules import ceilings, verify, score_mean  # noqa: E402

RNG = np.random.default_rng(20261129)

# Organisation of each HELM model (the family for the cluster bootstrap). Matched by name prefix; an unmatched
# model stops the run, so no model is silently left out of a cluster.
ORG = [("Gemma", "Google"), ("Gemini", "Google"), ("PaLM", "Google"), ("Llama", "Meta"), ("Mistral", "Mistral"),
       ("Mixtral", "Mistral"), ("Phi", "Microsoft"), ("OLMo", "AI2"), ("DBRX", "Databricks"), ("DeepSeek", "DeepSeek"),
       ("Qwen", "Alibaba"), ("Yi", "01.AI"), ("Claude", "Anthropic"), ("Amazon", "Amazon"), ("Command", "Cohere"),
       ("Jamba", "AI21"), ("Arctic", "Snowflake"), ("GPT", "OpenAI"), ("Palmyra", "Writer"), ("Solar", "Upstage")]


def org_of(name):
    for prefix, org in ORG:
        if name.startswith(prefix):
            return org
    raise KeyError(f"no organisation for model {name!r}")


def boot_share(x):
    x = np.asarray(x, dtype=float)
    idx = RNG.integers(0, len(x), size=(2000, len(x)))
    m = x[idx].mean(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def boot_share_clustered(x, groups):
    """Share with a 95% bootstrap that resamples whole clusters (organisations) with replacement."""
    x = np.asarray(x, dtype=float)
    groups = np.asarray(groups)
    labels = np.unique(groups)
    sums = np.array([x[groups == g].sum() for g in labels])
    counts = np.array([(groups == g).sum() for g in labels])
    idx = RNG.integers(0, len(labels), size=(2000, len(labels)))
    m = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def main():
    d = load()
    S, names, n = d["scores"], d["models"], d["n_eval"]
    for name in names:
        org_of(name)
    official = score_mean(S)
    order = np.argsort(-official)
    bs = pd.read_csv(os.path.join(HERE, "results", "helm_bstar.csv"))
    bm = pd.to_numeric(bs[bs["rule"] == "mean"]["bstar"], errors="coerce").dropna()
    B = float(bm.median())
    rows = []
    res = {}
    for rule in R1_RULES:
        for g in range(S.shape[0]):
            cap = ceilings(S, g, B)
            cost, br, feas, dvec = solve(rule, S, g, cap, n)
            ok = verify(S, g, dvec, rule, cap=cap, w=n if rule == "micro" else None)[0] if feas else False
            res[(rule, g)] = (feas, br if feas else np.nan, cost if feas else np.nan, int(ok))
    out = os.path.join(HERE, "results", "helm_r1_common_b.csv")
    with open(out, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["B_common", "rule", "target", "official_rank", "feasible", "breadth", "cost", "verified"])
        for rule in R1_RULES:
            for g in range(S.shape[0]):
                feas, br, cost, ok = res[(rule, g)]
                wr.writerow([f"{B:.6f}", rule, names[g], int(1 + (official > official[g]).sum()),
                             int(feas), br, cost, ok])
    print("B_common", round(B, 6), "wrote", out)
    tests = [("median", "mean"), ("median", "maximin"), ("plurality", "mean"), ("plurality", "maximin"),
             ("plurality", "median"), ("mean_rank", "mean"), ("micro", "mean"), ("maximin", "mean")]
    copeland_tests = [("copeland", "mean"), ("copeland", "median"), ("copeland", "maximin"), ("copeland", "plurality")]
    # the Copeland pairs come after the others, so the bootstrap draws of the other pairs are unchanged
    for group in (tests, copeland_tests):
        for pop_name, pop in [("all", np.arange(S.shape[0])), ("top30", order[:30])]:
            for a, b in group:
                pairs = [g for g in pop if res[(a, g)][0] and res[(b, g)][0]]
                if not pairs:
                    continue
                more = np.array([res[(a, g)][1] > res[(b, g)][1] for g in pairs], dtype=float)
                lo, hi = boot_share(more)
                orgs = [org_of(names[g]) for g in pairs]
                clo, chi = boot_share_clustered(more, orgs)
                print(f"{pop_name:5s} breadth({a}) > breadth({b}): {more.mean():.2f} [{lo:.2f},{hi:.2f}] "
                      f"cluster-by-org [{clo:.2f},{chi:.2f}] n={len(pairs)} orgs={len(set(orgs))}")


if __name__ == "__main__":
    main()
