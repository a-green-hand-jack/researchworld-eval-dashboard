"""Design-based estimation of a target's full-benchmark accuracy from n sampled items.

s = mean_i y_i over the N items of the supplied matrix (finite-population mean).
A *design* draws n items with known inclusion probabilities (stratified, strata = quantiles of a source-only
frontier prediction, SRS within strata -> exact pi_i and pi_ij, fixed size).  A *predictor* gives p_i for every
item; the difference estimator is
    s_hat = (1/N) [ sum_{i not in I} p_i + sum_{i in I} p~_i + sum_{i in I} (y_i - p~_i)/pi_i ]
where p~ is cross-fitted inside I for target-adapted predictors (K folds) and p~=p for source-only predictors
(then s_hat is exactly design-unbiased for any p).  Variance: stratified SRS formula on residuals e_i = y_i - p~_i.
All arrays are vectorised over (targets M, draws R).
"""
import numpy as np

EPS = 1e-6


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


# ----------------------------------------------------------------------------------------------------------
# Source-derived item quantities (functions of the source matrix only)
# ----------------------------------------------------------------------------------------------------------
class SourceInfo:
    def __init__(self, S, top_frac=0.1):
        """S: (Ms, N) 0/1 source outcomes."""
        self.S = S
        Ms, N = S.shape
        self.Ms, self.N = Ms, N
        acc = S.mean(1)
        order = np.argsort(acc, kind="stable")
        self.order = order
        self.q = (S.sum(0) + 0.5) / (Ms + 1.0)                      # smoothed pass rate over all sources
        m = max(5, int(round(top_frac * Ms)))
        self.m_top = m
        self.top = order[-m:]
        self.q_top = (S[self.top].sum(0) + 0.5) / (m + 1.0)          # pass rate of the strongest m sources
        self.z = logit(self.q)
        self.z_top = logit(self.q_top)
        self.best_acc = acc.max()
        self._svd = None

    def factors(self, k):
        """item loadings of the top-k principal axes of the centred source matrix (item x k), scaled to unit sd."""
        if self._svd is None:
            X = self.S.astype(np.float64)
            X = X - X.mean(0, keepdims=True)
            U, s, Vt = np.linalg.svd(X, full_matrices=False)
            self._svd = Vt
        V = self._svd[:k].T * np.sqrt(self.N)
        return V

    def pF(self, g):
        """source-only prediction for a hypothetical frontier model: strongest sources' pass rate shifted by g logits."""
        return sigmoid(self.z_top + g)

    def features(self, name):
        """item features (N x d, no intercept) for logistic calibration predictors."""
        if name == "z":
            return self.z[:, None]
        if name == "ztop":
            return self.z_top[:, None]
        if name == "z+ztop":
            return np.stack([self.z, self.z_top], 1)
        if name.startswith("z+f"):
            k = int(name[3:])
            return np.concatenate([self.z[:, None], self.factors(k)], 1)
        raise ValueError(name)


# ----------------------------------------------------------------------------------------------------------
# Design
# ----------------------------------------------------------------------------------------------------------
class Design:
    """Stratified fixed-size design. strata: (N,) ints; n_h: allocation. pi_i = n_h/N_h."""

    def __init__(self, strata, n_h, key):
        self.strata = strata
        self.H = len(n_h)
        self.n_h = np.asarray(n_h, int)
        self.N_h = np.bincount(strata, minlength=self.H)
        self.pi = (self.n_h / self.N_h)[strata]
        self.n = int(self.n_h.sum())
        self.N = len(strata)
        self.key = key
        self.members = [np.where(strata == h)[0] for h in range(self.H)]
        # column layout of a draw: strata concatenated
        self.offs = np.concatenate([[0], np.cumsum(self.n_h)])
        self.wt = np.repeat(self.N_h / self.n_h, self.n_h)           # 1/pi per column

    def draw(self, R, rng):
        """R samples; returns (R, n) item indices grouped by stratum, random order within stratum."""
        out = np.empty((R, self.n), dtype=np.int64)
        for h in range(self.H):
            mem = self.members[h]
            nh = self.n_h[h]
            if nh == len(mem):
                out[:, self.offs[h]:self.offs[h + 1]] = mem[None, :]
            else:
                r = rng.random((R, len(mem)))
                pick = np.argpartition(r, nh - 1, axis=1)[:, :nh]
                out[:, self.offs[h]:self.offs[h + 1]] = mem[pick]
        return out

    def variance(self, e):
        """e: (..., n) residuals in column layout -> unbiased stratified SRS variance of the HT total / N."""
        V = 0.0
        for h in range(self.H):
            a, b = self.offs[h], self.offs[h + 1]
            nh, Nh = self.n_h[h], self.N_h[h]
            if nh >= 2 and nh < Nh:
                s2 = e[..., a:b].var(-1, ddof=1)
                V = V + (Nh / self.N) ** 2 * (1 - nh / Nh) * s2 / nh
        return V


