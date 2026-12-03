"""Core library: factor model with missing data (EM), conditional-mean prediction, selectors, predictors, metrics.
All matrices are in 'standardised' units: z = (y - mu_train) / sd_train, with mu/sd from training rows' observed entries only.
NaN = missing."""
import numpy as np
from scipy import linalg

# ----------------------------------------------------------------------------- standardisation
def col_stats(Y):
    mu = np.nanmean(Y, 0); sd = np.nanstd(Y, 0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    return mu, sd

# ----------------------------------------------------------------------------- factor analysis with missing data
class FA:
    """z = mu + B f + e, f~N(0,I), e~N(0,diag(D)). EM with missing entries. (mu is estimated, not fixed at 0.)"""
    def __init__(self, r, iters=200, tol=1e-5, dmin=1e-3, seed=0):
        self.r, self.iters, self.tol, self.dmin, self.seed = r, iters, tol, dmin, seed

    def _estep(self, Z, mask, ret_ll=False):
        n, p = Z.shape; r = self.r
        Bt = self.B[:, :, None] * self.B[:, None, :] / self.D[:, None, None]       # p,r,r
        K = (mask @ Bt.reshape(p, -1)).reshape(n, r, r)
        Vinv = np.eye(r)[None] + K
        V = np.linalg.inv(Vinv)
        R = np.where(mask > 0, (np.nan_to_num(Z) - self.mu) / self.D, 0.0)
        u = R @ self.B                                                              # n,r
        m = np.einsum('nab,nb->na', V, u)
        if not ret_ll: return m, V
        yq = (mask * (np.nan_to_num(Z) - self.mu) ** 2 / self.D).sum(1)
        quad = yq - np.einsum('na,na->n', u, m)
        logdet = (mask * np.log(self.D)).sum(1) + np.linalg.slogdet(Vinv)[1]
        ll = -0.5 * (mask.sum(1) * np.log(2 * np.pi) + logdet + quad)
        return m, V, ll

    def fit(self, Z):
        n, p = Z.shape; r = self.r
        mask = (~np.isnan(Z)).astype(float); Z0 = np.nan_to_num(Z)
        self.mu = np.nanmean(Z, 0); self.mu = np.nan_to_num(self.mu)
        # PCA init on mean-imputed data
        X = np.where(mask > 0, Z0 - self.mu, 0.0)
        U, s, Vt = np.linalg.svd(X, full_matrices=False)
        self.B = (Vt[:r].T * (s[:r] / np.sqrt(max(n - 1, 1))))
        res = X - (U[:, :r] * s[:r]) @ Vt[:r]
        self.D = np.maximum((mask * res ** 2).sum(0) / np.maximum(mask.sum(0), 1), 0.05)
        prev = -np.inf; self.ll_trace = []
        for it in range(self.iters):
            m, V, ll = self._estep(Z, mask, True)
            tot = ll.sum() / mask.sum(); self.ll_trace.append(tot)
            if abs(tot - prev) < self.tol: break
            prev = tot
            Ez = np.concatenate([m, np.ones((n, 1))], 1)                           # n,r+1
            Ezz = np.einsum('na,nb->nab', Ez, Ez)
            Ezz[:, :r, :r] += V
            A = (mask.T @ Ezz.reshape(n, -1)).reshape(p, r + 1, r + 1) + 1e-6 * np.eye(r + 1)
            rhs = (mask * Z0).T @ Ez                                                # p,r+1
            Bt = np.linalg.solve(A, rhs[:, :, None])[:, :, 0]
            self.B, self.mu = Bt[:, :r], Bt[:, r]
            nj = np.maximum(mask.sum(0), 1)
            quad = np.einsum('pa,pab,pb->p', Bt, A, Bt)
            Dn = ((mask * Z0 ** 2).sum(0) - 2 * (Bt * rhs).sum(1) + quad) / nj
            self.D = np.maximum(Dn, self.dmin)
        self.n_iter = it + 1
        return self

    def cov(self): return self.B @ self.B.T + np.diag(self.D)

    def loglik(self, Z):
        mask = (~np.isnan(Z)).astype(float)
        return self._estep(Z, mask, True)[2]

    def predict(self, Zs, S, T, want_var=False):
        """conditional mean/variance of columns T given columns S (rows of Zs, no NaN)."""
        Sig = self.cov(); return gauss_cond(Sig, self.mu, Zs, S, T, want_var)

def gauss_cond(Sig, mu, Zs, S, T, want_var=False, jitter=1e-8):
    S = np.asarray(S); T = np.asarray(T)
    Sss = Sig[np.ix_(S, S)] + jitter * np.eye(len(S)); Sts = Sig[np.ix_(T, S)]
    G = linalg.solve(Sss, Sts.T, assume_a='pos')                                   # |S|,|T|
    mean = mu[T] + (Zs - mu[S]) @ G
    if not want_var: return mean
    var = np.diag(Sig[np.ix_(T, T)]) - np.einsum('ts,st->t', Sts, G)
    return mean, np.maximum(var, 1e-9)

# ----------------------------------------------------------------------------- selectors
def greedy_select(Sig, C, T, k, mode='A', W=None):
    """Greedy design on covariance Sig (p x p). Residual covariance R updated by Schur complement.
    mode 'A': maximise reduction of trace(W Sigma_post_TT) (A-optimal, W=I by default);
    mode 'MI': maximise increase of mutual information I(y_S; y_T) (log-det); 'H': max conditional variance (entropy, T-agnostic)."""
    R = Sig.copy(); C = list(C); T = np.asarray(T); S = []
    W = np.eye(len(T)) if W is None else W
    for _ in range(min(k, len(C))):
        Rcc = R[C, C] if False else np.array([R[j, j] for j in C])
        if mode == 'A':
            RT = R[np.ix_(T, C)]                                                     # |T|,|C|
            gain = np.einsum('tc,ts,sc->c', RT, W, RT) / np.maximum(Rcc, 1e-12)
        elif mode == 'MI':
            RTT = R[np.ix_(T, T)] + 1e-9 * np.eye(len(T)); RTC = R[np.ix_(T, C)]
            cond = Rcc - np.einsum('tc,tc->c', RTC, linalg.solve(RTT, RTC, assume_a='pos'))
            gain = np.log(np.maximum(Rcc, 1e-12)) - np.log(np.maximum(cond, 1e-12))
        else:
            gain = Rcc
        best = C[int(np.argmax(gain))]
        S.append(best); C.remove(best)
        R = R - np.outer(R[:, best], R[best, :]) / max(R[best, best], 1e-12)
    return S

def select_qr(Zimp, C, k):
    _, _, piv = linalg.qr(Zimp[:, C], pivoting=True, mode='economic')
    return [C[i] for i in piv[:k]]

def select_maxvar(sd_raw, C, k):
    return [C[i] for i in np.argsort(-sd_raw[C], kind='stable')[:k]]

def select_random(rng, C, k): return list(rng.choice(C, size=min(k, len(C)), replace=False))

def select_stratified(rng, C, k, groups):
    """round-robin over groups (random order inside group, random group order each pass)."""
    G = {}
    for j in C: G.setdefault(groups[j], []).append(j)
    for g in G: rng.shuffle(G[g])
    S = []
    while len(S) < min(k, len(C)):
        keys = [g for g in G if G[g]]; rng.shuffle(keys)
        for g in keys:
            if len(S) < k: S.append(G[g].pop())
    return S

def select_wrapper(Sig_emp, mu, Ztr_val, C, T, k, ridge=1e-3):
    """forward selection by validation error of Gaussian-conditional predictor (Sig_emp from fit split, evaluated on val rows)."""
    S = []; C = list(C)
    for _ in range(min(k, len(C))):
        best, be = None, np.inf
        for j in C:
            Sj = S + [j]
            P = gauss_cond(Sig_emp + ridge * np.eye(len(Sig_emp)), mu, Ztr_val[:, Sj], Sj, T)
            e = np.nanmean((P - Ztr_val[:, T]) ** 2)
            if e < be: best, be = j, e
        S.append(best); C.remove(best)
    return S

# ----------------------------------------------------------------------------- empirical covariance for ridge-type predictors (complete cases / pairwise)
def pairwise_cov(Z):
    mask = (~np.isnan(Z)).astype(float); Z0 = np.nan_to_num(Z)
    n = mask.T @ mask
    mu = np.nan_to_num(np.nanmean(Z, 0))
    X = (Z0 - mu) * mask
    S = (X.T @ X) / np.maximum(n - 1, 1)
    return S, mu

def psd_project(S, eps=1e-6):
    w, V = np.linalg.eigh((S + S.T) / 2); return (V * np.maximum(w, eps)) @ V.T

# ----------------------------------------------------------------------------- predictors (S fixed; train rows may have NaN)
def _ridge_loo_fit(X, Y, alphas):
    """multi-output ridge with intercept; alpha by exact LOO error. X n x s, Y n x t (no NaN)."""
    xm, ym = X.mean(0), Y.mean(0); Xc, Yc = X - xm, Y - ym
    U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    UtY = U.T @ Yc; best = (np.inf, None)
    for a in alphas:
        f = s ** 2 / (s ** 2 + a)
        H = (U ** 2) @ f + 1.0 / len(X)
        Yhat = U @ (f[:, None] * UtY)
        loo = np.mean(((Yc - Yhat) / (1 - H)[:, None]) ** 2)
        if loo < best[0]: best = (loo, a)
    a = best[1]
    W = Vt.T @ ((s / (s ** 2 + a))[:, None] * UtY)
    return W, xm, ym, a

ALPHAS = np.logspace(-2, 4, 13)

def pred_ridge(Ztr, S, T, Zs_test):
    cc = ~np.isnan(Ztr[:, list(S) + list(T)]).any(1)
    if cc.sum() < len(S) + 5: return None
    W, xm, ym, a = _ridge_loo_fit(Ztr[cc][:, S], Ztr[cc][:, T], ALPHAS * max(cc.sum(), 1) / 100.0)
    return (Zs_test - xm) @ W + ym

def pred_meanshift(Ztr, S, T, Zs_test):
    return np.repeat(Zs_test.mean(1, keepdims=True), len(T), 1)

def pred_meanreg(Ztr, S, T, Zs_test):
    m = np.nanmean(Ztr[:, S], 1)
    ok = ~np.isnan(m)
    out = np.zeros((len(Zs_test), len(T))); xt = Zs_test.mean(1)
    for a, t in enumerate(T):
        ok2 = ok & ~np.isnan(Ztr[:, t])
        x, y = m[ok2], Ztr[ok2, t]
        b = np.cov(x, y)[0, 1] / max(np.var(x, ddof=1), 1e-9) if ok2.sum() > 3 else 0.0
        out[:, a] = y.mean() + b * (xt - x.mean())
    return out

KNN_K = [3, 5, 10, 20, 40]
FALLBACKS = {'knn_meanshift': 0, 'ridge_zero': 0}      # counted per call (second grid, thin histories: complete-case predictors can lose all their reference rows)
def pred_knn(Ztr, S, T, Zs_test, max_ref=4000, seed=0):
    cc = ~np.isnan(Ztr[:, list(S)]).any(1)
    idx = np.where(cc)[0]
    if len(idx) < 8: FALLBACKS['knn_meanshift'] += 1; return pred_meanshift(Ztr, S, T, Zs_test)      # fewer than 8 reference rows observe all of S: mean-shift
    if len(idx) > max_ref: idx = np.random.default_rng(seed).choice(idx, max_ref, replace=False)
    Xs, Yt = Ztr[idx][:, S], Ztr[idx][:, T]
    def dist(A, B): return (A ** 2).sum(1)[:, None] + (B ** 2).sum(1)[None] - 2 * A @ B.T
    def knn_pred(D, Y, K):
        nn = np.argpartition(D, K - 1, axis=1)[:, :K]
        Yn = Y[nn]                                                                  # q,K,t
        w = ~np.isnan(Yn); return np.where(w.sum(1) > 0, np.nansum(Yn, 1) / np.maximum(w.sum(1), 1), 0.0)
    Dtr = dist(Xs, Xs); np.fill_diagonal(Dtr, np.inf)                                 # LOO
    best = (np.inf, KNN_K[0])
    for K in KNN_K:
        if K >= len(idx): continue
        e = np.nanmean((knn_pred(Dtr, Yt, K) - Yt) ** 2)
        if e < best[0]: best = (e, K)
    return knn_pred(dist(Zs_test, Xs), Yt, best[1])

def soft_impute_fit(Z, lam, iters=100, tol=1e-4):
    """Soft-Impute (Mazumder et al. 2010) on column-centred Z with NaN; returns (mu, V (p x r), s)."""
    mask = ~np.isnan(Z); mu = np.nanmean(Z, 0); X0 = np.where(mask, Z - mu, 0.0)
    Xh = np.zeros_like(X0)
    for _ in range(iters):
        F = np.where(mask, X0, Xh)
        U, s, Vt = np.linalg.svd(F, full_matrices=False)
        s2 = np.maximum(s - lam, 0.0); r = (s2 > 0).sum()
        Xn = (U[:, :r] * s2[:r]) @ Vt[:r]
        if np.linalg.norm(Xn - Xh) / max(np.linalg.norm(Xh), 1e-9) < tol: Xh = Xn; break
        Xh = Xn
    F = np.where(mask, X0, Xh); U, s, Vt = np.linalg.svd(F, full_matrices=False)
    s2 = np.maximum(s - lam, 0.0); r = max((s2 > 0).sum(), 1)
    return mu, Vt[:r].T, s2[:r]

def softimpute_foldin(model, S, T, Zs, ridge):
    mu, V, s = model
    Vs = V[S] * s[None]; Vt_ = V[T] * s[None]
    G = linalg.solve(Vs.T @ Vs + ridge * np.eye(Vs.shape[1]), Vs.T, assume_a='pos')   # r,|S|
    return mu[T] + ((Zs - mu[S]) @ G.T) @ Vt_.T

# ----------------------------------------------------------------------------- metrics
def nrmse_per_target(P, Y):
    """per-benchmark RMSE in standardised units (sd_train = 1), across test rows."""
    return np.sqrt(np.nanmean((P - Y) ** 2, 0))
