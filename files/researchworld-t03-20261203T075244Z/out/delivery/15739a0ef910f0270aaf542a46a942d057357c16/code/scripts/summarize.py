"""Stage 4: pre-registered verdicts per (dataset, model, estimator, budget) cell from the instance-level table.
Criteria (fixed in the Outline before any result): an instance is rank-reliable if P_run[top-3 set == exact top-3 set] >= 0.9
(R runs), magnitude-reliable if the median over runs of ||phi_hat - phi|| / ||phi|| <= 0.10, and passes if both hold.
Instances whose exact 3rd and 4th largest |phi| tie are excluded (counted in n_tied).  A cell is 'sufficient' if >= 95% of
its non-tied instances pass, 'insufficient' if < 80%, else 'depends'.  CIs: cluster bootstrap over (model seed, instance)
units, B resamples.  Output: results/instance_level_{dataset}.parquet and results/cells_{dataset}.csv"""
import argparse, os
import numpy as np
import pandas as pd

P_RANK, REL_MAG, HI, LO = 0.9, 0.10, 0.95, 0.80

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--analysis", default="/hutian/work/analysis")
ap.add_argument("--out", default="results")
ap.add_argument("--B", type=int, default=2000)
a = ap.parse_args()
# E5: exact reference without enumeration (see scripts/highd.py)
REFERENCE = {("arrhythmia", "lr"): "closed_form_lr_logodds", ("arrhythmia", "xgb"): "interventional_treeshap_xgb_margin"}
os.makedirs(a.out, exist_ok=True)
df = pd.read_parquet(f"{a.analysis}/instance_metrics_{a.dataset}.parquet")
df = df.rename(columns={"est": "explainer", "m": "budget", "inst": "instance_id", "seed": "model_seed",
                        "hit3": "p_top3_exact", "pair_jac3": "run_jaccard_top3"})
df["tie_excluded"] = ~df.valid3
df["rank_reliable"] = df.p_top3_exact >= P_RANK
df["magnitude_reliable"] = df.rel_l2_med <= REL_MAG
df["pass"] = df.rank_reliable & df.magnitude_reliable
df.to_parquet(f"{a.out}/instance_level_{a.dataset}.parquet", index=False)

rng = np.random.default_rng(2024)


def verdict(f):
    return "sufficient" if f >= HI else ("insufficient" if f < LO else "depends")


rows = []
for (mdl, est, m), g in df.groupby(["model", "explainer", "budget"]):
    v = g[~g.tie_excluded]
    n = len(v)
    out = dict(dataset=a.dataset, model=mdl, explainer=est, budget=m, d=int(g.d.iloc[0]), mean_evals=g.m_used.mean(),
               n_units=len(g), n_tied=int(g.tie_excluded.sum()), n_used=n, reference=REFERENCE.get((a.dataset, mdl), "exact_enumeration"))
    if n == 0:
        rows.append(out)
        continue
    idx = rng.integers(0, n, (a.B, n))
    for col, key in [("pass", "pass"), ("rank_reliable", "rank"), ("magnitude_reliable", "mag")]:
        x = v[col].to_numpy(float)
        lo, hi = np.quantile(x[idx].mean(1), [0.025, 0.975])
        out[f"frac_{key}"], out[f"frac_{key}_lo"], out[f"frac_{key}_hi"] = x.mean(), lo, hi
    out["verdict"] = verdict(out["frac_pass"])
    out["verdict_ci_certain"] = verdict(out["frac_pass_lo"]) == verdict(out["frac_pass_hi"])
    ps = v.groupby("model_seed")["pass"].mean()
    out["frac_pass_seed_min"], out["frac_pass_seed_max"] = ps.min(), ps.max()
    out["verdict_by_seed"] = "/".join(verdict(x)[0] for x in ps.sort_index())
    out["mean_p_top3_exact"] = v.p_top3_exact.mean()
    out["median_rel_l2"] = v.rel_l2_med.median()
    out["mean_run_jaccard_top3"] = v.run_jaccard_top3.mean()
    rows.append(out)
cells = pd.DataFrame(rows)
cells.to_csv(f"{a.out}/cells_{a.dataset}.csv", index=False, float_format="%.5g")
print(cells.groupby(["explainer", "verdict"]).size().unstack(fill_value=0))
