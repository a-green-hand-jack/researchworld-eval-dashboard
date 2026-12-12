"""Round 5 on the sparse setting B: stacked inference (H6), calibrated forecast (H1'), pattern-conditional factor model (H9),
bagged greedy selection (H10).  Same protocol as src/sparse.py: per test model the target set T_i is a random 25% of its observed
tasks, candidates are the other observed tasks, and every fit uses history rows only.
"""
import zlib
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from fa import FA
import sparse as sp
import r5

KS_B = [1, 2, 3, 5, 8, 12, 20]
STACK = ('fa', 'ridge', 'knn')


# ---------------------------------------------------------------------------------------------- kNN on the completed history
def knn_sparse(Zc, S, xs, T, Ks=(3, 5, 8, 12, 20)):
    """Distance-weighted kNN from the S columns of the soft-impute-completed history to the T columns; K by leave-one-out on the history."""
    F, Y = Zc[:, S], Zc[:, T]
    D = ((F[:, None, :] - F[None, :, :]) ** 2).sum(-1)
    np.fill_diagonal(D, np.inf)
    order = np.argsort(D, axis=1)
    M = F.shape[0]
    best, bk = np.inf, Ks[0]
    for K in Ks:
        K = min(K, M - 1)
        idx = order[:, :K]
        w = 1 / (np.sqrt(np.take_along_axis(D, idx, 1)) + 1e-3)
        pred = (w[:, :, None] * Y[idx]).sum(1) / w.sum(1, keepdims=True)
        e = ((pred - Y) ** 2).mean()
        if e < best: best, bk = e, K
    d = ((F - xs[None]) ** 2).sum(1)
    idx = np.argsort(d)[:bk]
    w = 1 / (np.sqrt(d[idx]) + 1e-3)
    return (w[:, None] * Y[idx]).sum(0) / w.sum()


