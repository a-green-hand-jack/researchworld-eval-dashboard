"""Exact interventional targets phi* in the primary (log-odds) output, with the background game

    v(S) = mean_j f(x_S, b_j),   j over the m background rows,

the same game every estimator targets. Three exact routes, each checked against enumeration where both run:

- enumerate: all 2^d coalitions (value table), for d <= ENUM_MAX_D;
- lr_closed_form: logit is linear in the transformed features, so each attribute's block of one-hot columns
  contributes w_c (z_c(x) - mean_j z_c(b_j)) exactly;
- tree_interventional: shap.TreeExplainer, interventional, model_output="raw" (exact log-odds for GBDT).
"""
import numpy as np
import shap

from oracle import value_table, exact_shapley

ENUM_MAX_D = 16


def enumerate_target(f, x, bg):
    v, _, _ = value_table(f, x, bg)
    return exact_shapley(v, len(x))


def enumerate_target_chunked(f, x, bg, step=4096):
    """Same exact target, with the coalitions evaluated in chunks so memory does not grow with 2^d * m rows."""
    d = len(x)
    v = np.empty(2 ** d)
    for s in range(0, 2 ** d, step):
        idx = np.arange(s, min(s + step, 2 ** d))
        mk = ((idx[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)
        rows = np.where(mk[:, None, :], x[None, None, :], bg[None, :, :])
        v[idx] = f(rows.reshape(-1, d)).reshape(len(idx), -1).mean(axis=1)
    return exact_shapley(v, d)


def lr_closed_form(model, features, x, bg):
    """Exact interventional Shapley values of an LR pipeline's log-odds (one-hot blocks grouped per attribute)."""
    import pandas as pd

    pre = model.steps[0][1]
    clf = model.steps[-1][1]
    w = clf.coef_[0]

    def transform(X):
        Z = pre.transform(pd.DataFrame(X, columns=features))
        return Z.toarray() if hasattr(Z, "toarray") else np.asarray(Z)

    zx = transform(x[None, :])[0]
    zb = transform(bg).mean(axis=0)
    phi = np.zeros(len(features))
    for i, name in enumerate(features):
        probe = np.repeat(x[None, :], len(np.unique(np.concatenate([[x[i]], bg[:, i]]))), axis=0)
        probe[:, i] = np.unique(np.concatenate([[x[i]], bg[:, i]]))
        Z = transform(probe)
        block = np.where(Z.max(axis=0) != Z.min(axis=0))[0]
        phi[i] = np.sum(w[block] * (zx[block] - zb[block]))
    return phi


def tree_interventional(model, bg, x):
    """Interventional TreeSHAP in log-odds (model_output="raw"): exact for GBDT."""
    explainer = shap.TreeExplainer(model, data=bg, feature_perturbation="interventional", model_output="raw")
    return np.asarray(explainer.shap_values(x[None, :])).reshape(-1)
