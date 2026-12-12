"""Predictors g_i in [0,1] for a new model's item outcomes from source-model responses.

All hyper-parameters are chosen on source models only (cross-fitting over source models).
Ridge (dual form): features of item i = source-model responses x_i in {0,1}^Ms plus a constant.
"""
import numpy as np

ALPHAS = np.array([1.0, 10.0, 100.0, 1000.0], dtype=np.float32)
C2 = 1000.0  # squared scale of the intercept feature (large => practically unpenalised intercept)


def ridge_fit_predict(Kall, S, Y, alphas=None):
    """Kall: (N,n) kernel between all items and the fit items S (n,) ; Y: (n,T) outcomes.
    Returns predictions (N,T) for each alpha: array (A,N,T)."""
    alphas = ALPHAS if alphas is None else alphas
    Kss = Kall[S] + C2
    w, V = np.linalg.eigh(Kss.astype(np.float64))
    VtY = V.T @ Y.astype(np.float64)
    Kc32 = (Kall + C2).astype(np.float32)
    out = np.empty((len(alphas),) + (Kall.shape[0], Y.shape[1]), np.float32)
    for a, al in enumerate(alphas):
        coef = V @ (VtY / (w[:, None] + al))
        out[a] = np.clip(Kc32 @ coef.astype(np.float32), 0.0, 1.0)
    return out


NB = 10  # bins of predicted probability for the residual-variance calibration curve


def source_cv_ridge(A, S, folds, Kfull=None):
    """Cross-fitting over source models (each fold's models play the new model; the others are features).
    A: (Ms,N) source matrix, S: pilot items on which the held-out models are 'observed'.
    Returns dict with, per alpha: sq (A,N) mean over source models of (y-g)^2 per item;
    mse (A,) over items outside S; cal_sum/cal_cnt (A,NB): residual^2 binned by predicted g (items outside S)."""
    Ms, N = A.shape
    if Kfull is None:
        Kfull = A.T @ A[:, S]                      # (N,n)
    na = len(ALPHAS)
    sq = np.zeros((na, N), np.float64)
    cal_sum = np.zeros((na, NB)); cal_cnt = np.zeros((na, NB))
    mask = np.ones(N, bool); mask[S] = False
    for f in folds:
        Af = A[f]
        Kf = Kfull - Af.T @ Af[:, S]
        Yf = Af[:, S].T                            # (n,|f|)
        P = ridge_fit_predict(Kf, S, Yf)           # (A,N,|f|)
        R = (Af.T[None] - P) ** 2
        sq += R.sum(2)
        Pm, Rm = P[:, mask, :], R[:, mask, :]
        b = np.minimum((Pm * NB).astype(np.int64), NB - 1)
        for a in range(na):
            cal_sum[a] += np.bincount(b[a].ravel(), weights=Rm[a].ravel(), minlength=NB)
            cal_cnt[a] += np.bincount(b[a].ravel(), minlength=NB)
    sq /= Ms
    return dict(sq=sq, mse=sq[:, mask].mean(1), cal_sum=cal_sum, cal_cnt=cal_cnt)


def calib_curve(cal_sum, cal_cnt):
    """E[(y-g)^2 | g in bin]; bins with <20 observations fall back to the Bernoulli value m(1-m)."""
    mid = (np.arange(NB) + 0.5) / NB
    h = cal_sum / np.maximum(cal_cnt, 1)
    return np.where(cal_cnt >= 20, h, mid * (1 - mid))


def make_folds(Ms, k, rng):
    perm = rng.permutation(Ms)
    return [np.sort(x) for x in np.array_split(perm, min(k, Ms))]


# ----------------------------------------------------------------------------------------------
# Predictor classes: common interface used by core.run_cell
#   cv(S)          -> dict(sq (H,N), mse (H,), cal_sum (H,NB), cal_cnt (H,NB))  [source cross-fit]
#   fit(S, Y, h)   -> G (N,T) predictions in [0,1] of the test models' outcomes (fit on items S, Y (T,N))
# H = size of the hyper-parameter grid; all selection is by source cross-fit error only.
# ----------------------------------------------------------------------------------------------
def _cal_accumulate(P, R, mask, cal_sum, cal_cnt):
    Pm, Rm = P[:, mask, :], R[:, mask, :]
    b = np.minimum((Pm * NB).astype(np.int64), NB - 1)
    for a in range(P.shape[0]):
        cal_sum[a] += np.bincount(b[a].ravel(), weights=Rm[a].ravel(), minlength=NB)
        cal_cnt[a] += np.bincount(b[a].ravel(), minlength=NB)


class RidgePred:
    name = "ridge"

    def __init__(self, A, folds):
        self.A, self.folds = A, folds
        self.H = len(ALPHAS)

    def cv(self, S, Kfull=None):
        return source_cv_ridge(self.A, S, self.folds, Kfull)

    def fit(self, S, Y, h, Kfull=None):
        if Kfull is None:
            Kfull = self.A.T @ self.A[:, S]
        return ridge_fit_predict(Kfull, S, Y[:, S].T, ALPHAS[[h]])[0]


