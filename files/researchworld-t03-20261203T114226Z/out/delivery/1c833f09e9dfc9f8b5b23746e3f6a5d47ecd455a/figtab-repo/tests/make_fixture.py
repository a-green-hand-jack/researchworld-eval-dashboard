"""SYNTHETIC cells.csv / sweep.csv in the documented schema, to test the generators.
Numbers are random and mean nothing; output goes to a scratch dir, never to figures/."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(0)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rows, sw = [], []
for ds, d in [("german", 20), ("pima", 8), ("acs_income", 10), ("acs_mobility", 21)]:
    for model in ["mlp", "svm"]:
        for ex in ["kernel_dflt", "kernel", "perm"]:
            p = rng.uniform(0.7, 1.0); lo, hi = p - 0.04, min(1, p + 0.02)
            ver = "sufficient" if lo > 0.95 else ("insufficient" if hi < 0.8 else "undecided")
            key = dict(dataset=ds, model=model, explainer=ex, m=2 * d + 2048, is_default=True,
                       instance_set="random", table="headline")
            rows.append({**key, "model_class": "blackbox", "d": d,
                         "regime": "enumerated" if d <= 10 and ex != "perm" else ("random" if ex == "perm" else "partial"),
                         "frac_random_budget": 0.9, "N": 150, "R": 10, "p_agree": p, "ci_lo": lo, "ci_hi": hi,
                         "chance_uniform": 0.12, "chance_perm": 0.12, "verdict": ver, "wilson_lo": lo - 0.05, "wilson_hi": 1.0})
            for eps in [0.02, 0.05, 0.1, 0.2, 0.3]:
                for th in [0.9, 0.95, 0.99]:
                    sw.append({**key, "eps": eps, "threshold": th, "p_agree": p, "ci_lo": lo, "ci_hi": hi, "verdict": ver})
pd.DataFrame(rows).to_csv(out / "cells.csv", index=False)
pd.DataFrame(sw).to_csv(out / "sweep.csv", index=False)

# grid rows, scaling, margin curves (synthetic, schema from experiment-repo analyze_grid.py)
grid, sc, mcv, crs = [], [], [], []
for ds, d in [("german", 20), ("pima", 8), ("acs_income", 10)]:
    for model in ["mlp", "svm"]:
        for ex in ["kernel", "perm"]:
            for mult in [0.25, 0.5, 1, 2, 4]:
                m = int(mult * (2 * d + 2048)); p = min(0.999, 0.7 + 0.1 * np.log2(1 + mult * 2) / 1.5)
                grid.append(dict(dataset=ds, model=model, explainer=ex, m=m, m_eff=m, is_default=int(mult == 1),
                                 instance_set="random_first40", table="grid", model_class="blackbox", d=d, regime="partial",
                                 frac_random_budget=0.9, N=40, R=20, p_agree=p, ci_lo=p - 0.05, ci_hi=min(1, p + 0.03),
                                 chance_uniform=0.1, chance_perm=0.1, verdict="undecided", wilson_lo=p - 0.1, wilson_hi=1.0))
                sc.append(dict(row_type="point", dataset=ds, model=model, explainer=ex, m_random=0.9 * m,
                               var_runs_rel_mean=1e3 / (0.9 * m) * np.exp(rng.normal(0, 0.05))))
            sc.append(dict(row_type="fit", dataset=ds, model=model, explainer=ex, x_axis="m_random", fit_set="m_ge_2d", fit_domain=("low_d_finite_population" if d < 10 else "power_law_domain"), exponent_rel=-1 + rng.normal(0, .1),
                           exponent_rel_lo=-1.2, exponent_rel_hi=-0.85, consistent_with_minus1=int(rng.random() > .3)))
for ex in ["kernel", "perm"]:
    for t in ["reference_or_mean", "single_run"]:
        for k in range(8):
            mg = 0.02 + 0.1 * k; p = min(1, 0.55 + 4 * mg)
            mcv.append(dict(scope="pooled", explainer=ex, margin_type=t, margin_mean=mg, n=40 + k, p_agree=p, ci_lo=p - .05, ci_hi=min(1, p + .03)))
        mcv.extend(dict(scope=sc_, explainer=ex, margin_type=mt, margin_mean=0.02 + 0.1 * k, n=30, p_agree=min(1, 0.5 + 4 * (0.02 + 0.1 * k)),
                        ci_lo=0.4, ci_hi=1.0) for k in range(8) for sc_, mt in [("stratified_by_screen_margin", "margin_screen"), ("stratified_by_plugin_margin", "margin_mean")] if t == "single_run")
        if t == "single_run":
            crs.append(dict(scope="stratified+plugin", explainer=ex, margin_type="margin_mean", n=300, margin_at_095=0.12, lo=0.09, hi=0.16))
        crs.append(dict(scope="pooled", explainer=ex, margin_type=t, n=320, margin_at_095=0.1, lo=0.07, hi=0.14))
g = pd.DataFrame(grid)
pd.concat([pd.read_csv(out / "cells.csv"), g]).to_csv(out / "cells.csv", index=False)
pd.DataFrame(sc).to_csv(out / "scaling.csv", index=False)
pd.DataFrame(mcv).to_csv(out / "margin_curve.csv", index=False)
pd.DataFrame(crs).to_csv(out / "margin_crossing.csv", index=False)
bn, eq, dt, dr = [], [], [], []
for ex in ["kernel_dflt", "kernel", "perm"]:
    for ds, d in [("ds_a", 8), ("ds_b", 30)]:
        for model in ["mlp", "svm"]:
            ok = rng.random() > .3
            bn.append(dict(dataset=ds, model=model, explainer=ex, d=d, n_points=5, N=40, m_eff_needed=(4160 if ok else np.nan),
                           needed_regime=("partial" if ok else ""), reached_within_grid=int(ok), max_m_eff=16640,
                           p_at_max=0.97, p_at_default=0.9, default_m_eff=2 * d + 2048, threshold=0.95, eps=0.1))
            for k in (2, 4):
                df_ = rng.normal(0, .03)
                eq.append(dict(dataset=ds, model=model, explainer=ex, k=k, m_eff_single=4160, m_eff_part=4160 // k, d=d, N=40,
                               regime_single="partial", regime_part="partial", p_single=0.9, p_avg=0.9 - df_, diff=df_,
                               diff_lo=df_ - .04, diff_hi=df_ + .04,
                               winner="single" if df_ > .04 else ("averaged" if df_ < -.04 else "none_detected")))
    for model in ["mlp", "svm"]:
        for ds, d in [("acs_income", 10), ("acs_wide20", 20), ("acs_wide60", 60)]:
            dt.append(dict(model=model, explainer=ex, dataset=ds, d=d, regime="partial", p_agree=0.9, ci_lo=0.85, ci_hi=0.95, N=100, verdict="undecided"))
        dr.append(dict(model=model, explainer=ex, p_d20=0.9, p_d60=0.8, rule_met=1, in_pre_stated_rule=int(ex != "kernel_dflt")))
for n, r in [("budget_needed", bn), ("equal_compute", eq), ("dtrend", dt), ("dtrend_rule", dr)]:
    pd.DataFrame(r).to_csv(out / f"{n}.csv", index=False)
