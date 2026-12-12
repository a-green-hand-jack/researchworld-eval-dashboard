"""Predictors (infer unobserved benchmark scores of a new model from its k observed scores) and
benchmark-selection policies. All work in per-column standardised space (train mean/std)."""
import numpy as np
from .fa import fa_em, fa_cov, fa_impute

# ---------------------------------------------------------------- predictors
class Gaussian:
    """E[x | x_J = y] under N(mu, Sigma), with extra ridge tau on Sigma_JJ."""
    def __init__(self, mu, Sigma, tau=0.0):
        self.mu, self.Sigma, self.tau = mu, Sigma, tau
    def predict(self, J, y):
        J = np.asarray(J)
        if len(J) == 0:
            return self.mu.copy()
        S = self.Sigma
        K = S[np.ix_(J, J)] + self.tau * np.eye(len(J))
        a = np.linalg.solve(K, y - self.mu[J])
        return self.mu + S[:, J] @ a


class Mean:
    def __init__(self, mu): self.mu = mu
    def predict(self, J, y): return self.mu.copy()


class Additive:
    """column mean + average standardised residual over the observed benchmarks"""
    def __init__(self, mu): self.mu = mu
    def predict(self, J, y):
        if len(J) == 0: return self.mu.copy()
        return self.mu + np.mean(y - self.mu[J])


class KNN:
    def __init__(self, Xhat, K):
        self.X, self.K = Xhat, K
    def predict(self, J, y):
        if len(J) == 0: return self.X.mean(0)
        d = np.sqrt(((self.X[:, J] - y[None, :]) ** 2).mean(1))
        idx = np.argsort(d)[: self.K]
        w = 1.0 / (d[idx] + 1e-2)
        return (w[:, None] * self.X[idx]).sum(0) / w.sum()


def emp_cov(Xhat):
    Xc = Xhat - Xhat.mean(0)
    return Xc.T @ Xc / len(Xhat)


def pca_cov(Xhat, r):
    S = emp_cov(Xhat)
    ev, V = np.linalg.eigh(S)
    ev, V = ev[::-1], V[:, ::-1]
    low = (V[:, :r] * ev[:r]) @ V[:, :r].T
    resid = np.mean(ev[r:]) if r < len(ev) else 0.0
    return low + resid * np.eye(S.shape[0])


class SoftImpute:
    """Soft-impute matrix completion (Mazumder-Hastie-Tibshirani 2010) on the standardised training matrix, shrinkage
    lam = c * (largest singular value). A new model's row (k observed cells) is appended and the completion is re-run from the
    warm-started training completion for `fold_iters` iterations; the prediction is the low-rank reconstruction of that row."""
    def __init__(self, Z, c, iters=100, fold_iters=15):
        self.mask = ~np.isnan(Z)
        self.Zf = np.where(self.mask, Z, 0.0)
        s1 = np.linalg.svd(self.Zf, compute_uv=False)[0]
        self.lam = c * s1
        self.fold_iters = fold_iters
        L = np.zeros_like(self.Zf)
        for _ in range(iters):
            F = np.where(self.mask, self.Zf, L)
            U, s, Vt = np.linalg.svd(F, full_matrices=False)
            L = (U * np.maximum(s - self.lam, 0)) @ Vt
        self.L = L
    def predict(self, J, y):
        N = self.Zf.shape[1]
        if len(J) == 0: return np.zeros(N)
        mask = np.vstack([self.mask, np.zeros((1, N), bool)]); mask[-1, J] = True
        base = np.vstack([self.Zf, np.zeros((1, N))]); base[-1, J] = y
        L = np.vstack([self.L, np.zeros((1, N))])
        for _ in range(self.fold_iters):
            U, s, Vt = np.linalg.svd(np.where(mask, base, L), full_matrices=False)
            L = (U * np.maximum(s - self.lam, 0)) @ Vt
        return L[-1]


GRIDS = {
    "mean": [None], "additive": [None],
    "ridge": [0.01, 0.1, 0.3, 1.0, 3.0],
    "knn": [3, 5, 10, 20],
    "pcaridge": [1, 2, 3, 4, 6, 8],
    "fa": [1, 2, 3, 4, 6, 8, 12],
    "gauss": [0.0, 0.1, 0.3, 0.6],
    "softimpute": [0.02, 0.05, 0.1, 0.2, 0.4],
}
PREDICTORS = [p for p in GRIDS if p != "softimpute"]      # soft-impute is run separately (run_all.py: baseline runs)


