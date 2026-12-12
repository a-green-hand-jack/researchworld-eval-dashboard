"""E0: exact value tables vs shap's interventional TreeSHAP (same K=50 background), per dataset/tree model.
RF: probability output (TreeSHAP model_output='probability'); GB: log-odds game (TreeSHAP 'raw'; the probability game of a GB model has no TreeSHAP).
usage: validity_trees.py DATASET [NINST=5] -> $WORK/validity_trees_DATASET.json (merged by analysis/export_validity.py into results/validity_trees.json)"""
import os, sys, json, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, shap
from shapstab import game

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
name = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
P = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb")); d, B = P["d"], P["B"]; pc = game.popcount(d, d)
res = {}
for kind in ("rf", "gb"):
    m = P["models"][kind]; X = P["inst"][kind]["X"][:n]
    Xt, Bt = X.astype(np.float32).astype(np.float64), B.astype(np.float32).astype(np.float64)  # sklearn trees split on float32-cast inputs
    if kind == "rf":
        pred = m.predict; ex = shap.TreeExplainer(m.clf, data=Bt, feature_perturbation="interventional", model_output="probability")
    else:
        pred = lambda Z, c=m.clf: c.decision_function(Z); ex = shap.TreeExplainer(m.clf, data=Bt, feature_perturbation="interventional", model_output="raw")
    ts = np.asarray(ex.shap_values(Xt, check_additivity=False))
    ts = ts[..., 1] if ts.ndim == 3 else ts  # RF: one array per class; class 1 = P(y=1)
    ex64 = shap.TreeExplainer(m.clf, data=B, feature_perturbation="interventional", model_output="probability" if kind == "rf" else "raw")
    ts64 = np.asarray(ex64.shap_values(X, check_additivity=False)); ts64 = ts64[..., 1] if ts64.ndim == 3 else ts64
    mine = np.array([game.exact_shapley(game.value_table(pred, X[i], B), d, pc) for i in range(n)])
    res[kind] = dict(n_instances=n, output="probability" if kind == "rf" else "log-odds", max_abs_diff=float(np.abs(ts - mine).max()),
                     max_abs_diff_float64_inputs=float(np.abs(ts64 - mine).max()),
                     scale_max_abs_phi=float(np.abs(mine).max()), rel_to_scale=float(np.abs(ts - mine).max() / np.abs(mine).max()))
    print(name, kind, res[kind], flush=True)
json.dump(res, open(f"{WORK}/validity_trees_{name}.json", "w"), indent=1)
