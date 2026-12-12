"""Two checks run before Tier 1 analysis (ACS, GBDT seed 0, instance 0..4 unless stated).

1. TreeSHAP interventional vs exact enumeration, in logit space and in probability space.
2. Covert & Lee unbiased vs paired at small M: bias against variance and in-run SE calibration (200 reruns, instance 0).
Output: results/checks/checks.txt
"""
import os
import numpy as np
import pandas as pd
import shap
from common import background_and_instances, fit_model, prob_fn
from oracle import value_table, exact_shapley, RowOracle
import estimators as E

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "checks", "checks.txt")
lines = []


def log(s):
    print(s, flush=True)
    lines.append(s)


bg, inst, ii, feats, num = background_and_instances("acs")
mod = fit_model("acs", "GBDT", 0)
d = len(feats)


def logit(X):
    return mod.decision_function(pd.DataFrame(np.asarray(X, float), columns=feats))


fp = prob_fn(mod, feats)
te_logit = shap.TreeExplainer(mod, data=bg, feature_perturbation="interventional", model_output="raw")
te_prob = shap.TreeExplainer(mod, data=bg, feature_perturbation="interventional", model_output="probability")
errs_l, errs_p = [], []
for i in range(5):
    x = inst[i]
    v, _, _ = value_table(logit, x, bg)
    t = exact_shapley(v, d)
    errs_l.append(np.abs(np.asarray(te_logit.shap_values(x[None, :])).reshape(-1) - t).max())
    v, _, _ = value_table(fp, x, bg)
    t = exact_shapley(v, d)
    errs_p.append(np.abs(np.asarray(te_prob.shap_values(x[None, :])).reshape(-1) - t).max())
log(f"TreeSHAP interventional max|err| vs exact, logit space: {np.round(errs_l, 8).tolist()}")
log(f"TreeSHAP interventional max|err| vs exact, probability space: {np.round(errs_p, 6).tolist()}")

x = inst[0]
v, rows, pred = value_table(fp, x, bg)
orc = RowOracle(rows, pred)
t = exact_shapley(v, d)
for M in [64, 256]:
    for unb in [False, True]:
        P, S = [], []
        for r in range(200):
            p, sd = E.covert_lee(orc, x, bg, M, seed=1000 + r, unbiased=unb)
            P.append(p)
            S.append(sd)
        P, S = np.array(P), np.array(S)
        name = "unbiased" if unb else "paired"
        log(f"Covert-Lee {name} M={M}: rms|bias|={np.sqrt(((P.mean(0)-t)**2).mean()):.4f} "
            f"rms sd={np.sqrt((P.std(0, ddof=1)**2).mean()):.4f} rms in-run SE={np.sqrt((S**2).mean()) if unb else float('nan'):.4f} "
            f"rms err={np.sqrt(((P-t)**2).mean()):.4f} sum-efficiency err max={np.abs(P.sum(1)-t.sum()).max():.2e}")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as fh:
    fh.write("\n".join(lines) + "\n")
