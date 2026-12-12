"""E0 validity checks -> results/validity.json (numbers quoted by the paper's validity table)."""
import os, sys, json, pickle, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
import numpy as np
from shapstab import game, estimators as E
from metrics import claim_scores

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results"); os.makedirs(OUT, exist_ok=True)
res = {}


def synth(d, kind, seed):
    rng = np.random.default_rng(seed)
    w = rng.normal(size=d); C = np.zeros((d, d))
    if kind == "interact":
        C = rng.normal(scale=1.5, size=(d, d)); C = np.triu(C, 1)
    n = 1 << d
    v = np.zeros(n)
    for i in range(d):
        v += ((np.arange(n) >> i) & 1) * w[i]
    for i in range(d):
        for j in range(i + 1, d):
            v += (((np.arange(n) >> i) & 1) * ((np.arange(n) >> j) & 1)) * C[i, j]
    phi = w + 0.5 * (C.sum(1) + C.sum(0))
    if kind == "interact":  # + random three-way interactions (pairwise-only games are recovered exactly by antithetic/paired sampling)
        idx = np.arange(n)
        for _ in range(3 * d):
            t = rng.choice(d, 3, replace=False); c = rng.normal(scale=2.0)
            v += c * ((idx >> t[0]) & 1) * ((idx >> t[1]) & 1) * ((idx >> t[2]) & 1)
            phi[t] += c / 3
    return v, phi


# 1. exact tables on synthetic games (analytic Shapley), d=8 and d=20
for d in (8, 12):
    for kind in ("additive", "interact"):
        v, phi = synth(d, kind, 1)
        res[f"exact_vs_analytic_d{d}_{kind}"] = float(np.abs(game.exact_shapley(v, d) - phi).max())

# 2. estimator unbiasedness and in-run SE calibration on synthetic games
bud = [int(2 * round((2 * 12 + 2048) * 2.0 ** j / 2)) for j in (-2, 0, 2)]
for kind in ("additive", "interact"):
    d = 12
    v, phi = synth(d, kind, 2)
    R = 1000
    out = {e: [] for e in ("ks", "ks_cl", "perm")}; ses = {e: [] for e in ("ks_cl", "perm")}
    for r in range(R):
        o = E.run_estimators(v, d, bud, 5000 + r)
        for e in o:
            out[e].append(o[e]["phi"])
            if e in ses:
                ses[e].append(o[e]["se"])
    for e in out:
        A = np.array(out[e])  # (R, B, d)
        err = A - phi
        mean_err = err.mean(0); sd = err.std(0, ddof=1)
        z = mean_err / (sd / np.sqrt(R) + 1e-300)
        res[f"synth_{kind}_{e}_max_abs_bias"] = [float(np.abs(mean_err[b]).max()) for b in range(len(bud))]
        res[f"synth_{kind}_{e}_bias_over_sd_max"] = [float((np.abs(mean_err[b]) / (sd[b] + 1e-300)).max()) for b in range(len(bud))]
        res[f"synth_{kind}_{e}_max_abs_z"] = [float(np.abs(z[b]).max()) for b in range(len(bud))]
        res[f"synth_{kind}_{e}_mean_relL2"] = [float((np.linalg.norm(err[:, b], axis=1) / np.linalg.norm(phi)).mean()) for b in range(len(bud))]
        if e in ses:
            S = np.array(ses[e])
            cover = (np.abs(err) <= 1.96 * S).mean(axis=(0, 2))
            res[f"synth_{kind}_{e}_coverage95"] = [float(c) for c in cover]
res["synth_budgets"] = bud

# 3. additive control: LR log-odds game is exactly additive -> ks and perm recover it
P = pickle.load(open(f"{WORK}/prep/pima.pkl", "rb"))
m = P["models"]["lr"]; B = P["B"]; d = P["d"]
errs = {e: [] for e in ("ks", "ks_cl", "perm")}
bl = [int(2 * round((2 * d + 2048) * 2.0 ** j / 2)) for j in range(-6, 5)]
for i in range(10):
    v = game.value_table(lambda X: m.clf.decision_function(
        __import__("shapstab.models", fromlist=["x"])._design(X, m.cat, m.levels, m.mu, m.sd)), P["inst"]["lr"]["X"][i], B)
    phi = game.exact_shapley(v, d)
    o = E.run_estimators(v, d, bl, 11 + i)
    for e in o:
        errs[e].append(np.linalg.norm(o[e]["phi"] - phi, axis=1) / np.linalg.norm(phi))
for e in errs:
    res[f"additive_control_pima_lr_logodds_relL2_{e}"] = [None if np.isnan(x) else float(x) for x in np.nanmax(np.array(errs[e]), axis=0)]
res["additive_control_budgets"] = bl

# 4. chance level of each claim for a random estimate phi_hat ~ N(0, I) independent of phi_star
rng = np.random.default_rng(0)
for d in (8, 10, 20):
    ps = rng.normal(size=d)
    s = claim_scores(rng.normal(size=(200000, d)), ps)
    res[f"chance_d{d}"] = {k: float(v.mean()) for k, v in s.items()}

# 5. library (shap.KernelExplainer, real model, K=50 background) vs exact table, d<=10 => full enumeration at default
import shap
for name in ("pima", "acs"):
    P = pickle.load(open(f"{WORK}/prep/{name}.pkl", "rb")); d = P["d"]; B = P["B"]
    for kind in ("lr", "rf", "gb", "mlp"):
        m = P["models"][kind]; X = P["inst"][kind]["X"][:3]
        z = np.load(f"{WORK}/tables/{name}_{kind}_0_200.npz")
        ex = shap.KernelExplainer(m.predict, B)
        sv = np.asarray(ex.shap_values(X, nsamples=2 * d + 2048, l1_reg=False, silent=True)).reshape(3, d)
        res[f"lib_real_model_vs_table_{name}_{kind}_max_abs_diff"] = float(np.abs(sv - z["PHI"][:3]).max())
        res[f"lib_real_model_vs_table_{name}_{kind}_scale"] = float(np.abs(z["PHI"][:3]).max())
json.dump(res, open(f"{OUT}/validity.json", "w"), indent=1)
print(json.dumps(res, indent=1)[:6000])
