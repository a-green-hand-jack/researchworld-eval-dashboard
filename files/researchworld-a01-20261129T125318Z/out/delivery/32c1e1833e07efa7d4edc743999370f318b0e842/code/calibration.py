"""Calibration of the boost scale from observed (base, fine-tune) pairs on the Open LLM Leaderboard `contents` snapshot.
   python code/calibration.py <contents.parquet> <out_dir>
A pair is a non-merged child whose `Base Model` (merge markers stripped) is the fullname of a board row (bfloat16 row preferred).
Gain = child - parent on the board's normalised 0-1 scale, per task. Written: pairs (one row per pair) and a per-parent-size summary
(counts, number of distinct bases, quantiles of the per-task gain and of the largest per-task gain), with a cluster-by-base bootstrap CI of the median."""
import sys, numpy as np, pandas as pd
T = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
c = pd.read_parquet(sys.argv[1]); out = sys.argv[2]
c = c[~c["Merged"].astype(bool) & ~c["Flagged"].astype(bool)].copy()
c["bm"] = c["Base Model"].astype(str).str.replace(r"\s*\(Merge\)$", "", regex=True)
pref = c.sort_values("Precision", key=lambda s: (s != "bfloat16")).drop_duplicates("fullname").set_index("fullname")
rows = []
for _, r in c.iterrows():
    if r["bm"] in pref.index and r["bm"] != r["fullname"]:
        p = pref.loc[r["bm"]]
        g = {t: (r[t] - p[t]) / 100 for t in T}
        rows.append(dict(child=r["fullname"], parent=r["bm"], parent_params=p["#Params (B)"], child_params=r["#Params (B)"],
                         child_type=r["Type"], **g))
P = pd.DataFrame(rows).dropna(subset=T)
P["max_gain"] = P[T].max(1); P["mean_gain"] = P[T].mean(1)
bins = [0, 1, 3, 8, 20, 50, 1e9]; labs = ["<1B", "1-3B", "3-8B", "8-20B", "20-50B", ">=50B"]
P["bucket"] = pd.cut(P.parent_params, bins, labels=labs, right=False)
P.to_csv(f"{out}/calib_pairs.csv", index=False)
rng = np.random.default_rng(7); S = []
for b, g in P.groupby("bucket", observed=True):
    bases = g.parent.unique(); row = dict(bucket=b, pairs=len(g), bases=len(bases), top_base_share=g.parent.value_counts().iloc[0] / len(g))
    for name in T + ["max_gain", "mean_gain"]:
        v = g[name].values
        row[f"{name}_p50"], row[f"{name}_p90"], row[f"{name}_max"] = np.median(v), np.quantile(v, .9), v.max()
    # cluster bootstrap by base of the median of the largest per-task gain
    grp = {k: x.max_gain.values for k, x in g.groupby("parent")}
    med = []
    for _ in range(500):
        pick = rng.choice(len(bases), len(bases)); med.append(np.median(np.concatenate([grp[bases[i]] for i in pick])))
    row["max_gain_p50_ci_lo"], row["max_gain_p50_ci_hi"] = np.quantile(med, [.025, .975])
    S.append(row)
pd.DataFrame(S).to_csv(f"{out}/calib_summary.csv", index=False)
# spillover matrix: mean gain on task j' per unit gain on j (OLS slope of gain_j' on gain_j over pairs with parent < 20B)
sub = P[P.parent_params < 20]
M = pd.DataFrame({a: {b: np.polyfit(sub[a], sub[b], 1)[0] for b in T} for a in T})
M.to_csv(f"{out}/calib_spillover.csv"); print(pd.DataFrame(S)[["bucket", "pairs", "bases", "max_gain_p50", "max_gain_p90", "max_gain_max"]]); print(M.round(2))
