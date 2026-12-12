"""E0: lookup implementation of LR/MLP vs sklearn's own predict_proba on the test rows (max abs diff), all datasets.
-> results/validity_lookup.json"""
import os, sys, json, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import data, models
WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
out = {}
for name in ("pima", "acs", "german"):
    P = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb")); ds = data.load(name)
    X = ds["Xte"][:5000]
    for kind in ("lr", "mlp"):
        m = P["models"][kind]
        D = models._design(X, m.cat, m.levels, m.mu, m.sd)
        ref = m.clf.predict_proba(D)[:, 1]
        out[f"{name}_{kind}"] = dict(n_rows=len(X), max_abs_diff_lookup_vs_sklearn=float(np.abs(m.predict(X) - ref).max()),
                                     max_abs_diff_design_path_vs_sklearn=float(np.abs(m.design_predict(X) - ref).max()))
    for kind in ("rf", "gb"):
        out[f"{name}_{kind}"] = dict(note="model is sklearn's own predict_proba; table built by calling it", n_rows=len(X))
    print(name, {k: v for k, v in out.items() if k.startswith(name)}, flush=True)
json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "validity_lookup.json"), "w"), indent=1)
