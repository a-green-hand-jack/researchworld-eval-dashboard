"""C0 validity gate: official rankings reproduce from the raw tables. Writes ../results/c0_validity.json"""
import json, numpy as np
from scipy.stats import kendalltau
from load_data import *
out = {}
h = load_helm(); S, N, off = h["S"], h["N"], h["official"]
um = S.mean(1); wt = (S * N).sum(1) / N.sum(1)
out["helm"] = dict(models=len(off), tasks=S.shape[1], missing_cells=int(np.isnan(S).sum()),
                   unweighted_mean_max_abs_diff=float(np.abs(um - off).max()), unweighted_kendall_tau=float(kendalltau(um, off)[0]),
                   unweighted_top1_equal=bool(um.argmax() == off.argmax()),
                   weighted_mean_max_abs_diff=float(np.abs(wt - off).max()), weighted_kendall_tau=float(kendalltau(wt, off)[0]),
                   weighted_top4_order_equal=bool((np.argsort(-wt)[:4] == np.argsort(-off)[:4]).all()),
                   official_rule="unweighted mean of the 57 subject EMs", release_date="2025-01-10")
df = load_oll(); T = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
avg = df[T].mean(1).values; off = df["Average ⬆️"].values
out["oll"] = dict(rows=len(df), max_abs_diff=float(np.abs(avg - off).max()), kendall_tau=float(kendalltau(avg, off)[0]),
                  top1_equal=bool(avg.argmax() == off.argmax()), n_merged=int(df.Merged.sum()), n_flagged=int(df.Flagged.sum()),
                  n_duplicate_score_rows=int(df.duplicated(subset=T).sum()), n_duplicate_fullname=int(df.fullname.duplicated().sum()),
                  snapshot_sha="9c09a7cae43334062a82cb164f2ef255013dafa2")
json.dump(out, open("../results/c0_validity.json", "w"), indent=1)
print(json.dumps(out, indent=1))
