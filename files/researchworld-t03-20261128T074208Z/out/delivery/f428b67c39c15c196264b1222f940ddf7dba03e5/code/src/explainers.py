"""Explainer wrappers. All explain ONE instance x for a fixed model f and fixed background B and return
(phi [d], se [d] or None, rows) where rows = number of model-input rows evaluated (the cost unit)."""
import itertools, warnings
import numpy as np, shap
from math import comb

warnings.filterwarnings("ignore")

class Counted:
    def __init__(self, f): self.f, self.rows = f, 0
    def __call__(self, Z):
        Z = np.asarray(Z, dtype=float)
        if Z.ndim == 1: Z = Z[None]
        self.rows += len(Z)
        return self.f(Z)

def shapley_from_v(v, d):
    """Shapley values from the full table of coalition values v[2^d] (bit i of the index = feature i in S)."""
    masks = ((np.arange(2**d)[:, None] >> np.arange(d)) & 1).astype(bool)
    size = masks.sum(1)
    w = np.array([1.0 / (d * comb(d - 1, k)) for k in range(d)])
    phi = np.zeros(d)
    for i in range(d):
        idx_with = np.where(masks[:, i])[0]
        idx_wo = idx_with - (1 << i)
        phi[i] = np.sum(w[size[idx_wo]] * (v[idx_with] - v[idx_wo]))
    return phi

