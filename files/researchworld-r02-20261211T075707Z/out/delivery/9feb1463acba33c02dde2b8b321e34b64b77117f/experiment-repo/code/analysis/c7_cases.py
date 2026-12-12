"""C7 case studies (DESIGN.md addendum C): the rule fitted on all K = 3 synthetic cells (results/c7_rule_full.csv) applied to the real cases.
Per case at n_cal = 500: b = share of items with min vote share < 0.01 (the synthetic b is the same functional of the generator);
rule lambda vs the empirically best lambda among raw|lambda, lambda in {0, 1/4, 1/2, 3/4, 1}, by mean log lattice count over the
200 splits (a size relative to the no-conformal region, not an oracle efficiency). Regret = logcount(rule) - logcount(best) >= 0.
Two labelled interval kinds for each paired difference: split-spread (95% t over the 200 splits; understates variability) and
item bootstrap (1000 resamples of the per-item means over the splits in which the item is a test item). No aggregate over cases.
usage: python3 code/analysis/c7_cases.py results/real_raw results/c7_rule_full.csv results/c7_cases.csv"""
import sys, os
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import real_analysis as ra
from compconf.realdata import Case

CASES = ["cifar10h-good", "cifar10h-weak", "snli-deberta", "snli-minilm", "mnli-deberta", "mnli-minilm"]
LAMS = ["0.0", "0.25", "0.5", "0.75", "1.0"]


def main(raw, rulef, out, ncal=500):
    rule = pd.read_csv(rulef).iloc[0]
    df, sums = ra.load(raw)
    rng = np.random.default_rng(20261211)
    rows = []
    for case in CASES:
        grp = f"{case}|{ncal}"
        s = sums[grp]; g = df[df.group == grp]
        Y = Case(case).Y
        b = float((Y.min(1) < 0.01).mean())
        lam_rule = rule.lam_lo if b <= rule.tau else rule.lam_hi
        lc = {l: g[g.method == f"raw|{l}"].set_index("rep").logcount for l in LAMS}
        mean = {l: lc[l].mean() for l in LAMS}
        best = min(mean, key=mean.get)
        rl = f"{lam_rule:g}" if f"{lam_rule:g}" in LAMS else {"0": "0.0", "1": "1.0"}[f"{lam_rule:g}"]

        def diff(a, bm):
            d = (lc[a] - lc[bm]).dropna()
            se = d.std(ddof=1) / np.sqrt(len(d)); h = stats.t.ppf(0.975, len(d) - 1) * se
            ja, jb = s["methods"].index(f"raw|{a}"), s["methods"].index(f"raw|{bm}")
            mi = ra.item_means(s, ja) - ra.item_means(s, jb); mi = mi[~np.isnan(mi)]
            bs = np.array([mi[rng.integers(0, len(mi), len(mi))].mean() for _ in range(ra.NB)])
            return d.mean(), d.mean() - h, d.mean() + h, mi.mean(), *np.percentile(bs, [2.5, 97.5])
        for name, other in (("rule_minus_best", best), ("rule_minus_lam0", "0.0"), ("rule_minus_lam1", "1.0")):
            m, slo, shi, im, ilo, ihi = diff(rl, other)
            rows.append(dict(case=case, K=Y.shape[1], n_items=len(Y), n_cal=ncal, b_case=b, rule_lam=rl, best_lam=best,
                             comparison=name, other=other, diff_split=m, split_lo95=slo, split_hi95=shi,
                             diff_item=im, item_lo95=ilo, item_hi95=ihi, rule_is_best=(rl == best),
                             **{f"logcount_lam{l}": mean[l] for l in LAMS}))
    R = pd.DataFrame(rows); R.to_csv(out, index=False)
    pd.set_option("display.width", 250)
    print(R[["case", "K", "b_case", "rule_lam", "best_lam", "comparison", "diff_split", "split_lo95", "split_hi95", "diff_item", "item_lo95", "item_hi95"]].round(3).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
