"""Study configuration shared by all stages: instances, background, work directories."""
import os
import numpy as np
from data import load_task

WORK = os.environ.get("SHAPREL_WORK", "/hutian/work")
RESULTS = os.environ.get("SHAPREL_RESULTS", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")))

# per data set: number of explained instances, number of retrained model variants
CONFIG = {
    "pima":   dict(n_inst=100, n_var=4),
    "gmsc":   dict(n_inst=100, n_var=4),
    "acs":    dict(n_inst=100, n_var=4),
    "german": dict(n_inst=40, n_var=2),
    "acs_emp": dict(n_inst=30, n_var=2),
}
NB = 50                                    # background sample size
BUDGET_MULT = (2, 4, 8, 16, 32, 64, 128, 256)   # coalition budget m = c * d  (capped at 2^d - 2)
R = 100                                    # independent explainer runs per instance and budget
SEED = 0


def setup(ds):
    D = load_task(ds, seed=SEED)
    fz = D["fz"]
    n = CONFIG[ds]["n_inst"]
    inst = np.sort(np.random.RandomState(SEED + 7).choice(len(D["Cte"]), n, replace=False))
    B = D["Ctr"][np.random.RandomState(SEED + 11).choice(len(D["Ctr"]), NB, replace=False)]
    return D, inst, B


def budgets(d, capped=True):
    """Budget labels -> m (coalition evaluations).  Regression estimators enumerate all 2^d - 2 coalitions once m
    reaches that number (capped=True); permutation sampling draws with replacement and is never capped."""
    cap = (2 ** d - 2) if capped else 10 ** 9
    out = {f"c{c}": min(c * d, cap) for c in BUDGET_MULT}
    out["shapdef"] = min(2 * d + 2048, cap)      # shap.KernelExplainer default nsamples="auto"
    return out
