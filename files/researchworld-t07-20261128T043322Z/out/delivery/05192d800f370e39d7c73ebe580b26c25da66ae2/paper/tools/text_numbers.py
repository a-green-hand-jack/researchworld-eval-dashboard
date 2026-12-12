"""Numbers quoted in the text of the paper, read from results/ (usage: python3 paper/tools/text_numbers.py [RESULTS_DIR])."""
import sys
import numpy as np
import pandas as pd

R = sys.argv[1] if len(sys.argv) > 1 else "results"
pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_columns", 40)
cs = pd.read_csv(f"{R}/cell_summary.csv")
pr = pd.read_csv(f"{R}/primary.csv")
pw = pd.read_csv(f"{R}/primary_without_pilot_exposed.csv")
cl = pd.read_csv(f"{R}/ceiling.csv")

print("== pooled ratio, selected cells (sel|est), n in 50,200")
for sel, est in [("neyman", "diff_src"), ("neyman", "diff_lr"), ("neyman", "dsplit_lr"), ("strat", "ht"), ("strat", "diff_src"), ("srs", "ridge"),
                 ("srs", "knn"), ("srs", "pirt_lr"), ("srs", "pirt_rasch"), ("srs", "gpirt_lr"), ("srs", "assessor"), ("anchor_det", "anchor_w"),
                 ("info_det", "pirt_lr"), ("info_det", "pirt_rasch"), ("srs", "diff_lr"), ("srs", "diff_src"), ("srs", "oracle_lr"), ("neyman", "oracle_lr"),
                 ("neyman", "oracle_nn"), ("srs", "oracle_nn"), ("neyman", "ht"), ("srs", "ht"), ("srs", "poststrat"), ("strat", "poststrat"), ("neyman", "hajek"),
                 ("srs", "reg_src"), ("strat", "diff_lr"), ("anchor", "anchor_w")]:
    d = pr[(pr.sel == sel) & (pr.est == est) & pr.n.isin([50, 200])]
    if len(d):
        print(f"-- {sel}|{est}")
        print(d[["regime", "n", "k_bench", "wins", "pooled_ratio", "lo", "hi", "median_ratio", "worst_ratio"]].round(3).to_string(index=False))

print("\n== without pilot-exposed, neyman|diff_src/diff_lr/dsplit_lr")
d = pw[(pw.sel == "neyman") & pw.est.isin(["diff_src", "diff_lr", "dsplit_lr"]) & pw.n.isin([50, 200])]
print(d[["regime", "n", "est", "k_bench", "wins", "pooled_ratio", "lo", "hi", "p_noninf_holm"]].round(3).sort_values(["regime", "n", "est"]).to_string(index=False))

print("\n== coverage95 (mean over benchmarks, median, worst) by regime/n for CI estimators")
c = cs[cs.n.isin([50, 200]) & cs.coverage95.notna()]
for sel, est in [("neyman", "diff_src"), ("neyman", "diff_lr"), ("neyman", "diff_rasch"), ("strat", "ht"), ("neyman", "ht"), ("srs", "ht"), ("srs", "diff_src"), ("srs", "diff_lr"), ("strat", "diff_src"), ("strat", "diff_lr")]:
    d = c[(c.sel == sel) & (c.est == est)]
    if len(d):
        g = d.groupby(["regime", "n"]).coverage95.agg(["mean", "median", "min", "count"]).round(3)
        print(f"-- {sel}|{est}"); print(g)