def _logit_fit(X, Y, lam, iters=12):
    """Batched ridge-logistic regression. X (n,p) shared design (col 0 = intercept, unpenalised),
    Y (n,B) in {0,1}; returns beta (p,B)."""
    n, p = X.shape; B = Y.shape[1]
    pen = np.full(p, lam); pen[0] = 1e-6
    beta = np.zeros((p, B))
    for _ in range(iters):
        eta = np.clip(X @ beta, -30, 30)
        pr = 1 / (1 + np.exp(-eta))
        w = np.maximum(pr * (1 - pr), 1e-5)
        grad = X.T @ (Y - pr) - pen[:, None] * beta
        H = np.einsum("ni,nb,nj->bij", X, w, X) + np.diag(pen)[None]
        step = np.linalg.solve(H, grad.T[:, :, None])[:, :, 0].T
        beta = beta + step
        if np.abs(step).max() < 1e-4:
            break
    return beta


def item_features(A, kmax):
    """(N, 2+kmax) item features from a source matrix: [1, standardised logit difficulty, top-kmax singular directions
    of the two-way-centred matrix (standardised)]."""
    Ms, N = A.shape
    d = np.clip(A.mean(0), 1.0 / (Ms + 2), 1 - 1.0 / (Ms + 2))
    ld = np.log(d / (1 - d)); ld = (ld - ld.mean()) / (ld.std() + 1e-9)
    Bc = A - A.mean(1, keepdims=True) - A.mean(0, keepdims=True) + A.mean()
    w, U = np.linalg.eigh((Bc @ Bc.T).astype(np.float64))
    o = np.argsort(w)[::-1][:kmax]
    w, U = np.maximum(w[o], 1e-9), U[:, o]
    V = (Bc.T @ U) / np.sqrt(w)                    # (N,k) orthonormal item directions
    V = (V - V.mean(0)) / (V.std(0) + 1e-9)
    return np.concatenate([np.ones((N, 1)), ld[:, None], V], axis=1).astype(np.float64)


class LowRankLogit:
    """IRT-like predictor: item features from the source matrix (log-difficulty + top-k singular directions of the
    two-way-centred source matrix) and a ridge-logistic 'ability' vector fitted per test model on the observed items.
    Item features of the cross-fit fold f are computed from the source models outside f only."""
    name = "lr"
    KS = (0, 2, 5, 10)
    LAMS = (1.0, 10.0)

    def __init__(self, A, folds):
        self.A, self.folds = A, folds
        self.grid = [(k, l) for k in self.KS for l in self.LAMS]
        self.H = len(self.grid)
        self.Phi_all = self._features(A)
        self.Phi_fold = [self._features(np.delete(A, f, axis=0)) for f in folds]

    def _features(self, A):
        return item_features(A, max(self.KS))

    def _X(self, Phi, k):
        return Phi[:, : 2 + k]

    def _predict(self, Phi, S, Y, k, lam):
        beta = _logit_fit(self._X(Phi, k)[S], Y, lam)
        return (1 / (1 + np.exp(-np.clip(self._X(Phi, k) @ beta, -30, 30)))).astype(np.float32)

    def cv(self, S):
        A = self.A; Ms, N = A.shape
        sq = np.zeros((self.H, N)); mask = np.ones(N, bool); mask[S] = False
        cal_sum = np.zeros((self.H, NB)); cal_cnt = np.zeros((self.H, NB))
        for f, Phi in zip(self.folds, self.Phi_fold):
            Yf = A[f][:, S].T.astype(np.float64)
            P = np.stack([self._predict(Phi, S, Yf, k, l) for (k, l) in self.grid])   # (H,N,|f|)
            R = (A[f].T[None] - P) ** 2
            sq += R.sum(2)
            _cal_accumulate(P, R, mask, cal_sum, cal_cnt)
        sq /= Ms
        return dict(sq=sq, mse=sq[:, mask].mean(1), cal_sum=cal_sum, cal_cnt=cal_cnt)

    def fit(self, S, Y, h):
        k, l = self.grid[h]
        return self._predict(self.Phi_all, S, Y[:, S].T.astype(np.float64), k, l)


class AutoPred:
    """Predictor class chosen per call of cv() by the smaller source cross-fit error (source models only):
    ridge on source responses vs low-dimensional / low-rank logistic. fit() uses the class chosen by the last cv()."""
    name = "auto"

    def __init__(self, A, folds):
        self.parts = [RidgePred(A, folds), LowRankLogit(A, folds)]
        self.last = 0

    def cv(self, S):
        cvs = [p.cv(S) for p in self.parts]
        self.last = int(np.argmin([c["mse"].min() for c in cvs]))
        out = dict(cvs[self.last]); out["cls"] = self.last
        return out

    def fit(self, S, Y, h):
        return self.parts[self.last].fit(S, Y, h)


def dopt_items(A, n1, kmax=5):
    """Purposive S1: greedy D-optimal choice of n1 items for the (1+1+kmax)-dim logistic recalibration, features from
    the source matrix only (deterministic given A)."""
    Phi = item_features(A, kmax)
    p = Phi.shape[1]
    M = 1e-3 * np.eye(p); Minv = np.linalg.inv(M)
    chosen = []; avail = np.ones(len(Phi), bool)
    for _ in range(n1):
        score = np.einsum("ij,jk,ik->i", Phi, Minv, Phi); score[~avail] = -1
        i = int(np.argmax(score)); chosen.append(i); avail[i] = False
        x = Phi[i]; Mx = Minv @ x
        Minv = Minv - np.outer(Mx, Mx) / (1 + x @ Mx)
    return np.sort(np.array(chosen))
