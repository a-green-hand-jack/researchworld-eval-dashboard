"""Explainers, budgets and references.

Budget unit: *coalition evaluations* m (one coalition = B model rows when the background has B rows); model
rows per run = (m + 1) * B for KernelSHAP-type and permutation sampling. KernelSHAP is shap.KernelExplainer
(paired sampling, shap's own enumeration of complete subset sizes); permutation sampling is shap's
Permutation explainer with an Independent masker (antithetic: forward + reverse pass). Both use numpy's global
RNG, seeded per run from a SeedSequence so that a run is reproducible and runs are independent.
"""
import itertools, logging, numpy as np, shap, warnings
from math import comb, factorial
warnings.filterwarnings("ignore")


def run_seed(*key):
    return int(np.random.SeedSequence([int(k) for k in key]).generate_state(1)[0] % (2 ** 31 - 1))


class Counted:
    """Wraps a model function and counts rows (= model evaluations)."""
    def __init__(self, f): self.f = f; self.rows = 0
    def __call__(self, X): self.rows += len(X); return self.f(X)


def kernel_default_nsamples(M): return 2 * M + 2 ** 11


def kernel_split(M, nsamples):
    """Replicates the enumeration logic of shap 0.51 KernelExplainer.explain (checked against its log output in
    tests/test_budget_split.py). Returns (n_total, n_enumerated, n_random, n_full_sizes, n_sizes)."""
    max_samples = 2 ** M - 2 if M <= 30 else 2 ** 30
    nsamples = min(nsamples, max_samples)
    ns = int(np.ceil((M - 1) / 2.0)); nps = int(np.floor((M - 1) / 2.0))
    w = np.array([(M - 1.0) / (i * (M - i)) for i in range(1, ns + 1)]); w[:nps] *= 2; w /= w.sum()
    left = nsamples; rw = w.copy(); nfull = 0; added = 0
    for s in range(1, ns + 1):
        nsub = comb(M, s) * (2 if s <= nps else 1)
        if left * rw[s - 1] / nsub >= 1.0 - 1e-8:
            nfull += 1; left -= nsub; added += nsub
            if rw[s - 1] < 1.0: rw /= 1 - rw[s - 1]
        else:
            break
    return nsamples, added, nsamples - added, nfull, ns


def regime(M, nsamples):
    n, enum, rnd, nfull, ns = kernel_split(M, nsamples)
    if nfull == ns: return "enumerated"
    return "partial" if nfull > 0 else "sampled"


class KernelRunner:
    def __init__(self, f, bg, l1_reg="num_features(10)"):
        self.cf = Counted(f); self.bg = bg; self.B = len(bg); self.l1_reg = l1_reg
        self.ex = shap.KernelExplainer(self.cf, bg)

    def run(self, x, m, seed):
        np.random.seed(seed)
        phi = self.ex.shap_values(x[None], nsamples=int(m), l1_reg=self.l1_reg, silent=True)
        return np.asarray(phi).reshape(-1), self.ex.fx.reshape(-1)[0], self.ex.fnull.reshape(-1)[0], int(self.ex.nsamples)


