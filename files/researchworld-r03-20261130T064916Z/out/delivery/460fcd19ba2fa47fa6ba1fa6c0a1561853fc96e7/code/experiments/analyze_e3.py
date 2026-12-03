"""E3: (i) group-transfer, (ii) cost-aware.  usage: python3 experiments/analyze_e3.py <out_dir>
Primary family (PREREG amendment 1): group: {aopt_group, greedy_ridge, kmedoids} - random at k=5 x groups {Retrieval, Classification, Clustering, STS} + aopt_group - aopt (12+4);
cost: aopt_comp_cost - random and aopt_comp_cost - aopt_comp at budgets {10,30,100} s (6).  Holm within each of the two families; everything else exploratory."""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
pd.set_option("display.width", 220)
# ---------------- group transfer
G = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob("/hutian/results/e3_group_A_[0-9].parquet"))], ignore_index=True)
print("group: splits", G.split.nunique(), "rows", len(G))
PM = per_model(G, ["group", "selector", "method", "k"], ["mse", "pairacc"])
bt = Boot(PM.model.unique())
rows = []
def get(g, sel, met, k, col="mse"):
    return bt.vec(PM[(PM.group == g) & (PM.selector == sel) & (PM.method == met) & (PM.k == k)], col)
for g in sorted(PM.group.unique()):
    for met in ["fa", "ridge"]:
        for k in sorted(PM.k.unique()):
            r = get(g, "random", met, k); a = get(g, "aopt", met, k)
            for sel in [s for s in PM.selector.unique() if s != "random"]:
                v = get(g, sel, met, k)
                if np.isnan(v).all(): continue
                s = bt.stat(v - r); rows.append(dict(group=g, method=met, k=k, selector=sel, comparison="minus_random", **s, rel=s["mean"] / np.nanmean(r), mse_random=np.nanmean(r), mse_sel=np.nanmean(v)))
                if sel == "aopt_group":
                    s = bt.stat(v - a); rows.append(dict(group=g, method=met, k=k, selector=sel, comparison="minus_aopt_groupblind", **s, rel=s["mean"] / np.nanmean(a), mse_random=np.nanmean(a), mse_sel=np.nanmean(v)))
R = pd.DataFrame(rows)
fam = R[(R.method == "fa") & (R.k == 5) & R.group.isin(["Retrieval", "Classification", "Clustering", "STS"]) &
        (((R.comparison == "minus_random") & R.selector.isin(["aopt_group", "greedy_ridge", "kmedoids"])) | ((R.comparison == "minus_aopt_groupblind") & (R.selector == "aopt_group")))].copy()
fam["holm_reject"], fam["p_holm"] = holm(fam.p.values)
R.to_csv(f"{out}/e3_group_all.csv", index=False); fam.to_csv(f"{out}/e3_group_primary.csv", index=False)
print("\nGROUP PRIMARY (negative = better than comparator; FA inference, k=5):"); print(fam[["group", "selector", "comparison", "mean", "lo", "hi", "p_holm", "holm_reject", "rel", "mse_random", "mse_sel"]].round(4).to_string(index=False))
cur = PM[(PM.method == "fa")].groupby(["group", "selector", "k"]).mse.mean().apply(np.sqrt).unstack("selector")
print("\nRMSE (FA) by group and k, selected selectors"); print(cur[["random", "aopt", "aopt_group", "greedy_ridge", "kmedoids", "oracle"]].round(3).to_string())
cur.to_csv(f"{out}/e3_group_rmse_curves.csv")

# ---------------- cost-aware
for blk in ["A", "E"]:
    f = f"/hutian/results/e3_cost_{blk}.parquet"
    if not os.path.exists(f): continue
    C = pd.read_parquet(f); print(f"\ncost block {blk}: splits", C.split.nunique())
    BUD = [10, 30, 100, 300, 1000]
    # anchor at zero cost: the history-mean prediction (method 'mean'), same split and model
    anchor = C[(C.method == "mean") & (C.k == 1)].groupby(["split", "model"]).mse.mean()
    rows = []
    for (sel, met), g in C[C.method.isin(["fa", "ridge"])].groupby(["selector", "method"]):
        for (sp, m), h in g.groupby(["split", "model"]):
            h = h.sort_values("k"); c = h.cost.values; e = h.mse.values; a = anchor.get((sp, m), np.nan)
            for b in BUD:
                if b < c[0]: val = a              # cannot afford the first grid point -> history mean only
                elif b >= c[-1]: val = e[-1]
                else: val = np.interp(np.log(b), np.log(c), e)
                rows.append((sel, met, b, sp, m, val))
    I = pd.DataFrame(rows, columns=["selector", "method", "budget", "split", "model", "mse"])
    P = I.groupby(["selector", "method", "budget", "model"], as_index=False).mse.mean()
    bt = Boot(P.model.unique()); rows = []
    for met in ["fa", "ridge"]:
        for b in BUD:
            gv = lambda s: bt.vec(P[(P.selector == s) & (P.method == met) & (P.budget == b)], "mse")
            for sel in P.selector.unique():
                for ref in ["random", "aopt_comp"]:
                    if sel == ref: continue
                    v, r = gv(sel), gv(ref)
                    if np.isnan(v).all() or np.isnan(r).all(): continue
                    s = bt.stat(v - r); rows.append(dict(block=blk, method=met, budget=b, selector=sel, ref=ref, **s, rel=s["mean"] / np.nanmean(r), mse_ref=np.nanmean(r), mse_sel=np.nanmean(v)))
    R = pd.DataFrame(rows)
    fam = R[(R.method == "fa") & R.budget.isin([10, 30, 100]) & (R.selector == "aopt_comp_cost") & R.ref.isin(["random", "aopt_comp"])].copy()
    fam["holm_reject"], fam["p_holm"] = holm(fam.p.values)
    R.to_csv(f"{out}/e3_cost_{blk}_all.csv", index=False); fam.to_csv(f"{out}/e3_cost_{blk}_primary.csv", index=False)
    print(f"COST PRIMARY block {blk} (error at equal total cost; negative = cost-aware better):"); print(fam[["budget", "selector", "ref", "mean", "lo", "hi", "p_holm", "holm_reject", "rel", "mse_ref", "mse_sel"]].round(4).to_string(index=False))
    cur = P[P.method == "fa"].groupby(["budget", "selector"]).mse.mean().apply(np.sqrt).unstack("selector"); print("RMSE (FA) at equal cost"); print(cur.round(3).to_string()); cur.to_csv(f"{out}/e3_cost_{blk}_rmse_by_budget.csv")
    cc = C[(C.method == "fa")].groupby(["selector", "k"]).cost.mean().unstack("selector"); print("mean cost of the chosen set by k"); print(cc.round(0).to_string())
