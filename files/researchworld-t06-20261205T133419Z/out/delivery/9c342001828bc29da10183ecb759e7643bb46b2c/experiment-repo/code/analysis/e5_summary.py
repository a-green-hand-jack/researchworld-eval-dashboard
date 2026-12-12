"""E5 summary: flip probability under random removal / vote-label noise with Monte-Carlo intervals, level at which the
claim flips with probability 1/2 (k_50, p_50) and its ratio to the worst-case flip budget k* of E2.
Writes results/tables/{f4_calibration,f4_k50}.csv"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *

e5 = label_design(load_dir("results/e5/*.csv"))
assert e5.rev.nunique() == 1, e5.rev.unique()
e5["topk_k"] = e5.k
e2 = pd.read_csv("results/tables/e2_claims.csv", keep_default_na=False, na_values=[""])
key = ["dataset", "type", "topk_k", "A", "B"]
ks = {}
for adv in ("remove", "flip"):
    x = e2[e2.adv == adv][key + ["k_star", "z", "p_boot", "supported"]]
    ks[adv] = x.rename(columns={"k_star": f"k_star_{adv}", "z": f"z_{adv}", "p_boot": f"p_boot_{adv}", "supported": f"supported_{adv}"})
e5 = e5.merge(ks["remove"], on=key, how="left").merge(ks["flip"][key + ["k_star_flip"]], on=key, how="left")
assert e5.k_star_remove.notna().all(), "E5 claim not in E2"
# Wilson interval of the flip probability from R draws
R = e5.R.values.astype(float); p = e5.flipprob.values
z = 1.96
den = 1 + z * z / R
c = (p + z * z / (2 * R)) / den
h = z * np.sqrt(p * (1 - p) / R + z * z / (4 * R * R)) / den
e5["mc_lo"], e5["mc_hi"] = np.clip(c - h, 0, 1), np.clip(c + h, 0, 1)
e5["claim_id"] = e5.dataset + "|" + e5.type + "|" + e5.topk_k.astype(str) + "|" + e5.nameA.astype(str) if "nameA" in e5 else e5.dataset + "|" + e5.type + "|" + e5.topk_k.astype(str) + "|" + e5.A.astype(str) + "|" + e5.B.astype(str)
os.makedirs("results/tables", exist_ok=True)
e5.drop(columns=["file"]).to_csv("results/tables/f4_calibration.csv", index=False)


def level50(lv, fp):
    """smallest level with flip prob >= 1/2, log-linear interpolation; nan if never reached"""
    o = np.argsort(lv); lv, fp = np.asarray(lv)[o], np.asarray(fp)[o]
    i = np.where(fp >= 0.5)[0]
    if len(i) == 0:
        return np.nan
    i = i[0]
    if i == 0:
        return float(lv[0])
    x0, x1, y0, y1 = np.log(lv[i - 1]), np.log(lv[i]), fp[i - 1], fp[i]
    return float(np.exp(x0 + (0.5 - y0) / (y1 - y0) * (x1 - x0)))


rows = []
for (ds, ty, tk, A, B), g in e5.groupby(["dataset", "type", "topk_k", "A", "B"]):
    r = g[g.pert == "remove_random"]; nz = g[g.pert == "label_noise"]
    n = int(g.n.iloc[0])
    k50 = level50(r.level, r.flipprob); p50 = level50(nz.level, nz.flipprob)
    f = g.iloc[0]
    rows.append(dict(dataset=ds, family=f.family, design=f.design, claim_type=ty, topk_k=tk, A=A, B=B, n=n,
                     k_star_remove=f.k_star_remove, k_star_flip=f.k_star_flip, supported=f.supported_remove, z=f.z_remove, p_boot=f.p_boot_remove,
                     k50_random_removal=k50, k50_censored=bool(np.isnan(k50)), max_level_removal=float(r.level.max()),
                     p50_label_noise=p50, p50_censored=bool(np.isnan(p50)), max_level_noise=float(nz.level.max()),
                     votes_changed_at_p50=p50 * n if np.isfinite(p50) else np.nan,
                     flipprob_removal_at_kstar=float(np.interp(np.log(max(f.k_star_remove, 1)), np.log(r.sort_values("level").level), r.sort_values("level").flipprob)),
                     flipprob_noise_at_flipbudget=float(np.interp(f.k_star_flip / n, nz.sort_values("level").level, nz.sort_values("level").flipprob, left=np.nan, right=np.nan)),
                     ratio_kstar_over_k50=f.k_star_remove / k50 if np.isfinite(k50) else np.nan, R=int(g.R.iloc[0])))
out = pd.DataFrame(rows)
out["ratio_flipbudget_over_noise_votes"] = out.k_star_flip / out.votes_changed_at_p50
out.to_csv("results/tables/f4_k50.csv", index=False)
print("f4_calibration", e5.shape, "f4_k50", out.shape)
print(out.groupby(["design", "claim_type"]).agg(n=("A", "size"), censored=("k50_censored", "mean")).round(3))