def make_design(N, n, pF=None, H=1, c=1.0, floor=2, key=None):
    """H strata = equal-count quantile bins of pF; allocation n_h = n * ((1-c) Neyman_h + c N_h/N) rounded,
    Neyman_h proportional to N_h * sqrt(mean p(1-p)) in the stratum. H=1 -> simple random sampling."""
    if H == 1 or pF is None:
        return Design(np.zeros(N, int), [n], key or ("srs", n))
    order = np.argsort(pF, kind="stable")
    strata = np.empty(N, int)
    strata[order] = np.floor(np.arange(N) * H / N).astype(int)
    N_h = np.bincount(strata, minlength=H)
    pc = np.clip(pF, 0.02, 0.98)
    v_h = np.array([(pc[strata == h] * (1 - pc[strata == h])).mean() for h in range(H)])
    ney = N_h * np.sqrt(v_h)
    alloc = n * ((1 - c) * ney / ney.sum() + c * N_h / N)
    n_h = np.maximum(floor, np.floor(alloc).astype(int))
    n_h = np.minimum(n_h, N_h)
    # largest remainder to reach n exactly
    while n_h.sum() > n:
        cand = np.where(n_h > floor)[0]
        n_h[cand[np.argmax((n_h - alloc)[cand])]] -= 1
    while n_h.sum() < n:
        cand = np.where(n_h < N_h)[0]
        n_h[cand[np.argmax((alloc - n_h)[cand])]] += 1
    return Design(strata, n_h, key or ("strat", n, H, c))


# ----------------------------------------------------------------------------------------------------------
# Predictors: each returns (p_in (M,R,n) cross-fitted, sum_in_full (M,R), sum_all_full (M,R) or scalar)
# ----------------------------------------------------------------------------------------------------------
class Zero:
    name = "none"
    adapted = False

    def run(self, des, idx, y, folds, rng):
        M, R, n = y.shape
        return np.zeros_like(y, dtype=np.float32), 0.0, 0.0


class Fixed:
    """source-only predictor p (N,), fixed before the target is run -> exactly unbiased difference estimator."""
    adapted = False

    def __init__(self, p, name="fixed"):
        self.p = p.astype(np.float64)
        self.name = name
        self.total = self.p.sum()

    def run(self, des, idx, y, folds, rng):
        p_in = self.p[idx]                                           # (R,n)
        return p_in[None], p_in.sum(-1)[None], self.total


class PerTarget:
    """Oracle predictor with one p-vector per target (M,N), fixed before sampling (a function of the target's FULL row:
    used only for the ceilings, never as a method).  The difference estimator with it is unbiased for any P."""
    adapted = False

    def __init__(self, P, name="oracle"):
        self.P = P.astype(np.float64)
        self.name = name
        self.total = self.P.sum(1)[:, None]

    def run(self, des, idx, y, folds, rng):
        p_in = self.P[:, idx]                                        # (M,R,n)
        return p_in, p_in.sum(-1), self.total


def oracle_ability(z, Yt, iters=50):
    """Rasch-type ability ceiling: p_ti = sigmoid(z_i + theta_t), z = source-derived item easiness (logit pass rate),
    theta_t the MLE from the target's full row (solves sum_i p_ti = sum_i y_ti)."""
    M, N = Yt.shape
    s = Yt.sum(1).astype(float)
    th = np.zeros(M)
    for _ in range(iters):
        p = sigmoid(z[None] + th[:, None])
        g = p.sum(1) - s
        h = (p * (1 - p)).sum(1) + 1e-9
        th = th - np.clip(g / h, -2, 2)
    return sigmoid(z[None] + th[:, None]), th


