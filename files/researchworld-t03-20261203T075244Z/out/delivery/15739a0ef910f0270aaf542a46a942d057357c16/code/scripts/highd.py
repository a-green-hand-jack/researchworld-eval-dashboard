"""E5: high-dimensional check (Arrhythmia, d=279) with on-demand value-function evaluation and a closed-form exact reference.
Explained output (differs by model, because the reference must be exact): lr -> log-odds (closed form w_j/sd_j * (x_j - mean_b x_j)),
xgb -> log-odds margin (TreeSHAP, interventional).  RF is omitted: shap's interventional TreeExplainer is not exact for 2 of 100 trees of a
Pima forest (additivity gap up to 0.73, see results/validation/README.md) and no other exact reference exists; MLP is omitted (no exact reference at d>20).
Writes the same file layout as tabulate.py / run_est.py (cache/{ds}_s{seed}_{model}.npz with `phi`, raw/{ds}_{est}_m{m}.npz) so that
instance_metrics.py, summarize.py and per_run.py apply unchanged.
  python3 scripts/highd.py fit  --seeds 0
  python3 scripts/highd.py run  --est kernel --budgets 500 1000 --seeds 0"""
import argparse, os, sys, time, zlib, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import shap
from shapreli.common import split
from shapreli.estimators import make_design, EST_NAMES
from shapreli.models import Model

MODELS = ["lr", "xgb"]
DS = "arrhythmia"


def explained_fn(m):
    if m.name == "lr":
        return lambda X: m.clf.decision_function(m.enc.transform(X))
    if m.name == "xgb":
        return lambda X: m.clf.predict(X, output_margin=True)
    return m.predict


def reference(m, Xi, bg):
    if m.name == "lr":
        sd = m.enc.sd
        w = m.clf.coef_[0] / sd
        return w[None, :] * (Xi - bg.mean(0)[None, :])
    te = shap.TreeExplainer(m.clf, data=bg, feature_perturbation="interventional", model_output="raw" if m.name == "xgb" else "probability")
    sv = te.shap_values(Xi, check_additivity=False)
    return sv[..., 1] if sv.ndim == 3 else sv


def value_fn(f, x, bg, chunk=250):
    def v(masks):
        out = np.zeros(len(masks))
        for lo in range(0, len(masks), chunk):
            M = masks[lo:lo + chunk]
            mix = np.where(M[:, None, :], x[None, None, :], bg[None, :, :])
            out[lo:lo + len(M)] = f(mix.reshape(-1, x.shape[0])).reshape(len(M), len(bg)).mean(1)
        return out
    return v


ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["fit", "run"])
ap.add_argument("--seeds", type=int, nargs="+", default=[0])
ap.add_argument("--est", choices=EST_NAMES)
ap.add_argument("--budgets", type=int, nargs="+")
ap.add_argument("--R", type=int, default=30)
ap.add_argument("--N", type=int, default=None, help="only the first N explained instances (testing)")
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--out", default="/hutian/work/raw")
a = ap.parse_args()
os.makedirs(a.cache, exist_ok=True)
os.makedirs(a.out, exist_ok=True)
if a.mode == "fit":
    for seed in a.seeds:
        sp = split(DS, seed)
        X, y = sp["X"].astype(np.float32).astype(np.float64), sp["y"]  # float32-exact inputs: sklearn trees cast to float32, shap compares in float64
        Xi, bg = X[sp["inst"]], X[sp["bg"]]
        for mn in MODELS:
            t0 = time.time()
            m = Model(mn, sp["cat"], seed).fit(X[sp["tr"]], y[sp["tr"]])
            ev = m.evaluate(X[sp["te"]], y[sp["te"]])
            f = explained_fn(m)
            phi = reference(m, Xi, bg)
            gap = np.abs(phi.sum(1) - (f(Xi) - f(bg).mean()))
            np.savez_compressed(f"{a.cache}/{DS}_s{seed}_{mn}.npz", phi=phi, inst=sp["inst"], bg=sp["bg"], auc=ev["auc"], acc=ev["acc"])
            print(json.dumps(dict(dataset=DS, seed=seed, model=mn, **ev, additivity_gap_max=float(gap.max()), secs=round(time.time() - t0, 1))), flush=True)
else:
    d = 279
    dsid = zlib.crc32(DS.encode()) % 100000
    eid = EST_NAMES.index(a.est)
    cfgs, setups = [], []
    for seed in a.seeds:
        sp = split(DS, seed)
        X, y = sp["X"].astype(np.float32).astype(np.float64), sp["y"]  # float32-exact inputs: sklearn trees cast to float32, shap compares in float64
        for mn in MODELS:
            m = Model(mn, sp["cat"], seed).fit(X[sp["tr"]], y[sp["tr"]])
            cfgs.append(f"s{seed}_{mn}")
            setups.append((explained_fn(m), X[sp["inst"]], X[sp["bg"]]))
    for mb in a.budgets:
        out = f"{a.out}/{DS}_{a.est}_m{mb}.npz"
        if os.path.exists(out):
            continue
        t0 = time.time()
        N = a.N or len(setups[0][1])
        ph = np.zeros((len(cfgs), N, a.R, d), np.float32)
        used = np.zeros((N, a.R), np.int32)
        for i in range(N):
            for r in range(a.R):
                des = make_design(a.est, d, mb, np.random.default_rng([dsid, eid, mb, i, r]))
                used[i, r] = des.n_eval
                for c, (f, Xi, bg) in enumerate(setups):
                    v = value_fn(f, Xi[i], bg)
                    y_ = v(des.masks)
                    v0 = f(bg).mean()
                    vN = f(Xi[i:i + 1])[0]
                    ph[c, i, r] = des.estimate(y_, v0, vN)
            print(f"  inst {i} done {time.time()-t0:.0f}s", flush=True)
        np.savez_compressed(out, phi_hat=ph, n_eval=used, configs=np.array(cfgs))
        print(f"{DS} {a.est} m={mb} done in {time.time()-t0:.0f}s, mean n_eval {used.mean():.1f}", flush=True)
