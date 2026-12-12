"""LAYOUT-ONLY synthetic cell_summary. NOT results: written to a scratch dir, never delivered.
Usage: make_fixture.py OUTDIR"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(0)
rows = []
for ds, d in [("DatasetA", 8), ("DatasetB", 10), ("DatasetC", 20), ("DatasetD", 10), ("DatasetE", 18)]:
    for m in ["LR", "RF", "GBDT", "MLP"]:
        if (ds, m) == ("DatasetD", "RF"):
            continue
        for arm in ["A_K", "A_P", "B"]:
            budgets = [2 * d * 100, 4 * d * 100, 8 * d * 100, 16 * d * 100, (2 * d + 2048) * 100]
            for b in budgets:
                for meas, k, thr in [("top1_agree", 1, 0.95), ("jaccard_k", 3, 0.8)]:
                    p = float(np.clip(0.3 + 0.1 * np.log2(b / 1600), 0, 1))
                    rows.append(dict(dataset=ds, d=d, tied_share=0.1, model=m, arm=arm, budget_evals=b,
                                     is_default_budget=(b == budgets[-1]) and arm != "B", enumerates_exactly=(d <= 10 and arm != "B"),
                                     k=k, stratum="non_tied@0.05", measure=meas, threshold=thr,
                                     n_instances=200, n_non_tied=150, pass_share=p,
                                     ci_lo=max(p - .07, 0), ci_hi=min(p + .07, 1)))
pd.DataFrame(rows).to_csv(out / "cell_summary.csv", index=False)

# ---- the other tables (layout-only, random numbers) ----
dsets = [("DatasetA", 8), ("DatasetB", 10), ("DatasetC", 20), ("DatasetD", 10), ("DatasetE", 18)]
models = ["LR", "RF", "GBDT", "MLP"]
inst = []
for ds, d in dsets:
    for m in models:
        for i in range(60):
            g = 10 ** rng.uniform(-3, -0.5)
            for k in (1, 3):
                p = 1 / (1 + 0.02 / g)
                inst.append(dict(dataset=ds, d=d, model=m, model_seed=0, arm="B", n_coalitions=8 * d,
                                 budget_evals=800 * d, is_default_budget=False, k=k, instance=i,
                                 top1_agree=float(rng.random() < p), jaccard_k=float(np.clip(p + rng.normal(0, .1), 0, 1)),
                                 gap_over_S=g, tied_t005=g < .05, ref_kind="enumeration"))
pd.DataFrame(inst).to_csv(out / "instance_agreement.csv", index=False)
pd.DataFrame([dict(dataset=ds, model=m, arm="B", k=k, measure=me, effect=rng.uniform(0, .2),
                   ci_lo=0.0, ci_hi=0.3) for ds, d in dsets for m in models
              for me, k in (("top1_agree", 1), ("jaccard_k", 3))]).assign(stratum="non_tied@0.05", d=lambda x: x.dataset.map(dict(dsets))).to_csv(out / "doubling_effect.csv", index=False)
vc = []
for ds, d in dsets:
    for m in models:
        for bud in ([16 * d] + ([2 * d + 2048] if d >= 12 else [])):
            for src, base in (("explainer", .9), ("background", .8), ("retrain", .6)):
                v = float(np.clip(base + rng.normal(0, .08), 0, 1))
                vc.append(dict(dataset=ds, model=m, budget=bud, source=src, n_instances=100,
                               top1=v, top1_lo=v - .05, top1_hi=min(1, v + .05),
                               jac3=min(1, v + .05), jac3_lo=v, jac3_hi=1.0))
        v = float(rng.uniform(.6, .9))
        vc.append(dict(dataset=ds, model=m, budget=0, source="retrain_exact", n_instances=100,
                       top1=v, top1_lo=v - .05, top1_hi=min(1, v + .05), jac3=min(1, v + .05), jac3_lo=v, jac3_hi=1.0))
pd.DataFrame(vc).to_csv(out / "variance_components.csv", index=False)
pd.DataFrame([dict(diagnostic=n, metric="auroc", value=v, ci_lo=v - .05, ci_hi=v + .05) for n, v in
              [("gap only", .7), ("prediction margin", .55), ("Covert-Lee SE", .75), ("coalition bootstrap", .8),
               ("budget only", .6)]]).to_csv(out / "diagnostics_summary.csv", index=False)
pd.DataFrame([dict(policy=p, mean_evals=e, reproducibility=min(1, a + .1 * np.log2(e / 1e3)), ci_lo=a - .05 + .1 * np.log2(e / 1e3), ci_hi=min(1, a + .05 + .1 * np.log2(e / 1e3)))
              for p, a in [("always trust", .4), ("one larger run", .45), ("diagnostic-triggered rerun", .5)]
              for e in (1e3, 2e3, 4e3, 8e3)]).to_csv(out / "adaptive_curve.csv", index=False)
pd.DataFrame([dict(dataset=ds, d=d, model=m, role="validation case" if m != "MLP" else "sampling is the practice",
                   arm="B", conclusion=c, budget_label="8d", pass_share=.8, ci_lo=.7, ci_hi=.9,
                   all_share=.7, tied_share=.1, verdict="inconclusive") for ds, d in dsets for m in models
              for c in ("top-1", "top-3")]).to_csv(out / "verdict_table.csv", index=False)
pd.DataFrame([dict(measure=m, predicted=p, simulated=min(1, p + 0.02), sim_lo=max(0, p - .06), sim_hi=min(1, p + .05))
              for m in ("top-1", "top-3 Jaccard") for p in (.3, .5, .7, .9)]).to_csv(out / "linear_validation.csv", index=False)
pd.DataFrame([dict(dataset=ds, d=d, model=m, arm=a, budget_label="default" if a in ("A_K", "A_P") else "8d",
                   is_default_budget=a in ("A_K", "A_P"), enumerates_exactly=(d <= 10 and a in ("A_K", "A_P")),
                   noise=.8, noise_lo=.7, noise_hi=.9, bias=.9, bias_lo=.8, bias_hi=.95)
              for ds, d in dsets[:3] for m in models[:2] for a in ("A_K", "A_P", "B", "D")]).to_csv(out / "noise_bias.csv", index=False)
d3 = pd.read_csv(out / "diagnostics_summary.csv")
pd.concat([d3, d3.assign(metric="precision_at_abstain_20")]).to_csv(out / "diagnostics_summary.csv", index=False)

pd.DataFrame([dict(dataset=ds, model=m, cell=f"s{r}b0", acc=.75 + rng.normal(0, .01), auc=.8 + rng.normal(0, .01))
              for ds, d in dsets for m in models for r in range(5)]).to_csv(out / "model_accuracy.csv", index=False)

# ---- rename to analysis's published naming so the loader's normalisation is exercised ----
inv_arm = {"A_K": "A_default_kernel", "A_P": "A_default_permutation", "B": "B_paired_l1off", "D": "D_permutation_antithetic"}
inv_ds = {"DatasetA": "pima", "DatasetB": "gmsc", "DatasetC": "german", "DatasetD": "acsincome", "DatasetE": "acspubcov"}
cs = pd.read_csv(out / "cell_summary.csv")
cs = cs.drop(columns=["d", "tied_share"]).rename(columns={"ci_lo": "pass_lo", "ci_hi": "pass_hi"})
cs["stratum"] = "non_tied_t005"; cs["model_seed"] = 0
cs["n_non_tied"] = 150; cs["n_instances"] = 200
cs["arm"] = cs.arm.map(inv_arm); cs["dataset"] = cs.dataset.map(inv_ds)
cs = cs[cs.arm != "A_default_permutation"]   # as delivered: A_P only on a validation subset
cs.to_csv(out / "cell_summary.csv", index=False)
ia = pd.read_csv(out / "instance_agreement.csv")
ia["arm"] = ia.arm.map(inv_arm); ia["dataset"] = ia.dataset.map(inv_ds)
ia.to_csv(out / "instance_agreement.csv", index=False)
lv = []
for g in range(10):
    for arm in ("E_mc_plain", "D_permutation_antithetic"):
        for n in (1, 2, 4, 8, 16, 32):
            p = float(np.clip(0.3 + 0.1 * np.log2(n) + rng.normal(0, .05), 0, 1)); q = min(1, p + 0.1)
            lv.append(dict(game=g, arm=arm, n_samples=n, n_coalitions=5 * n, gap1_over_S=.01, gap3_over_S=.05, sd_rel=.3,
                           top1_sim=p + rng.normal(0, .02), top1_pred=p, jac3_sim=q + rng.normal(0, .02), jac3_pred=q, maxerr_mean=.01))
pd.DataFrame(lv).to_csv(out / "linear_validation.csv", index=False)
for nm in ("doubling_effect", "variance_components", "verdict_table", "model_accuracy"):
    t = pd.read_csv(out / f"{nm}.csv"); t["dataset"] = t.dataset.map(inv_ds)
    if "arm" in t: t["arm"] = t.arm.map(inv_arm)
    t.to_csv(out / f"{nm}.csv", index=False)
nbt = pd.read_csv(out / "noise_bias.csv"); nbt["dataset"] = nbt.dataset.map(inv_ds); nbt["arm"] = nbt.arm.map(inv_arm)
nbt.to_csv(out / "noise_bias.csv", index=False)
