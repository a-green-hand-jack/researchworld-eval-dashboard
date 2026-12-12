"""Wrappers for the shipped shap-library explainers, with model-evaluation counting. phi in the probability scale."""
import numpy as np, shap


class Counter:
    def __init__(self, f): self.f, self.n = f, 0
    def __call__(self, X):
        X = np.asarray(X); self.n += len(X); return self.f(X)


def shap_kernel(f, x, B, nsamples, seed):
    c = Counter(f); np.random.seed(seed)
    e = shap.KernelExplainer(c, B)
    c.n = 0
    phi = e.shap_values(np.asarray(x)[None], nsamples=nsamples, silent=True, l1_reg=False)[0]
    return dict(phi=np.asarray(phi).ravel(), n_evals=c.n)


def shap_kernel_default(f, x, B, seed):
    """shap's shipped default: nsamples='auto' (2*d+2048) and l1_reg='auto' (l1 truncation when budget < 0.2*2^d)."""
    c = Counter(f); np.random.seed(seed)
    e = shap.KernelExplainer(c, B); c.n = 0
    phi = e.shap_values(np.asarray(x)[None], silent=True)[0]
    return dict(phi=np.asarray(phi).ravel(), n_evals=c.n)


def shap_permutation(f, x, B, max_evals, seed):
    c = Counter(f)
    e = shap.explainers.Permutation(c, B, seed=seed); c.n = 0
    out = e(np.asarray(x)[None], max_evals=max_evals, silent=True)
    return dict(phi=np.asarray(out.values[0]).ravel(), n_evals=c.n)


def shap_sampling(f, x, B, nsamples, seed):
    c = Counter(f); np.random.seed(seed)
    e = shap.explainers.Sampling(c, B); c.n = 0
    phi = e.shap_values(np.asarray(x)[None], nsamples=nsamples)
    return dict(phi=np.asarray(phi).ravel(), n_evals=c.n)


def shap_tree(model, x, B):
    e = shap.TreeExplainer(model, data=B, feature_perturbation="interventional", model_output="probability")
    return np.asarray(e.shap_values(np.asarray(x)[None], check_additivity=False)[0]).ravel()
