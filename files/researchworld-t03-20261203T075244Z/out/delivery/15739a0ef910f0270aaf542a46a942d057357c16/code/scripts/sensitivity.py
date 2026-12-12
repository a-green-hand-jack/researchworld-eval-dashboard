"""Robustness of the verdicts to the pre-set thresholds (RQ6).  No new runs: recomputed from results/instance_level_*.parquet.
Variants (one change at a time from the pre-set rule `base` = rank 0.9, magnitude 0.10, top-3, verdict cut-offs 95/80):
  rank0.8, rank0.95            rank threshold P_run[top-k set == exact] >= p
  mag0.05, mag0.20             magnitude threshold, median over runs of ||phi_hat - phi|| / ||phi|| <= t
  top1                         k=1 instead of k=3 (rank criterion on the single top feature; instances with a tied 1st/2nd |phi| excluded)
  cut90_70                     verdict cut-offs 'sufficient' >= 90%, 'insufficient' < 70% (instead of 95/80)
  strict, lenient              all of rank 0.95/mag 0.05/95-80 and rank 0.8/mag 0.20/90-70 together
(k=5 is not available: the per-run files store the top-3 only.)
Arrhythmia LR (additive limiting case, exact for four estimators) is excluded, as in the other E1 cells.
Outputs (results/): sensitivity_cells.csv (dataset, model, explainer, budget, variant -> frac_pass, verdict), sensitivity.csv (same, pooled over the
models of a dataset), sensitivity_summary.csv (per variant: how many of the per-model cell verdicts change, and where the smallest `sufficient` budget moves)."""
import argparse, os
import numpy as np
import pandas as pd

VARIANTS = {  # name: (rank threshold, magnitude threshold, k, HI, LO)
    "base": (0.9, 0.10, 3, 0.95, 0.80),
    "rank0.8": (0.8, 0.10, 3, 0.95, 0.80), "rank0.95": (0.95, 0.10, 3, 0.95, 0.80),
    "mag0.05": (0.9, 0.05, 3, 0.95, 0.80), "mag0.20": (0.9, 0.20, 3, 0.95, 0.80),
    "top1": (0.9, 0.10, 1, 0.95, 0.80),
    "cut90_70": (0.9, 0.10, 3, 0.90, 0.70),
    "strict": (0.95, 0.05, 3, 0.95, 0.80), "lenient": (0.8, 0.20, 3, 0.90, 0.70),
}
SETS = ["pima", "acs_income", "acs_employment", "german", "arrhythmia"]


def verdict(f, hi, lo):
    return np.where(f >= hi, "sufficient", np.where(f < lo, "insufficient", "depends"))


def instance_pass(df, rank_p, mag, k):
    """boolean per row: instance passes both criteria under the variant, and its non-tied flag."""
    hit = df["p_top3_exact"] if k == 3 else df["hit1"]
    ok = df["valid3"] if k == 3 else df["valid1"]
    return ((hit >= rank_p) & (df["rel_l2_med"] <= mag)).to_numpy(), ok.to_numpy()


def cells(df, keys, rank_p, mag, k, hi, lo):
    p, ok = instance_pass(df, rank_p, mag, k)
    t = df[keys].copy()
    t["p"], t["ok"] = p, ok
    t = t[t.ok]
    g = t.groupby(keys).agg(n_used=("p", "size"), frac_pass=("p", "mean")).reset_index()
    g["verdict"] = verdict(g.frac_pass.to_numpy(), hi, lo)
    return g


ap = argparse.ArgumentParser()
ap.add_argument("--results", default="results")
a = ap.parse_args()
df = pd.concat([pd.read_parquet(f"{a.results}/instance_level_{s}.parquet") for s in SETS], ignore_index=True)
df = df[~((df.dataset == "arrhythmia") & (df.model == "lr"))]
per_model, pooled = [], []
for name, (rp, mg, k, hi, lo) in VARIANTS.items():
    for keys, out in ((["dataset", "model", "explainer", "budget"], per_model), (["dataset", "explainer", "budget"], pooled)):
        g = cells(df, keys, rp, mg, k, hi, lo)
        g.insert(len(keys), "variant", name)
        out.append(g)
pm, pl = pd.concat(per_model), pd.concat(pooled)
pm.to_csv(f"{a.results}/sensitivity_cells.csv", index=False, float_format="%.5g")
pl.to_csv(f"{a.results}/sensitivity.csv", index=False, float_format="%.5g")

# summary: verdict changes against `base`, and the smallest budget with verdict `sufficient` per (dataset, model, explainer)
rows = []
order = {"insufficient": 0, "depends": 1, "sufficient": 2}
key = ["dataset", "model", "explainer", "budget"]
b = pm[pm.variant == "base"].set_index(key)


def boundary(g):
    s = g[g.verdict == "sufficient"].budget
    return s.min() if len(s) else np.nan


bb = pm[pm.variant == "base"].groupby(["dataset", "model", "explainer"]).apply(boundary, include_groups=False)
for name in VARIANTS:
    v = pm[pm.variant == name].set_index(key)
    j = b.join(v, rsuffix="_v", how="inner")
    chg = j.verdict != j.verdict_v
    lvl = j.verdict_v.map(order) - j.verdict.map(order)
    vb = pm[pm.variant == name].groupby(["dataset", "model", "explainer"]).apply(boundary, include_groups=False)
    both = pd.concat([bb.rename("b0"), vb.rename("b1")], axis=1)
    reached0, reached1 = both.b0.notna(), both.b1.notna()
    comp = both[reached0 & reached1]
    rows.append(dict(variant=name, n_cells=len(j), n_changed=int(chg.sum()), n_more_lenient=int((lvl > 0).sum()), n_stricter=int((lvl < 0).sum()),
                     n_sufficient=int((j.verdict_v == "sufficient").sum()),
                     n_series=len(both), n_series_boundary_reached_base=int(reached0.sum()), n_series_boundary_reached=int(reached1.sum()),
                     n_series_boundary_moved=int((comp.b0 != comp.b1).sum()) + int((reached0 != reached1).sum()),
                     median_boundary_ratio=float((comp.b1 / comp.b0).median()) if len(comp) else np.nan))
S = pd.DataFrame(rows)
S.to_csv(f"{a.results}/sensitivity_summary.csv", index=False, float_format="%.4g")
print(S.to_string())
