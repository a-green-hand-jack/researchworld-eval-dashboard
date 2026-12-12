"""Validity checks: lookup models == design-matrix path; exact Shapley from tables == shap interventional TreeSHAP;
efficiency; linear model closed form."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from shapstab import data, models, game


def test_all():
    for name in ["pima", "german"]:
        ds = data.load(name)
        rng = np.random.default_rng(0)
        B = ds["Xtr"][rng.choice(len(ds["Xtr"]), 50, replace=False)]
        for kind in ["lr", "mlp"]:
            m = models.fit_model(kind, ds)
            a, b = m.predict(ds["Xte"]), m.design_predict(ds["Xte"])
            print(name, kind, "lookup vs design max|diff|", np.abs(a - b).max(), " sk:", np.abs(m.clf.predict_proba(
                models._design(ds["Xte"], m.cat, m.levels, m.mu, m.sd))[:, 1] - a).max())
            assert np.abs(a - b).max() < 1e-9
    ds = data.load("pima")
    rng = np.random.default_rng(0)
    B = ds["Xtr"][rng.choice(len(ds["Xtr"]), 50, replace=False)]
    d = B.shape[1]; pc = game.popcount(d, d)
    import shap
    for kind in ["lr", "rf", "gb", "mlp"]:
        m = models.fit_model(kind, ds)
        x = ds["Xte"][3]
        v = game.value_table(m.predict, x, B)
        phi = game.exact_shapley(v, d, pc)
        print(kind, "efficiency err", abs(phi.sum() - (v[-1] - v[0])), "v(N)-f(x)", abs(v[-1] - m.predict(x[None])[0]))
        assert abs(phi.sum() - (v[-1] - v[0])) < 1e-10
        if kind == "rf":  # probability output
            te = shap.TreeExplainer(m.clf, data=B, feature_perturbation="interventional", model_output="probability")
            sv = np.asarray(te.shap_values(x[None], check_additivity=False))
            sv = sv[..., 1] if sv.ndim == 3 else sv
            err = np.abs(sv.ravel() - phi).max()
            print(kind, "max|exact table - TreeSHAP(prob)|", err, "scale", np.abs(phi).max())
            assert err < 5e-3 * np.abs(phi).max()  # shap casts to float32
        if kind == "gb":  # shap's 'probability' output for boosted trees is an approximation; compare in log-odds
            phi_raw = game.exact_shapley(game.value_table(m.clf.decision_function, x, B), d, pc)
            te = shap.TreeExplainer(m.clf, data=B, feature_perturbation="interventional", model_output="raw")
            sv = np.asarray(te.shap_values(x[None], check_additivity=False)).ravel()
            print(kind, "max|exact table - TreeSHAP(raw)|", np.abs(sv - phi_raw).max())
            assert np.abs(sv - phi_raw).max() < 1e-6
if __name__ == "__main__":
    test_all(); print("ok")
