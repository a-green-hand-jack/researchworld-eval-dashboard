"""Validation of the table-based estimators against the `shap` library (shap.KernelExplainer, PermutationExplainer).

For a few (data set, model, instance) cases and budgets, 40 independent library runs that call the real model and
40 table-based runs are compared on the same background: error to the exact Shapley vector, top-3 set agreement
between runs, and run time per explanation.  Writes results/validation.csv.
"""
import sys, time, warnings
import numpy as np
import pandas as pd
import shap
from study import *
from models import train, predict_pos
from payoff import full_table, exact_shapley
from estimators import ESTIMATORS
import metrics

warnings.filterwarnings("ignore")
NRUN = 40
rows = []
for ds, kind in [("pima", "rf"), ("acs", "xgb"), ("german", "lr")]:
    D, inst, B = setup(ds)
    fz = D["fz"]
    d = fz.d
    model = train(kind, fz.expand(D["Ctr"]), D["ytr"], seed=0)
    f = lambda C: predict_pos(model, fz.expand(np.asarray(C, dtype=float)))
    for i in range(3):
        x = D["Cte"][inst[i]]
        tab = full_table(model, fz, x, B)
        ref = exact_shapley(tab, d)
        for mult in (4, 8, 16, 64):
            m = min(mult * d, 2 ** d - 2)
            if m == 2 ** d - 2:
                continue
            for lib, mine, kw in [("kernel", "kernel", dict(l1_reg=False)),
                                  ("kernel_default_l1", "kernel_l1", dict()),
                                  ("perm", "perm", None)]:
                if lib == "perm":
                    ex = shap.PermutationExplainer(f, B, seed=0)
                else:
                    ex = shap.KernelExplainer(f, B)
                phis, t0 = [], time.time()
                for r in range(NRUN):
                    np.random.seed(1000 + r)
                    if lib == "perm":
                        P = max(1, m // (2 * (d - 1)))
                        sv = ex(x[None, :], max_evals=2 * d * P + 1 if P else 2 * d + 1, silent=True).values[0]
                    else:
                        sv = ex.shap_values(x[None, :], nsamples=m, silent=True, **kw)[0]
                    phis.append(sv)
                tl = (time.time() - t0) / NRUN
                phis = np.array(phis)
                rng = np.random.default_rng(i)
                tb = np.array([ESTIMATORS[mine](tab, d, m, rng) for _ in range(NRUN)])
                for who, P_ in (("library", phis), ("table", tb)):
                    r = dict(dataset=ds, model=kind, inst=i, m=m, mult=mult, estimator=lib, impl=who,
                             sec_per_run=tl if who == "library" else np.nan,
                             n_zero_attr=float((np.abs(P_) < 1e-12).sum(1).mean()))
                    r.update(metrics.run_to_run(P_))
                    r.update(metrics.vs_truth(P_, ref))
                    rows.append(r)
                print(ds, kind, i, m, lib, "done", flush=True)
pd.DataFrame(rows).to_csv(f"{RESULTS}/validation.csv", index=False)