class PermRunner:
    """Wrapper of shap's own Permutation explainer; used only by the equivalence test and for validating PermFast, not by the delivered runs."""
    def __init__(self, f, bg):
        self.cf = Counted(f); self.bg = bg; self.B = len(bg)
        self.masker = shap.maskers.Independent(bg, max_samples=len(bg))
        self.ex = shap.explainers.Permutation(self.cf, self.masker)

    def run(self, x, m, seed):
        """m = coalition evaluations: npermutations = m // (2d+1), each 2d+1 evals (forward + reverse)."""
        np.random.seed(seed)
        e = self.ex(x[None], max_evals=int(m), silent=True)
        return e.values[0].reshape(-1), float(e.base_values.reshape(-1)[0] + e.values[0].sum()), float(e.base_values.reshape(-1)[0]), int(m // (2 * len(x) + 1)) * (2 * len(x) + 1)


def perm_default_evals(): return 500  # shap 0.51 Permutation.__call__ default max_evals


# ---------------------------------------------------------------- references
def exact_shapley(f, bg, x, chunk_rows=400_000):
    """Exact interventional Shapley values for value function v(S) = mean_b f(x_S, bg_b,~S) by enumerating all 2^d
    coalitions (2^d * B model rows). Returns (phi, v_empty, v_full)."""
    d = len(x); B = len(bg); N = 1 << d
    v = np.empty(N)
    per = max(1, chunk_rows // B)
    bits = ((np.arange(N)[:, None] >> np.arange(d)[None, :]) & 1).astype(bool)  # (N, d) coalition membership
    for a in range(0, N, per):
        mk = bits[a:a + per]; n = len(mk)
        rows = np.where(mk[:, None, :], x[None, None, :], bg[None, :, :]).reshape(n * B, d)
        v[a:a + n] = f(rows).reshape(n, B).mean(1)
    pc = bits.sum(1)
    wts = np.array([factorial(s) * factorial(d - s - 1) / factorial(d) for s in range(d)])
    phi = np.zeros(d); idx = np.arange(N)
    for j in range(d):
        lo = idx[~bits[:, j]]
        phi[j] = (wts[pc[lo]] * (v[lo | (1 << j)] - v[lo])).sum()
    return phi, v[0], v[N - 1]


def lr_closed_form(model, bg, x):
    """Interventional SHAP of a logistic regression in log-odds space: additive in the raw features."""
    Zx = model.prep(x[None]); Zb = model.prep(bg); w = model.w
    contrib_x = np.zeros(len(x)); contrib_b = np.zeros(len(x)); c0 = 0
    cols = {}
    # map raw feature -> its columns in the preprocessed matrix (numeric first, then categoricals in order)
    c = 0
    for k, j in enumerate(model.prep.num): cols[j] = [k]
    c = len(model.prep.num)
    for j in model.prep.cat:
        wd = model.prep.tables[j].shape[1]; cols[j] = list(range(c, c + wd)); c += wd
    phi = np.zeros(len(x))
    for j, cc in cols.items():
        phi[j] = (Zx[0, cc] @ w[cc]) - (Zb[:, cc] @ w[cc]).mean()
    return phi


def tree_reference(est, bg, X, output="probability"):
    """Interventional TreeSHAP with the same background and (default) probability output."""
    ex = shap.TreeExplainer(est, data=bg, feature_perturbation="interventional", model_output=output)
    v = ex.shap_values(X, check_additivity=False)
    v = np.asarray(v)
    if v.ndim == 3: v = v[..., 1]
    return v


# ---------------------------------------------------------------- fast antithetic permutation sampling
class PermFast:
    """Antithetic permutation sampling of the interventional Shapley value: the same estimator as
    shap.explainers.Permutation(max_evals=m) with an Independent masker (npermutations = m // (2d+1); each permutation is
    walked forward and backward, 2d masked evaluations of B rows each), vectorised. Its distribution is checked
    against shap's implementation in tests/test_references.py (item 2: unbiasedness and the variance of the two samplers). shap's own version needs ~3 s per run in python overhead."""
    def __init__(self, f, bg):
        self.cf = Counted(f); self.bg = bg; self.B = len(bg)
        self.v0 = None

    def run(self, x, m, seed, chunk_perms=64):
        rng = np.random.default_rng(seed)
        d = len(x); B = self.B; npm = max(1, int(m) // (2 * d + 1))
        if self.v0 is None: self.v0 = float(self.cf(self.bg).mean())
        fx = float(self.cf(x[None])[0])
        phi = np.zeros(d)
        for a in range(0, npm, chunk_perms):
            k = min(chunk_perms, npm - a)
            perms = np.array([rng.permutation(d) for _ in range(k)])           # (k, d)
            pos = np.empty_like(perms); np.put_along_axis(pos, perms, np.arange(d)[None, :].repeat(k, 0), 1)  # rank of feature in perm
            ks = np.arange(1, d + 1)[None, :, None]
            fwd = pos[:, None, :] < ks                                            # (k, d, d): after adding first j features
            bwd = ~fwd                                                            # complement of first j features
            masks = np.concatenate([fwd, bwd], 1).reshape(-1, d)                  # (k*2d, d)
            rows = np.where(masks[:, None, :], x[None, None, :], self.bg[None, :, :]).reshape(-1, d)
            v = self.cf(rows).reshape(k, 2, d, B).mean(3)
            vf, vb = v[:, 0], v[:, 1]                                             # (k, d) over j=1..d
            vf_prev = np.concatenate([np.full((k, 1), self.v0), vf[:, :-1]], 1)  # v(S_{j-1})
            vb_prev = np.concatenate([np.full((k, 1), fx), vb[:, :-1]], 1)       # v(T_{j-1}), T_0 = full set
            inc = (vf - vf_prev) + (vb_prev - vb)                                 # per perm position j (feature perms[:, j-1])
            for i in range(k):
                phi[perms[i]] += inc[i]
        phi /= 2 * npm
        return phi, fx, self.v0, npm * 2 * d + 1