# ---------------------------------------------------------------------------------------------- pattern-conditional factor model
def kmeans_binary(A, K, seed, iters=25):
    rng = np.random.default_rng(seed)
    M = A.shape[0]
    c = [int(rng.integers(M))]
    for _ in range(K - 1):                                           # k-means++ seeding
        d = np.min([((A - A[i]) ** 2).sum(1) for i in c], axis=0)
        c.append(int(rng.choice(M, p=d / d.sum())) if d.sum() > 0 else int(rng.integers(M)))
    cen = A[c].copy()
    for _ in range(iters):
        lab = np.argmin(((A[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
        new = np.array([A[lab == j].mean(0) if (lab == j).any() else cen[j] for j in range(K)])
        if np.allclose(new, cen): break
        cen = new
    lab = np.argmin(((A[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
    return lab, cen


class PCFA:
    """Hierarchical-mean factor model: history models are clustered by their availability indicator; per-cluster column means are shrunk
    to the global mean (n_cj m_cj + kappa mu_j) / (n_cj + kappa); one loading matrix is fitted on the cluster-centred data; a new model is
    assigned to the nearest cluster centroid from its availability alone.  K = 1 is the global model."""
    def __init__(self, r, K, kappa=10.0, iters=100, seed=0):
        self.r, self.K, self.kappa, self.iters, self.seed = r, K, kappa, iters, seed

    def fit(self, Xh, col_ok):
        self.col_ok = col_ok
        obs = ~np.isnan(Xh)
        mu = np.nanmean(np.where(col_ok[None], Xh, np.nan), axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        if self.K > 1:
            self.lab, self.cen = kmeans_binary(obs[:, col_ok].astype(float), self.K, self.seed)
        else:
            self.lab, self.cen = np.zeros(Xh.shape[0], int), np.zeros((1, int(col_ok.sum())))
        C = np.zeros((self.K, Xh.shape[1]))
        for c in range(self.K):
            rows = self.lab == c
            n = obs[rows].sum(0); s = np.nansum(Xh[rows], 0)
            C[c] = (s + self.kappa * mu) / (n + self.kappa)
        self.C = C
        self.fa = FA(self.r, iters=self.iters).fit(Xh - C[self.lab])
        return self

    def assign(self, obs_row):
        if self.K == 1: return 0
        a = obs_row[self.col_ok].astype(float)
        return int(np.argmin(((self.cen - a[None]) ** 2).sum(1)))

    def predict(self, xs, S, T, c):
        m, v = self.fa.predict(xs - self.C[c, S], S, T)
        return m + self.C[c, T], v

    def loglik_rows(self, X, labs):
        return self.fa.loglik(X - self.C[labs])


def choose_clusters(Xh, col_ok, r, Ks=(1, 2, 3, 5), folds=3, seed=0, iters=80):
    """Number of availability clusters by the held-out marginal log-likelihood of history rows (K-fold over history models)."""
    M = Xh.shape[0]
    parts = np.array_split(np.random.default_rng(seed).permutation(M), folds)
    ll = {K: 0.0 for K in Ks}
    for f in range(folds):
        te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
        for K in Ks:
            m = PCFA(r, K, iters=iters, seed=seed).fit(Xh[tr], col_ok)
            labs = np.array([m.assign(~np.isnan(Xh[i])) for i in te])
            ll[K] += m.loglik_rows(Xh[te], labs).sum() / len(te)
    ll = {K: v / folds for K, v in ll.items()}
    return max(ll, key=ll.get), ll


# ---------------------------------------------------------------------------------------------- one model through the pipeline
def draw_targets(O, rng):
    T = np.sort(rng.choice(O, int(round(0.25 * len(O))), replace=False))
    return T, np.setdiff1d(O, T)


def predict_all(xo, ks_sets, T, fa, Zc, Xh):
    """Members at the sets in ks_sets {k: S_k}: returns {k: dict(member -> (len(T),) predictions, fc_fa, fc_pc)}."""
    out = {}
    for k, S in ks_sets.items():
        d = {}
        m, v = fa.predict(xo[S], S, T); d['fa'] = m
        d['ridge'] = sp.ridge_predict(Zc, Xh, S, xo[S], T)
        d['knn'] = knn_sparse(Zc, S, xo[S], T)
        d['fc_fa'] = float(fa.expected_sq_error(S, T) / len(T))
        out[k] = d
    return out


def stack_pred(d, w):
    return sum(w[i] * d[m] for i, m in enumerate(STACK))


def calibrate_sparse(rec, ks, plug, w, B=200, seed=0, up_q=0.8, names=('fa', 'stack', 'pcfa')):
    """rec[k][name] = (mse per pseudo-model, forecast per pseudo-model) -> same columns as r5.calibrate (see there)."""
    rng = np.random.default_rng(seed)
    rows = []
    for k in ks:
        r_ = dict(k=k)
        for nm in names:
            if nm not in rec[k]: continue
            mse, fc = rec[k][nm]
            r_[f'pseudo_mse_{nm}'] = float(mse.mean())
            if fc is not None:
                r_[f'fc_fold_{nm}'] = float(fc.mean()); r_[f'a_{nm}'] = float(mse.mean() / fc.mean()); r_[f'fc_plug_{nm}'] = plug[k].get(nm, np.nan)
            bm = np.array([mse[rng.integers(0, len(mse), len(mse))].mean() for _ in range(B)])
            r_[f'up80_{nm}'] = float(np.quantile(bm, up_q)); r_[f'conf90_{nm}'] = r5.conf_q(mse, 0.9)
        for m in ('fa', 'ridge', 'knn'):
            if f'm_{m}' in rec[k]: r_[f'pseudo_mse_{m}'] = float(rec[k][f'm_{m}'].mean())
        for i, m in enumerate(STACK): r_[f'w_{m}'] = float(w[k][i])
        r_['n_pseudo'] = len(rec[k]['fa'][0])
        rows.append(r_)
    df = pd.DataFrame(rows)
    iso = lambda y: IsotonicRegression(increasing=False).fit_transform(np.asarray(ks, float), y)
    for nm in names:
        if f'a_{nm}' in df:
            df[f'cal_{nm}'] = iso(df[f'a_{nm}'] * df[f'fc_plug_{nm}'])
        if f'up80_{nm}' in df: df[f'up80_{nm}'] = iso(df[f'up80_{nm}'])
    return df
