"""FIXTURE ONLY: invented numbers in the shape of experiment-repo results/SCHEMA.md, to test layout, type size and
the plotted-data check of the generators. Never delivered, never cited; written to a scratch directory.
usage: make_fixture.py OUTDIR"""
import sys, os, itertools, numpy as np, pandas as pd
from scipy.stats import norm
out = sys.argv[1]; os.makedirs(out, exist_ok=True); rng = np.random.default_rng(0)
NS = [50, 100, 200, 400, 800]; KS = [2, 4, 8, 16, 32, 64]
PROTOS = [("naive", "post"), ("holdout", "redesign"), ("crossfit", "redesign"), ("bonferroni", "post"), ("maxt", "post"),
          ("akm_cond", "post"), ("akm_hybrid", "post"), ("eb", "post"), ("ladder", "post")]
def emax(k): return norm.ppf(1 - 1 / (2 * k)) if k > 1 else 0.0
def wil(p, n, z=1.96):
    d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
def cells(arm, pools, R, seed):
    rows = []; pred = []
    for pool in pools:
        for proc in ["random", "sh", "adaptive"]:
            for n, K in itertools.product(NS, KS):
                se = 0.5 / np.sqrt(n); keff = max(1.5, K ** 0.6); tau = 0.01 + 0.005 * (len(pool) % 3)
                gap = se * emax(keff) / np.sqrt(1 + (tau / se) ** 2) * (1.15 if proc == "adaptive" else 1)
                for proto, kind in PROTOS:
                    cov = {"naive": max(.2, .9 - 4 * gap / se / 3), "holdout": .9, "crossfit": .88, "bonferroni": .96, "maxt": .91,
                           "akm_cond": .93, "akm_hybrid": .92, "eb": .85, "ladder": .8}[proto]
                    if proc != "random" and proto in ("maxt", "akm_cond", "akm_hybrid", "bonferroni"): cov -= .06
                    cov = float(np.clip(cov + rng.normal(0, .017), .05, .99)); lo, hi = wil(cov, R)
                    b = gap if proto == "naive" else (0.0 if proto in ("holdout", "crossfit") else gap * .3)
                    rows.append(dict(arm=arm, pool=pool, model="-", search_proc=proc, adaptive=proc != "random", n=n, K=K, protocol=proto,
                        kind=kind, n_search_used=int(.7 * n) if proto == "holdout" else n, n_reps=R, seed=1, alpha=.1, target="theta on T",
                        truth_m=8000, truth_se=.5 / np.sqrt(8000), bias=b, bias_lo=b - se / 5, bias_hi=b + se / 5,
                        rmse=np.sqrt(b ** 2 + se ** 2 * (1.3 if proto in ("holdout",) else 1)), coverage_nominal=.9, coverage2=cov, cov2_lo=lo,
                        cov2_hi=hi, coverage1=cov, cov1_lo=lo, cov1_hi=hi,
                        width_mean=se * 3.3 * (1 + .2 * np.log(K)) * (1.4 if proto in ("holdout", "crossfit") else 1),
                        deployed_theta=.5 - .03 * (proto == "holdout") * (1 + 1 / np.sqrt(n / 50)) - .3 / np.sqrt(n),
                        gap_mean=gap, gap_lo=gap - se / 4, gap_hi=gap + se / 4, spread_sd=tau, K_eff=keff, tau_hat=tau, se_sel=se, mean_acc=.5))
                    if proto == "naive":
                        g = gap * np.exp(rng.normal(0, .08))
                        pred.append(dict(arm=arm, pool=pool, search_proc=proc, n=n, K=K, gap=g, gap_se=se / 10,
                            pred_iid=se * emax(K), pred_keff=gap * np.exp(rng.normal(0, .06)), pred_kspread=gap * np.exp(rng.normal(0, .15)),
                            pred_tt=gap * np.exp(rng.normal(0, .2)), K_eff=keff, tau_hat=tau, se_sel=se, spread_true=tau))
    return pd.DataFrame(rows), pd.DataFrame(pred)
for arm, pools, R in [("real", ["A", "B", "C"], 1000), ("synth", [f"synth:s{i}" for i in range(3)], 300)]:
    c, p = cells(arm, pools, R, 0); c.to_csv(f"{out}/cells_{arm}.csv", index=False); p.to_csv(f"{out}/predictors_{arm}.csv", index=False)
rows = []
for comp in ["tuned_vs_untuned", "tuned_small_vs_untuned", "unequal_budget", "optimizer_sh_vs_random", "optimizer_adaptive_vs_random"]:
    for design in ["indep", "shared"]:
        for n in NS:
            for report in ["naive", "holdout30"]:
                for delta in [.01, .02]:
                    base = 0.5 * np.exp(-n / 400) * (1 if report == "naive" else .3) / (delta * 100)
                    r = dict(comparison=comp, design=design, n=n, K_small=8, K_big=64, report=report, delta=delta,
                             rule="reported A-B >= delta", n_reps=1000)
                    for m in ["sign_flip", "claim_rate", "false_claim", "false_given_claim", "survive_share"]:
                        v = float(np.clip(base * rng.uniform(.6, 1.2), 0, 1)); lo, hi = wil(v, 1000)
                        r.update({m: v, m + "_lo": lo, m + "_hi": hi})
                    rows.append(r)
pd.DataFrame(rows).to_csv(f"{out}/conclusions_real.csv", index=False)
print("fixture in", out)
