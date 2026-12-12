"""C6/C7 sensitivities: rank-1 costs under alternative sigma, N, ceilings, crowded-top subsets; stability of the rule order and of the target order.
Compares each configuration with the headline (main, sigma=top50sd, N=50, ceiling a) on the same targets, score space, r=1."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr, kendalltau
from common import *

RULES = ["mean", "geomean", "pm-1", "min", "median", "q_top", "q_low", "max", "pm0.5", "pm2", "official"]


def cfg_table(tag, bn, ref):
    d = results(tag, bn)
    d = d[(d.space == "score") & (d.r == 1) & (d.target_set == "top")]
    out = []
    for g in (1.0, 2.0, 4.0):
        x = d[d.gamma == g].pivot_table(index="target", columns="rule", values="cost", aggfunc="first")
        rf = ref[(ref.gamma == g)].pivot_table(index="target", columns="rule", values="cost", aggfunc="first")
        common = x.index.intersection(rf.index)
        for rn in x.columns:
            a = x.loc[common, rn].replace([np.inf], np.nan); b0 = rf.loc[common, rn].replace([np.inf], np.nan)
            ok = a.notna() & b0.notna()
            rho = spearmanr(a[ok], b0[ok]).correlation if ok.sum() > 5 and a[ok].std() > 0 and b0[ok].std() > 0 else np.nan
            out.append(dict(tag=tag, board=bn, gamma=g, rule=rn, n=len(x), feasible=float(np.isfinite(x[rn]).mean()),
                            median_cost=float(np.nanmedian(x[rn].replace(np.inf, np.nan))),
                            median_cost_ref=float(np.nanmedian(b0)) if len(b0) else np.nan, target_order_rho=rho))
        # rule order stability
        mc = x.replace(np.inf, np.nan).median(); mr = rf.replace(np.inf, np.nan).median()
        cr = [c for c in mc.index if c in mr.index and np.isfinite(mc[c]) and np.isfinite(mr[c])]
        tau = kendalltau(mc[cr], mr[cr]).statistic if len(cr) > 3 else np.nan
        out.append(dict(tag=tag, board=bn, gamma=g, rule="RULE_ORDER_TAU", n=len(cr), median_cost=tau))
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    rows = []
    for bn in ("oll", "helm"):
        try:
            ref = results("main", bn)
        except ValueError:
            print("main not ready for", bn); continue
        ref = ref[(ref.space == "score") & (ref.r == 1)]
        for f in sorted(glob.glob(f"{ROOT}/results/raw/sens_*_{bn}_s0.parquet")):
            tag = os.path.basename(f).split(f"_{bn}")[0]
            rows += cfg_table(tag, bn, ref)
    T = pd.DataFrame(rows); T.to_csv(f"{ROOT}/results/tables/sensitivity.csv", index=False)
    print(T[T.rule == "RULE_ORDER_TAU"])
    print(T[(T.gamma == 2.0) & T.rule.isin(["mean", "median", "min", "geomean"])])
