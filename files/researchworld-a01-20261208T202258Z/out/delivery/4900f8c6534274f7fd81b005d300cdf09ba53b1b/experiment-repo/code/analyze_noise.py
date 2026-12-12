"""Summarise E7 noise runs: results/noise_<board>.csv.gz -> results/noise_summary.json.
Per (rule, eps_label): median cost over targets, median / min P(#1) over targets, share of targets with P(#1) >= 0.95.
Rule-dependence under the data-driven margin ('noise'): median pairwise Spearman of cost across the continuous rules, share of
rule pairs with the same cheapest target, median per-target max/min ratio (same definitions as analyze_main.py, targets = those run)."""
import sys, os, json, itertools
import numpy as np, pandas as pd
from scipy.stats import spearmanr
out = {}
for b in ["helm", "ollb"]:
    d = pd.read_csv(f"results/noise_{b}.csv.gz")
    cont = ["mean", "zmean", "median", "trimmed", "min"]
    o = {"n_targets": int(d.target.nunique()), "R": int(d.R.iloc[0]), "table": [], "rule_dependence": {}}
    for (r, e), g in d.groupby(["rule", "eps_label"], sort=False):
        o["table"].append(dict(rule=r, eps_label=e, median_cost=float(g.cost.median()), median_P1=float(g.P1.median()), min_P1=float(g.P1.min()),
                               share_P1_ge_095=float((g.P1 >= 0.95).mean()), median_eps=float(g.eps.median()), n=int(len(g))))
    for e in ["0.1", "1.0", "noise"]:
        w = d[(d.eps_label == e) & d.rule.isin(cont)].pivot(index="target", columns="rule", values="cost")[cont]
        pairs = list(itertools.combinations(cont, 2))
        rho = [spearmanr(w[a], w[c])[0] for a, c in pairs]
        cheap = [w[a].idxmin() == w[c].idxmin() for a, c in pairs]
        ratio = (w.max(axis=1) / w.min(axis=1).clip(lower=1e-9))
        o["rule_dependence"][e] = dict(rho_median=float(np.nanmedian(rho)), rho_min=float(np.nanmin(rho)), same_cheapest=float(np.mean(cheap)),
                                       ratio_median=float(ratio.median()), median_cost_by_rule={k: float(w[k].median()) for k in cont})
    out[b] = o
json.dump(out, open("results/noise_summary.json", "w"), indent=1)
for b, o in out.items():
    print(b, o["n_targets"], "targets, R =", o["R"])
    for e, v in o["rule_dependence"].items(): print(" eps", e, {k: (round(x, 2) if not isinstance(x, dict) else {a: round(c, 1) for a, c in x.items()}) for k, x in v.items()})
