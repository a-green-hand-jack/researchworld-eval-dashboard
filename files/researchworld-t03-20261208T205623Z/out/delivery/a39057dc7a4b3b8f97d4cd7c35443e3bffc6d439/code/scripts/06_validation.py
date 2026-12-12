"""C0 validation. (1) interventional TreeSHAP (shap.TreeExplainer, 100-row background, probability output) for the GBT cells: checked against
exact enumeration where available, and stored as an additional exact reference for d=19/20 (results/treeshap/<ds>_gbt.npz);
(2) E1/E2 against exact: error, bias, SE calibration; written to results/validation.csv.  Usage: 06_validation.py treeshap <dataset> | stats"""
import sys, os, glob, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import *
import pandas as pd

def treeshap(name):
    import shap
    A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); md = A["models"]["gbt"]; B = A["B"]; d = B.shape[1]
    ids = [("pool", int(i)) for i in md["pool"][:60]] + [("bound", int(i)) for i in md["boundary"][:20]]
    ex = shap.TreeExplainer(md["model"].pipe, data=B, feature_perturbation="interventional", model_output="probability")
    X = A["Xte"][[i for _, i in ids]]
    phi = np.asarray(ex.shap_values(X, check_additivity=False))
    p = md["model"].pipe.predict_proba(X)[:, 1]; v0 = md["model"].predict(B).mean()
    os.makedirs("results/treeshap", exist_ok=True)
    np.savez_compressed(f"results/treeshap/{name}_gbt.npz", test_idx=np.array([i for _, i in ids]), stratum=np.array([s for s, _ in ids]), phi=phi, p=p, v0=v0, additivity_err=np.abs(phi.sum(1) + v0 - p))
    print(name, "treeshap done", phi.shape, "max additivity err %.2e" % np.abs(phi.sum(1) + v0 - p).max())

def margin_check(name, n=6):
    """exact enumeration of the raw-margin value function (our enumerator) vs TreeExplainer(model_output='raw', interventional): validates exact_shapley itself"""
    import shap
    A = pickle.load(open(f"{ART}/{name}.pkl", "rb")); md = A["models"]["gbt"]; B = A["B"]; pipe = md["model"].pipe
    class M:  # margin wrapper with the Model interface used by exact_shapley
        n_evals = 0
        def predict(self, X): return pipe.predict(np.asarray(X, dtype=float), output_margin=True)
    ids = md["pool"][:n]; X = A["Xte"][ids]
    ex = shap.TreeExplainer(pipe, data=B, feature_perturbation="interventional", model_output="raw")
    T = np.asarray(ex.shap_values(X, check_additivity=False))
    errs = []
    for i, x in enumerate(X):
        ph = exact_shapley(M(), x, B)[0]; errs.append(np.linalg.norm(ph - T[i]) / np.linalg.norm(T[i]))
    print("margin_check", name, "relL2 exact-vs-TreeSHAP(raw): mean %.2e max %.2e" % (np.mean(errs), np.max(errs)))
    pd.DataFrame([dict(dataset=name, model="gbt", d=B.shape[1], check="exact_enumeration_vs_treeshap_raw_margin", est="exact", n_coal=0, stat="relL2", value=e, instance=int(ids[j])) for j, e in enumerate(errs)]).to_csv(f"results/treeshap/margin_check_{name}.csv", index=False)

def stats():
    rows = []
    for c in sorted(glob.glob("results/raw/*_*")):
        ds, model = os.path.basename(c).rsplit("_", 1)
        if "_d" in ds and "_o" in ds: continue
        ts = None
        if model == "gbt" and os.path.exists(f"results/treeshap/{ds}_gbt.npz"):
            T = np.load(f"results/treeshap/{ds}_gbt.npz"); ts = {int(i): T["phi"][j] for j, i in enumerate(T["test_idx"])}
        acc = {}
        for f in sorted(glob.glob(c + "/inst*.npz")):
            r = dict(np.load(f)); d = int(r["d"]); ti = int(r["test_idx"]); bud = r["budgets"]
            if ts is not None and ti in ts:
                ref_t = ts[ti]
                if not np.isnan(r["ref_exact"]).any():
                    rows.append(dict(dataset=ds, model=model, d=d, check="treeshap_vs_exact", est="treeshap", n_coal=0, stat="relL2", value=np.linalg.norm(ref_t - r["ref_exact"]) / np.linalg.norm(r["ref_exact"]), instance=ti))
                else:
                    e1ref = 0.5 * (r["ref_e1_0"] + r["ref_e1_1"])
                    rows.append(dict(dataset=ds, model=model, d=d, check="treeshap_vs_E1ref65536", est="treeshap", n_coal=0, stat="relL2", value=np.linalg.norm(ref_t - e1ref) / np.linalg.norm(ref_t), instance=ti))
            if np.isnan(r["ref_exact"]).any(): continue
            ref = r["ref_exact"]; rn = np.linalg.norm(ref)
            for j in range(2):
                rows.append(dict(dataset=ds, model=model, d=d, check="E1ref65536_vs_exact", est="E1", n_coal=65536, stat="relL2", value=np.linalg.norm(r[f"ref_e1_{j}"] - ref) / rn, instance=ti))
            for est in ("E1", "E2"):
                for bi in range(len(bud)):
                    P, SE = r[f"{est}_b{bi}_phi"], r[f"{est}_b{bi}_se"]
                    if np.isnan(SE).all(): continue
                    sd = P.std(0, ddof=1); ok = sd > 1e-12
                    z = (P - ref) / np.where(SE > 0, SE, np.nan)
                    k = (est, bi, int(bud[bi]))
                    a = acc.setdefault(k, dict(se_ratio=[], cover=[], bias=[], err=[]))
                    a["se_ratio"].append(np.nanmean(SE[:, ok]) / sd[ok].mean() if ok.any() else np.nan)
                    a["cover"].append(np.nanmean(np.abs(z) <= 1.96)); a["bias"].append(np.linalg.norm(P.mean(0) - ref) / rn); a["err"].append(np.linalg.norm(P - ref, axis=1).mean() / rn)
        for (est, bi, nb), a in acc.items():
            for stat in a: rows.append(dict(dataset=ds, model=model, d=len(ref) if False else d, check="vs_exact", est=est, n_coal=nb, stat=stat, value=np.nanmean(a[stat]), instance=-1))
    df = pd.DataFrame(rows)
    df.to_csv("results/validation_long.csv", index=False)
    # compact table: per dataset/model/est/n_coal
    g = df[df.check == "vs_exact"].pivot_table(index=["dataset", "model", "d", "est", "n_coal"], columns="stat", values="value").reset_index()
    g.columns.name = None; g.to_csv("results/validation.csv", index=False)
    print(g.round(3).to_string()); print(df[df.check != "vs_exact"].groupby(["dataset", "model", "check"]).value.agg(["count", "mean", "max"]).round(4).to_string())

if __name__ == "__main__":
    if sys.argv[1] == "treeshap": treeshap(sys.argv[2])
    elif sys.argv[1] == "margin": margin_check(sys.argv[2])
    else: stats()
