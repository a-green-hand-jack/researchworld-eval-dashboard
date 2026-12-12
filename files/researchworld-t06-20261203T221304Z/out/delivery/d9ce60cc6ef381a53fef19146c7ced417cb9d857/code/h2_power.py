"""Detectable spread of the H2 test: planted effects in log kappa_m of the REAL claim table (z >= 2, uncensored, vote unit), same estimator
and dataset-level bootstrap as hyp.py (hyp.h2_stats / hyp.h2_boot), the real number of datasets (Arena, MT human, MT GPT-4, NBA seasons).
usage: h2_power.py -> results/h2_power.csv, results/h2_power_detail.json
A  random dataset intercepts a_d ~ N(0, s^2) added to every dataset, exp(s) in {1 (null), 1.25, 1.5, 2, 3}; REPS plants each; bootstrap on the first BREPS.
B  one design shifted by a factor c in {1.25, 1.5, 2, 3} (all its datasets): crowd (Arena, 1 dataset), expert (MT human, 1), llm_judge (MT GPT-4, 1), sports (all NBA seasons).
Verdict rule as in H2: supported if the upper bound of exp(SD) <= 2, refuted if the lower bound > 2, else inconclusive."""
import json
import numpy as np, pandas as pd
import analysis_load as L, hyp

REPS, BREPS, NB = 20, 6, 300
d = hyp.select(L.load()); d["ds_id"] = d.dataset
out, det = [], {}
for fam in hyp.FAMS:
    x = d[(d.family == fam) & ~d.censored].copy(); x["y0"] = hyp.lk(x, "N_eff_model")
    dsets = x.ds_id.unique(); des_of = x.groupby("ds_id").design.first()
    base = hyp.h2_stats(x.assign(y=x.y0), "y")
    hyp.rng = np.random.default_rng(20261204)
    # A: random dataset intercepts
    for ef in (1.0, 1.25, 1.5, 2.0, 3.0):
        pts, pts_des, ver = [], [], []
        for r in range(REPS):
            a = dict(zip(dsets, hyp.rng.normal(0, np.log(ef), len(dsets))))
            x["y"] = x.y0 + x.ds_id.map(a)
            st = hyp.h2_stats(x, "y"); pts.append(np.exp(st["sd_dataset"])); pts_des.append(np.exp(st["sd_design"]))
            if r < BREPS:
                lo, hi = np.exp(hyp.h2_boot(x, "y", NB)["sd_dataset"]); ver.append(hyp.verdict(lo, hi))
        out.append(dict(family=fam, scenario="A random dataset intercepts", planted_exp_sd=ef, planted_design=None,
                        est_exp_sd_dataset_mean=float(np.mean(pts)), est_exp_sd_dataset_min=float(np.min(pts)), est_exp_sd_dataset_max=float(np.max(pts)),
                        est_exp_sd_design_mean=float(np.mean(pts_des)), n_plants=REPS, n_boot_plants=BREPS,
                        verdict_counts=json.dumps({v: ver.count(v) for v in set(ver)})))
        print(out[-1], flush=True)
    # B: one design shifted
    for des, lab in (("arena55k", "crowd"), ("mtbench_human", "expert"), ("mtbench_gpt4", "llm_judge"), ("nba", "sports")):
        for c in (1.25, 1.5, 2.0, 3.0):
            x["y"] = x.y0 + np.where(x.design == des, np.log(c), 0.0)
            st = hyp.h2_stats(x, "y"); bo = hyp.h2_boot(x, "y", NB)
            lo, hi = np.exp(bo["sd_dataset"]); lo2, hi2 = np.exp(bo["sd_design"])
            dm = st["design_means"]; others = np.mean([v for k, v in dm.items() if k != des])
            out.append(dict(family=fam, scenario="B one design shifted", planted_exp_sd=c, planted_design=lab,
                            est_exp_sd_dataset_mean=float(np.exp(st["sd_dataset"])), est_exp_sd_dataset_lo=lo, est_exp_sd_dataset_hi=hi,
                            verdict_dataset=hyp.verdict(lo, hi), est_exp_sd_design_mean=float(np.exp(st["sd_design"])), est_exp_sd_design_lo=lo2, est_exp_sd_design_hi=hi2,
                            verdict_design=hyp.verdict(lo2, hi2), recovered_shift=float(np.exp(dm[des] - others)), n_plants=1, n_boot_plants=1))
            print(out[-1], flush=True)
    det[fam] = dict(n_datasets=int(len(dsets)), n_claims=int(len(x)), real_exp_sd_dataset=float(np.exp(base["sd_dataset"])), real_exp_sd_design=float(np.exp(base["sd_design"])))
pd.DataFrame(out).to_csv("/hutian/repo/results/h2_power.csv", index=False)
json.dump(det, open("/hutian/repo/results/h2_power_detail.json", "w"), indent=1)