def oracle_logit(F, Yt, lam=1.0, iters=15):
    """Information ceiling: ridge-logistic calibration on source-derived item features F (N,d) fitted on the target's
    FULL row (in-sample), per target. Same family as the `logit` predictors, but with all N labels instead of n."""
    F = (F - F.mean(0)) / (F.std(0) + 1e-9)
    X = np.concatenate([np.ones((len(F), 1)), F], 1)[None]          # (1,N,d)
    lamv = np.concatenate([[1e-4], np.full(F.shape[1], lam)])
    w = np.ones((1, X.shape[1]))
    beta = _fit_logit(X, Yt[:, None, :].astype(np.float64), w, lamv, iters)   # (M,1,d)
    return sigmoid(np.einsum("nd,md->mn", X[0], beta[:, 0]))


def _fit_logit(X, y, w, lam, iters=10):
    """Penalised weighted logistic IRLS. X (R,n,d) shared by targets, y (M,R,n), w (R,n) (0 masks a row), lam (d,)."""
    M, R, n = y.shape
    d = X.shape[2]
    beta = np.zeros((M, R, d))
    L = np.diag(lam)
    for _ in range(iters):
        eta = np.einsum("rnd,mrd->mrn", X, beta)
        p = sigmoid(eta)
        W = w[None] * p * (1 - p)
        g = np.einsum("rnd,mrn->mrd", X, w[None] * (y - p)) - lam * beta
        H = np.einsum("rnd,mrn,rne->mrde", X, W, X, optimize=True) + L
        step = np.linalg.solve(H, g[..., None])[..., 0]
        step = np.clip(step, -4, 4)
        beta = beta + step
    return beta


class Logit:
    """ridge-logistic calibration of target outcomes on source-derived item features; cross-fitted."""
    adapted = True

    def __init__(self, F, lam=1.0, K=5, name="logit", chunk=40):
        self.F = F.astype(np.float64)
        mu, sd = self.F.mean(0), self.F.std(0) + 1e-9
        self.F = (self.F - mu) / sd
        self.F1 = np.concatenate([np.ones((len(F), 1)), self.F], 1)  # intercept first
        self.lam = np.concatenate([[1e-4], np.full(F.shape[1], lam)])
        self.K = K
        self.name = name
        self.chunk = chunk

    def run(self, des, idx, y, folds, rng):
        M, R, n = y.shape
        wt = des.wt / des.wt.mean()
        p_in = np.empty((M, R, n), np.float32)
        sum_in = np.empty((M, R))
        sum_all = np.empty((M, R))
        for a in range(0, R, self.chunk):
            b = min(R, a + self.chunk)
            X = self.F1[idx[a:b]]                                    # (r,n,d)
            yy = y[:, a:b].astype(np.float64)
            w = np.broadcast_to(wt, (b - a, n)).copy()
            pin = np.empty((M, b - a, n))
            for k in range(self.K):
                mask = (folds[a:b] != k)
                beta = _fit_logit(X, yy, w * mask, self.lam)
                te = (folds[a:b] == k)
                eta = np.einsum("rnd,mrd->mrn", X, beta)
                pin = np.where(te[None], sigmoid(eta), pin)
            beta = _fit_logit(X, yy, w, self.lam)
            full_in = sigmoid(np.einsum("rnd,mrd->mrn", X, beta))
            # sum over all items of full-fit prediction
            F1 = self.F1.astype(np.float32)
            eta_all = np.einsum("nd,mrd->mrn", F1, beta.astype(np.float32))
            sum_all[:, a:b] = (1.0 / (1.0 + np.exp(-eta_all))).sum(-1)
            sum_in[:, a:b] = full_in.sum(-1)
            p_in[:, a:b] = pin
        return p_in, sum_in, sum_all


