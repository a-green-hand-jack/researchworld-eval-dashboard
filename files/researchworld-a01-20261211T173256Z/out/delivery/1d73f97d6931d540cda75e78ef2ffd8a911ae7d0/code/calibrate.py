"""Calibration of the boost budget B from observed base -> fine-tune gains on the Open LLM Leaderboard (`contents`, normalised scores).
Pairs: child with a resolvable parent (`Base Model`) on the board, neither merged nor flagged, on the hub, child Type fine-tuned/chat/continuously pretrained.
Outputs: results/calib_pairs.csv (one row per pair), results/calib_quantiles.csv (per benchmark and stratum: quantiles of the gain with a
bootstrap CI that resamples base models), results/calib_reach.csv (price of first place when reach_j = s_j + q_j, q = the gain quantile).
Usage: calibrate.py [--targets 30]"""
import sys, os, argparse
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb import boards as BD, price as P
from ltb.stats import cluster_boot
ap = argparse.ArgumentParser(); ap.add_argument("--targets", type=int, default=30); args = ap.parse_args()
raw = pd.read_csv(os.path.join(BD.BOARDS_DIR, "olb_main.csv")).drop_duplicates("fullname", keep="last")
raw = raw[(~raw.Merged) & (~raw.Flagged) & (raw["Available on the hub"])]
par = raw.set_index("fullname")
ch = raw[raw["Base Model"].isin(par.index) & (raw["Base Model"] != raw.fullname) & raw.Type.str.contains("fine-tuned|chat|continuously")].copy()
B = BD.OLB_BENCH
rows = []
for _, r in ch.iterrows():
    p = par.loc[r["Base Model"]]
    rows.append(dict(child=r.fullname, parent=r["Base Model"], parent_params=p["#Params (B)"], type=r.Type, **{b: r[b] - p[b] for b in B}))
pairs = pd.DataFrame(rows); pairs["size"] = pd.cut(pairs.parent_params, [0, 3, 9, 20, 40, 1000], labels=["<=3B", "3-9B", "9-20B", "20-40B", ">40B"])
os.makedirs("results", exist_ok=True); pairs.to_csv("results/calib_pairs.csv", index=False)
qs = [.5, .75, .9, .95, .99]
rows = []
for name, sub in [("all", pairs)] + [(f"size={s}", g) for s, g in pairs.groupby("size", observed=True)]:
    for b in B:
        for q in qs:
            st = lambda v, q=q: np.nanquantile(v, q)
            pt, lo, hi = cluster_boot(sub[b].values, sub.parent.values, st, n=1000)
            rows.append(dict(stratum=name, bench=b, q=q, n=len(sub), n_bases=sub.parent.nunique(), gain=pt, lo=lo, hi=hi))
Q = pd.DataFrame(rows); Q.to_csv("results/calib_quantiles.csv", index=False)
print(len(pairs), "pairs,", pairs.parent.nunique(), "bases"); print(Q[(Q.stratum == "all")].pivot(index="bench", columns="q", values="gain").round(2))
# price under empirical-gain reach on the benchmark board (top targets)
bd = BD.load_olb_main(); S = bd.S; m = S.shape[1]; order = np.argsort(-bd.official()); out = []
for q in [.9, .99]:
    gq = np.array([Q[(Q.stratum == "all") & (Q.bench == b) & (Q.q == q)].gain.iloc[0] for b in B]).clip(min=0)
    for t in [int(i) for i in order[:args.targets]]:
        for rule in ["mean", "median", "min", "borda", "plurality", "copeland"]:
            a = np.ones(m) / m if rule == "mean" else None
            r = P.price(rule, S, t, np.minimum(S[t] + gq, 100.0), a=a)
            out.append(dict(q=q, target=bd.models[t], rule=rule, **r))
R = pd.DataFrame(out); R.to_csv("results/calib_reach.csv", index=False)
print(R.groupby(["q", "rule"]).feas.mean().unstack().round(2))
