"""Measured cost table + estimator sanity check. Usage: 01_cost.py <dataset> ; writes results/cost_<dataset>.json"""
import sys, os, pickle, json, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import *
name = sys.argv[1]
A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); B = A["B"]; d = B.shape[1]
rows = []
for kind, md in A["models"].items():
    mdl = md["model"]; x = A["Xte"][md["pool"][0]]
    Z = np.tile(B, (3000, 1)); t = time.time(); mdl.predict(Z); eps = len(Z) / (time.time() - t)
    r = dict(dataset=name, model=kind, d=d, evals_per_s=eps)
    nd = min(d, 12); xs = x[:nd]
    t = time.time(); masks = ((np.arange(1 << nd)[:, None] >> np.arange(d)) & 1) * 0; masks[:, :nd] = ((np.arange(1 << nd)[:, None] >> np.arange(nd)) & 1)
    coalition_values(mdl, x, B, masks); r["t_exact_extrap_s"] = (time.time() - t) * 2 ** (d - nd)
    ns = default_nsamples(d)
    e1 = KernelE1(mdl, B); t = time.time(); phi1, se1, nu, nf = e1.explain(x, ns, 0, n_boot=30); r.update(t_E1_default_s=time.time() - t, E1_rows=int(nu), E1_enum=int(nf))
    e2 = UnbiasedKS(d); t = time.time(); phi2, se2, _ = e2.explain(mdl, x, B, ns, np.random.default_rng(0)); r["t_E2_default_s"] = time.time() - t
    if d <= 16:
        t = time.time(); ex, v0, v1 = exact_shapley(mdl, x, B); r["t_exact_s"] = time.time() - t
        r["sum_check"] = float(ex.sum() - (v1 - v0))
        r["relL2_E1"] = float(np.linalg.norm(phi1 - ex) / np.linalg.norm(ex)); r["relL2_E2"] = float(np.linalg.norm(phi2 - ex) / np.linalg.norm(ex))
        r["E2_z_mean_abs"] = float(np.mean(np.abs(phi2 - ex) / se2)); r["E1_z_mean_abs"] = float(np.nanmean(np.abs(phi1 - ex) / se1))
    print(r, flush=True); rows.append(r)
json.dump(rows, open(f"results/cost_{name}.json", "w"), indent=1)