def grid(name, N):
    g = GRIDS[name]
    if name in ("fa", "pcaridge"):
        g = [r for r in g if r <= max(1, N // 2)]
    return g


def standardise(Xtr):
    mu = np.nanmean(Xtr, 0)
    sd = np.nanstd(Xtr, 0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    return mu, sd


class FoldModels:
    """All predictors, for all hyper-parameter values, fitted on one training matrix (standardised)."""
    def __init__(self, Z, seed=0, fa_iters=150):
        self.Z = Z
        self.fa = {r: fa_em(Z, r, iters=fa_iters, seed=seed) for r in sorted(set(grid("fa", Z.shape[1])) | {min(3, Z.shape[1] // 2)})}
        self.imp_r = 3
        self.Xhat = fa_impute(Z, self.fa[min(3, Z.shape[1] // 2)])
        self.mu = np.nanmean(Z, 0)
        S = emp_cov(self.Xhat)
        Sg = fa_em  # placeholder for readability
        # Gaussian full covariance (EM-free: covariance of FA-imputed data + FA residual variance diag) shrunk to diagonal
        # (imputation with FA r=3 fills missing cells; add the missing-data variance back through diag of FA psi)
        self.S_emp = S
        self._si = {}

    def get(self, name, hp):
        if name == "mean": return Mean(self.mu)
        if name == "additive": return Additive(self.mu)
        if name == "ridge": return Gaussian(self.Xhat.mean(0), self.S_emp, tau=hp)
        if name == "knn": return KNN(self.Xhat, hp)
        if name == "pcaridge": return Gaussian(self.Xhat.mean(0), pca_cov(self.Xhat, hp), tau=0.05)
        if name == "fa":
            f = self.fa[hp]; return Gaussian(f["mu"], fa_cov(f), tau=0.0)
        if name == "gauss":
            S = self.S_emp; D = np.diag(np.diag(S))
            return Gaussian(self.Xhat.mean(0), (1 - hp) * S + hp * D, tau=0.02)
        if name == "softimpute":
            if hp not in self._si: self._si[hp] = SoftImpute(self.Z, hp)
            return self._si[hp]
        raise KeyError(name)


# ---------------------------------------------------------------- selection
def greedy_A(Sigma, kmax, avail=None, first=None, crit=None):
    """Greedy A-optimal design: repeatedly add the column that maximises the reduction of the total conditional
    variance of the not-yet-selected columns, gain_j = ||C[:, j]||^2 / C[j, j]  (C = conditional covariance).
    `avail`: boolean mask of the columns that may be chosen; `crit`: boolean mask of the columns whose conditional variance is
    summed (default: all columns), so that the design can target a given set of benchmarks."""
    C = Sigma.copy()
    N = len(C)
    chosen = []
    ok = np.ones(N, bool) if avail is None else avail.copy()
    for _ in range(kmax):
        d = np.diag(C).copy()
        g = ((C if crit is None else C[crit]) ** 2).sum(0) / np.maximum(d, 1e-9)
        g[~ok] = -np.inf
        for c in chosen: g[c] = -np.inf
        j = int(np.argmax(g))
        if not np.isfinite(g[j]): break
        chosen.append(j)
        C = C - np.outer(C[:, j], C[j, :]) / max(C[j, j], 1e-9)
    return chosen


def order_random(N, rng): return list(rng.permutation(N))


def order_hub(Xhat):
    R = np.corrcoef(Xhat.T)
    s = (np.abs(R).sum(0) - 1) / (len(R) - 1)
    return list(np.argsort(-s))


def order_maxvar(Xraw_tr):
    return list(np.argsort(-np.nanstd(Xraw_tr, 0)))


def order_pivqr(Xhat):
    """column-pivoted QR on the standardised imputed matrix (greedy on residual column norm; CUR-style)."""
    Xc = (Xhat - Xhat.mean(0)) / np.maximum(Xhat.std(0), 1e-8)
    R = Xc.copy()
    chosen = []
    for it in range(min(Xc.shape)):
        n = (R ** 2).sum(0)
        n[chosen] = -1
        j = int(np.argmax(n))
        if it == 0: j = order_hub(Xhat)[0]      # all standardised columns have the same norm: break the tie by the hub score
        if n[j] <= 1e-10: break
        chosen.append(j)
        q = R[:, j] / np.linalg.norm(R[:, j])
        R = R - np.outer(q, q @ R)
    rest = [c for c in order_hub(Xhat) if c not in chosen]
    return chosen + rest


def order_medoids(Xhat, k, rng, n_init=5):
    """k-medoids of benchmarks under distance 1-|corr| (alternating, best of n_init)."""
    R = np.abs(np.corrcoef(Xhat.T)); D = 1 - R
    N = len(D)
    best, bc = None, np.inf
    for _ in range(n_init):
        med = list(rng.choice(N, k, replace=False))
        for _ in range(30):
            lab = np.argmin(D[:, med], 1)
            new = []
            for c in range(k):
                mem = np.where(lab == c)[0]
                if len(mem) == 0: new.append(med[c]); continue
                new.append(int(mem[np.argmin(D[np.ix_(mem, mem)].sum(1))]))
            if new == med: break
            med = new
        cost = D[:, med].min(1).sum()
        if cost < bc: bc, best = cost, med
    rest = [c for c in order_hub(Xhat) if c not in best]
    return list(best) + rest


def order_stratified(Xhat, types, k):
    """one benchmark per task type in round-robin, within a type take highest hub score."""
    hub = order_hub(Xhat)
    pos = {c: i for i, c in enumerate(hub)}
    by = {}
    for c in hub: by.setdefault(types[c], []).append(c)
    # type order: by size of type (descending) so small k covers the large categories first
    tl = sorted(by, key=lambda t: -len(by[t]))
    out = []
    i = 0
    while len(out) < len(hub):
        for t in tl:
            if i < len(by[t]): out.append(by[t][i])
        i += 1
    return out


def order_greedy_lomo(Xhat, Zobs_mask, model, kmax):
    """Forward selection minimising the in-sample leave-model-out-free training error of a fixed Gaussian predictor
    (empirical-risk greedy). Targets = observed training cells not in J."""
    M, N = Xhat.shape
    S, mu = model.Sigma, model.mu
    chosen = []
    for _ in range(min(kmax, N - 1)):
        best, bj = np.inf, None
        for j in range(N):
            if j in chosen: continue
            J = chosen + [j]
            K = S[np.ix_(J, J)] + model.tau * np.eye(len(J))
            B = np.linalg.solve(K, S[J, :])                     # |J| x N
            pred = mu[None, :] + (Xhat[:, J] - mu[J][None, :]) @ B
            err = ((pred - Xhat) ** 2) * Zobs_mask
            err[:, J] = 0
            e = err.sum() / (Zobs_mask.sum() - Zobs_mask[:, J].sum())
            if e < best: best, bj = e, j
        chosen.append(bj)
    return chosen