class RidgeSrc:
    """starter-paper AIPW predictor: ridge regression of the target's outcomes on the source models' outcomes
    (features = Ms source outcomes of an item), here weighted and cross-fitted. Linear, unclipped (as published)."""
    adapted = True

    def __init__(self, S, alpha=10.0, K=5, name="ridge_src"):
        self.X = S.T.astype(np.float64)                              # (N, Ms)
        self.xbar = self.X.mean(0)
        self.alpha = alpha
        self.K = K
        self.name = name

    def _fit(self, Xi, y, w, test_X=None):
        """weighted ridge, dual form; Xi (R,n,Ms), y (M,R,n), w (R,n) with zeros = held-out rows.
        returns coef pieces to predict: dict with mu (R,Ms), ybar (M,R), a (M,R,n)"""
        sw = w.sum(-1)                                               # (R,)
        mu = np.einsum("rn,rnf->rf", w, Xi) / sw[:, None]
        Xc = Xi - mu[:, None, :]
        ybar = np.einsum("rn,mrn->mr", w, y) / sw[None]
        yc = y - ybar[..., None]
        K = np.einsum("rnf,rkf->rnk", Xc, Xc)
        n = K.shape[-1]
        winv = np.where(w > 0, 1.0 / np.maximum(w, 1e-12), 1e6)
        A = K + self.alpha * np.eye(n)[None] * winv[:, None, :]
        # held-out rows get huge penalty -> a_j ~ 0; zero their targets
        yc = yc * (w > 0)[None]
        a = np.linalg.solve(A[None], yc[..., None])[..., 0]          # (M,R,n)
        return mu, ybar, a, Xc

    def run(self, des, idx, y, folds, rng, chunk=20):
        M, R, n = y.shape
        wt = des.wt / des.wt.mean()
        p_in = np.empty((M, R, n), np.float32)
        sum_in = np.empty((M, R))
        sum_all = np.empty((M, R))
        N = self.X.shape[0]
        for a0 in range(0, R, chunk):
            b0 = min(R, a0 + chunk)
            r = b0 - a0
            Xi = self.X[idx[a0:b0]]                                  # (r,n,Ms)
            yy = y[:, a0:b0].astype(np.float64)
            w = np.broadcast_to(wt, (r, n)).copy()
            pin = np.zeros((M, r, n))
            for k in range(self.K):
                m = (folds[a0:b0] != k).astype(float)
                mu, ybar, a, Xc = self._fit(Xi, yy, w * m)
                wv = np.einsum("rnf,mrn->mrf", Xc, a)                # (M,r,Ms)
                pred = ybar[..., None] + np.einsum("rnf,mrf->mrn", Xi - mu[:, None, :], wv)
                te = (folds[a0:b0] == k)
                pin = np.where(te[None], pred, pin)
            mu, ybar, a, Xc = self._fit(Xi, yy, w)
            wv = np.einsum("rnf,mrn->mrf", Xc, a)
            full_in = ybar[..., None] + np.einsum("rnf,mrf->mrn", Xi - mu[:, None, :], wv)
            sum_all[:, a0:b0] = N * (ybar + np.einsum("f,mrf->mr", self.xbar, wv) - np.einsum("rf,mrf->mr", mu, wv))
            sum_in[:, a0:b0] = full_in.sum(-1)
            p_in[:, a0:b0] = pin
        return p_in, sum_in, sum_all


# ----------------------------------------------------------------------------------------------------------
def estimate(des, idx, Yt, pred, rng, K=5):
    """Yt (M,N) target outcomes; idx (R,n) sample; returns est (M,R), var (M,R)."""
    y = Yt[:, idx].astype(np.float64)                                # (M,R,n)
    R, n = idx.shape
    folds = np.argsort(rng.random((R, n)), axis=1) % K              # random balanced folds
    p_in, sum_in, sum_all = pred.run(des, idx, y, folds, rng)
    e = y - p_in
    corr = (e * des.wt[None, None]).sum(-1)
    est = (sum_all - sum_in + p_in.sum(-1) + corr) / des.N
    if isinstance(pred, Zero):
        est = corr / des.N
    var = des.variance(e)
    return est, var


def sample_rng(*key):
    import zlib
    return np.random.default_rng([zlib.crc32(str(k).encode()) for k in key])
