"""Per-model rows (selected methods) and rank-metric rows from raw split files.
usage: 12_per_model_rank.py <raw dir> <out dir>
 per_model.csv: bench, regime, split_id, target model, family, method=sel|est, n, true_score, seed_bias, rmse_over_draws, shift covariates
 rank.csv: per (bench, regime, param, method, n): mean over splits of within-set Spearman/Kendall(tau-b), pooled Spearman, top-10% hit,
           seed sd of Spearman; pairwise accuracy by true-gap bin (pooled over splits and draws)."""
import sys, os, glob, json, numpy as np, pandas as pd
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
KEEP = ["srs|mean", "neyman|ht", "strat|ht", "neyman|diff_src", "neyman|diff_lr", "srs|diff_src", "srs|diff_lr", "srs|diff_rasch", "srs|pred_lr",
        "srs|ridge", "srs|knn", "srs|gpirt_lr", "srs|assessor", "neyman|dsplit_lr", "srs|oracle_lr", "srs|oracle_nn", "srs|poststrat", "srs|reg_src"]
BINS = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
pm, rk = [], []
for f in sorted(glob.glob(os.path.join(raw, "*.npz"))):
    z = np.load(f, allow_pickle=False)
    keys = list(map(str, z["keys"]))
    bench, regime, sid = str(z["bench"]), str(z["regime"]), str(z["split_id"])
    names = z["tgt_names"] if len(z["tgt_names"]) else np.array([f"model{i}" for i in z["tgt"]])
    fam = z["tgt_family"] if len(z["tgt_family"]) else np.array([""] * len(names))
    for i, k in enumerate(keys):
        n_, sel, est = k.split("|")
        if f"{sel}|{est}" in KEEP:
            pm.append(pd.DataFrame(dict(bench=bench, regime=regime, split_id=sid, model=names, family=fam, method=f"{sel}|{est}", n=int(n_),
                                        true_score=z["theta"], seed_bias=z["bias"][i], rmse_over_draws=np.sqrt(z["mse"][i]),
                                        shift_dist=z["nn_dist"], score_gap_to_nearest_source=z["gap"], above_src_max=z["above_src_max"],
                                        is_oracle=est.startswith("oracle"))))
        mt = z["metrics"][i]
        names_m = list(map(str, z["metric_names"]))
        r = dict(bench=bench, regime=regime, split_id=sid, n=int(n_), sel=sel, est=est, n_targets=len(z["theta"]),
                 spearman_within=mt[names_m.index("spearman"), 0], spearman_within_sd_draws=mt[names_m.index("spearman"), 1],
                 kendall_within=mt[names_m.index("kendall"), 0], spearman_pooled=mt[names_m.index("spearman_pooled"), 0],
                 topk_hit=mt[names_m.index("topk"), 0])
        for b in range(5):
            r[f"pair_correct_{BINS[b]}"] = z["pair_correct"][i][b]
            r[f"pair_total_{BINS[b]}"] = z["pair_total"][i][b]
        rk.append(r)
pd.concat(pm).to_parquet(os.path.join(out, "per_model.parquet"), index=False)
rk = pd.DataFrame(rk)
rk.to_csv(os.path.join(out, "rank_by_split.csv"), index=False)
g = rk.groupby(["bench", "regime", "n", "sel", "est"])
agg = g[["spearman_within", "kendall_within", "spearman_pooled", "topk_hit"]].mean()
for b in BINS:
    c, t = g[f"pair_correct_{b}"].sum(), g[f"pair_total_{b}"].sum()
    agg[f"pair_acc_{b}"] = c / t.where(t > 0)
    agg[f"pair_pairs_{b}"] = t
agg["n_splits"] = g.size()
agg.reset_index().to_csv(os.path.join(out, "rank.csv"), index=False)
print(len(rk), "rank rows by split;", len(agg), "rank rows")
