"""Validity checks of the explainers and references on small problems.
1. exact_shapley == closed form for an additive model; == paired KernelSHAP when it enumerates everything (l1_reg=False).
2. PermFast is distributionally the same estimator as shap's Permutation(max_evals=m): unbiased for the exact value, and
   per-feature run-to-run variance within a factor of 1.4 of shap's (R=300 runs each, d=6).
3. interventional TreeSHAP == exact_shapley for a small forest (same background, probability output)."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import explain as E, shap

def _toy(d=6, B=8, seed=1):
    rng = np.random.default_rng(seed); bg = rng.normal(size=(B, d)); x = rng.normal(size=d)
    W = rng.normal(size=(d, 4)); v = rng.normal(size=4)
    f = lambda X: 1 / (1 + np.exp(-(np.tanh(X @ W) @ v + 0.5 * X[:, 0] * X[:, 1])))   # nonadditive
    return f, bg, x

def test_exact_vs_kernel_enumerated():
    f, bg, x = _toy()
    phi, v0, v1 = E.exact_shapley(f, bg, x)
    assert abs(phi.sum() - (v1 - v0)) < 1e-9                       # efficiency
    r = E.KernelRunner(f, bg, l1_reg=False)
    p, fx, fn, ns = r.run(x, 10 ** 6, 0)                            # budget > 2^d-2: enumerates everything
    assert np.abs(p - phi).max() < 1e-6, np.abs(p - phi).max()
    p2, *_ = r.run(x, 10 ** 6, 1); assert np.abs(p - p2).max() < 1e-12   # deterministic

def test_additive_closed_form():
    rng = np.random.default_rng(0); d = 5; bg = rng.normal(size=(20, d)); x = rng.normal(size=d); w = rng.normal(size=d)
    f = lambda X: X @ w + 0.3
    phi, _, _ = E.exact_shapley(f, bg, x)
    assert np.abs(phi - w * (x - bg.mean(0))).max() < 1e-9

def test_permfast_matches_shap_permutation():
    f, bg, x = _toy(); d = len(x); m = 6 * (2 * d + 1)
    ex, _, _ = E.exact_shapley(f, bg, x)
    pf = E.PermFast(f, bg); A = np.array([pf.run(x, m, s)[0] for s in range(300)])
    pr = E.PermRunner(f, bg); Bm = np.array([pr.run(x, m, 1000 + s)[0] for s in range(300)])
    for M in (A, Bm):
        se = M.std(0, ddof=1) / np.sqrt(len(M)); assert (np.abs(M.mean(0) - ex) < 4 * se + 1e-9).all()   # unbiased
    ratio = A.var(0, ddof=1) / Bm.var(0, ddof=1)
    assert ((ratio > 1 / 1.4) & (ratio < 1.4)).all(), ratio

def test_treeshap_reference():
    from sklearn.ensemble import RandomForestClassifier
    rng = np.random.default_rng(0); X = rng.normal(size=(300, 6)); y = (X[:, 0] + X[:, 1] * X[:, 2] + 0.3 * rng.normal(size=300) > 0).astype(int)
    est = RandomForestClassifier(n_estimators=10, max_depth=4, random_state=0).fit(X, y)
    bg = X[:10]; x = X[100]
    ref = E.tree_reference(est, bg, x[None])[0]
    phi, _, _ = E.exact_shapley(lambda Z: est.predict_proba(Z)[:, 1], bg, x)
    assert np.abs(ref - phi).max() < 1e-6, np.abs(ref - phi).max()

if __name__ == "__main__":
    for n, fn in list(globals().items()):
        if n.startswith("test_"): fn(); print(n, "ok")