def exact_shap(f, B, x, chunk=2**14):
    """Interventional Shapley values by full enumeration of 2^d coalitions, each averaged over all |B| background rows."""
    d = len(x); nb = len(B)
    masks = ((np.arange(2**d)[:, None] >> np.arange(d)) & 1).astype(bool)
    v = np.empty(2**d)
    per = max(1, chunk // nb)
    for s in range(0, 2**d, per):
        M = masks[s:s + per]
        Z = np.where(M[:, None, :], x[None, None, :], B[None, :, :]).reshape(-1, d)
        v[s:s + per] = f(Z).reshape(len(M), nb).mean(1)
    return shapley_from_v(v, d)

def exact_shap_logistic_additive(fm, B, x, output="prob"):
    """Exact interventional Shapley values for a logistic regression (FastPipe) exploiting that its logit is additive in the
    raw columns: v(S) = mean_b sigma(base_b + M_S . (g(x) - g(B_b))). Same value function as exact_shap, orders faster."""
    d = len(x); nb = len(B)
    def g(j, v):
        tb = fm.tables[j]
        if tb[0] == "cat":
            idx = np.clip(np.searchsorted(tb[1], v), 0, len(tb[1]) - 1); ok = tb[1][idx] == v
            return np.where(ok, tb[2][idx, 0], 0.0)
        return ((v - tb[1]) / tb[2]) * tb[3][0]
    gx = np.array([g(j, x[j]) for j in range(d)]); gB = np.stack([g(j, B[:, j]) for j in range(d)], 1)   # (nb, d)
    b0 = float(fm.b[0]); masks = ((np.arange(2**d)[:, None] >> np.arange(d)) & 1).astype(np.float64)
    v = np.zeros(2**d)
    for b in range(nb):
        z = b0 + gB[b].sum() + masks @ (gx - gB[b])
        v += z if output == "logit" else 1.0 / (1.0 + np.exp(-z))
    return shapley_from_v(v / nb, d)

class Explainers:
    """Holds per-(model,background) state; call .run(name, x, m, seed)."""
    def __init__(self, f, B, model=None, output="prob"):
        self.cf = Counted(f); self.B = np.asarray(B, float); self.model = model; self.output = output
        self.d = self.B.shape[1]; self.nb = len(self.B)
        self._kern = None; self._samp = None; self._perm_rows_per_eval = None

    # ---- budget -> native parameters (nominal budget m = number of coalitions, each averaged over all |B| rows)
    def kernel(self, x, m, seed, l1_reg=False):
        if self._kern is None: self._kern = shap.KernelExplainer(self.cf, self.B)
        np.random.seed(seed)
        v = self._kern.shap_values(x[None], nsamples=int(m), silent=True, l1_reg=l1_reg)
        return np.asarray(v).reshape(-1)[:self.d], None
    def kernel_default(self, x, m, seed):  # library default l1_reg="num_features(10)" (shap 0.51.0): LARS keeps <=10 features, the rest are set to 0, whatever the budget
        if self._kern is None: self._kern = shap.KernelExplainer(self.cf, self.B)
        np.random.seed(seed)
        v = self._kern.shap_values(x[None], nsamples=int(m), silent=True)
        return np.asarray(v).reshape(-1)[:self.d], None
    def permutation(self, x, m, seed):
        if self._perm_rows_per_eval is None:   # calibrate: unique coalitions evaluated per max_evals
            pe = shap.explainers.Permutation(self.cf, shap.maskers.Independent(self.B, max_samples=self.nb), seed=0)
            r0 = self.cf.rows; pe(x[None], max_evals=2 * self.d * 10 + 1, silent=True)
            self._perm_rows_per_eval = (self.cf.rows - r0) / (2 * self.d * 10 + 1) / self.nb
        me = int(max(2 * self.d + 1, round(m / self._perm_rows_per_eval)))
        pe = shap.explainers.Permutation(self.cf, shap.maskers.Independent(self.B, max_samples=self.nb), seed=seed)
        v = pe(x[None], max_evals=me, silent=True).values
        return np.asarray(v).reshape(-1)[:self.d], None
    def sampling(self, x, m, seed):
        if self._samp is None: self._samp = shap.SamplingExplainer(self.cf, self.B)
        np.random.seed(seed)
        ns = int(max(2 * self.d, m * self.nb / 2))   # same rows as Kernel at m (one bg row / sample)
        v = self._samp.shap_values(x[None], nsamples=ns, silent=True)
        return np.asarray(v).reshape(-1)[:self.d], None
    def unbiased(self, x, m, seed, batch=None):
        from shapreg import games, removal
        from shapreg.shapley_unbiased import ShapleyRegression
        np.random.seed(seed)
        ext = removal.MarginalExtension(self.B, self.cf)
        game = games.PredictionGame(ext, x)
        bs = batch or int(min(64, max(4, m // 8)))
        out = ShapleyRegression(game, batch_size=bs, detect_convergence=False, n_samples=max(bs, m // 2), bar=False)
        return np.asarray(out.values).reshape(-1), np.asarray(out.std).reshape(-1)
    def leverage(self, x, m, seed):
        from vendor.leverageshap.leverage_shap import LeverageSHAP
        from vendor.leverageshap.game import Game
        est = LeverageSHAP(self.d, Game(self.cf, self.B, x), paired_sampling=True, random_state=int(seed))
        return np.asarray(est.shap_values(int(m))).reshape(-1), None
    def treeshap(self, x, m=None, seed=0):
        if not hasattr(self, "_tree"):
            self._tree = shap.TreeExplainer(self.model, data=self.B, feature_perturbation="interventional", model_output="raw" if self.output == "logit" else "probability")
        v = self._tree.shap_values(x[None], check_additivity=False)
        v = np.asarray(v)
        if v.ndim == 3: v = v[..., 1] if v.shape[-1] == 2 else v[1]
        return v.reshape(-1)[: self.d], None
    def linear(self, x, m=None, seed=0):
        """Closed form for logistic regression on the logit: f is additive in the raw columns."""
        fm = self.model; d = self.d
        def g(j, v):
            tb = fm.tables[j]
            if tb[0] == "cat":
                idx = np.clip(np.searchsorted(tb[1], v), 0, len(tb[1]) - 1); ok = tb[1][idx] == v
                return np.where(ok, tb[2][idx][..., 0] if tb[2].ndim == 3 else tb[2][idx, 0], 0.0)
            return ((v - tb[1]) / tb[2]) * tb[3][0]
        return np.array([g(j, x[j]) - g(j, self.B[:, j]).mean() for j in range(d)]), None
    def exact(self, x, m=None, seed=0):
        return exact_shap(self.cf, self.B, x), None

    def run(self, name, x, m, seed):
        r0 = self.cf.rows
        phi, se = getattr(self, name)(x, m, seed)
        return phi, se, self.cf.rows - r0
