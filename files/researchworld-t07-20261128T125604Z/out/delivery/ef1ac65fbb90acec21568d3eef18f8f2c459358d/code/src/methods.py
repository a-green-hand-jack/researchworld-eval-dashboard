"""Designs (which k items), predictors (control variates / models), and estimators for target accuracy.

Notation: Ys (m x n) source 0/1 matrix; target responses on the coreset only are used by methods.
A *design* is built from source data only, so one coreset is shared by all targets of a split within a draw.
A design returns (idx, w): item indices (k,) and weights w (k,) such that  sum_i w_i * v_i  is the
design-unbiased (Horvitz-Thompson) estimate of the population mean of any per-item quantity v.
"""
import numpy as np
import torch

EPS = 1e-9


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


# ------------------------------------------------------------------ source-side info (cached per split)
class SourceInfo:
    def __init__(self, Ys, seed=0, H=10, irt_dims=(1, 2, 4, 8), fit_irt=True, k_val=50, cache=None):
        self.Ys = Ys
        m, n = Ys.shape
        self.m, self.n = m, n
        self.p = (Ys.sum(0) + 0.5) / (m + 1.0)               # smoothed item difficulty over sources
        self.s = np.sqrt(self.p * (1 - self.p))               # item-level sd of source outcomes
        self.mu = Ys.mean(1)                                  # source accuracies
        order = np.argsort(self.p, kind="stable")
        self.H = H
        self.strata_diff = np.empty(n, dtype=int)
        for h, chunk in enumerate(np.array_split(order, H)):
            self.strata_diff[chunk] = h
        xs = logit(self.p)
        self.x_cal = (xs - xs.mean()) / (xs.std() + EPS)
        # top-end disagreement: sd over the top-quartile source models
        top = np.argsort(-self.mu)[: max(5, m // 4)]
        pt = (Ys[top].sum(0) + 0.5) / (len(top) + 1.0)
        self.s_top = np.sqrt(pt * (1 - pt))
        self._cluster = None
        self.irt = None
        self.irt_d = None
        self.seed = seed
        if fit_irt:
            import os, joblib
            if cache is not None and os.path.exists(cache):
                self.irt, self.irt_d, self.irt_val = joblib.load(cache)
            else:
                self.fit_irt_select(irt_dims, k_val)
                if cache is not None:
                    os.makedirs(os.path.dirname(cache), exist_ok=True)
                    tmp = cache + f".tmp{os.getpid()}"
                    joblib.dump((self.irt, self.irt_d, self.irt_val), tmp)
                    os.replace(tmp, cache)

    def strata_cluster(self):
        if self._cluster is None:
            from sklearn.cluster import KMeans
            km = KMeans(self.H, n_init=1, random_state=self.seed).fit(self.Ys.T)
            self._cluster = km.labels_.astype(int)
        return self._cluster

    # ---- low-rank logistic (multidimensional 2PL-type) model on sources
    def fit_irt(self, Y, d, iters=60, gamma=0.1, seed=0):
        torch.manual_seed(seed)
        m, n = Y.shape
        Yt = torch.tensor(Y, dtype=torch.float32)
        L = logit((Y.sum(0) + 0.5) / (m + 1.0))
        Z = Y - Y.mean(0, keepdims=True)
        U, S, Vt = np.linalg.svd(Z, full_matrices=False)
        th0 = U[:, :d] * np.sqrt(S[:d]) * 0.5
        A0 = Vt[:d].T * np.sqrt(S[:d]) * 0.5 / np.sqrt(max(m, 1)) * 2
        th = torch.tensor(np.ascontiguousarray(th0 / (th0.std(0, keepdims=True) + EPS)), dtype=torch.float32, requires_grad=True)
        A = torch.tensor(np.ascontiguousarray(A0), dtype=torch.float32, requires_grad=True)
        b = torch.tensor(L, dtype=torch.float32, requires_grad=True)
        opt = torch.optim.LBFGS([th, A, b], lr=1.0, max_iter=iters, history_size=20, line_search_fn="strong_wolfe")

        def closure():
            opt.zero_grad()
            z = th @ A.T + b
            loss = torch.nn.functional.binary_cross_entropy_with_logits(z, Yt, reduction="sum")
            loss = loss + 0.5 * (th ** 2).sum() + 0.5 * gamma * (A ** 2).sum()
            loss.backward()
            return loss
        opt.step(closure)
        return th.detach().numpy().astype(np.float64), A.detach().numpy().astype(np.float64), b.detach().numpy().astype(np.float64)

    def fit_irt_select(self, dims, k_val, R=10):
        """Choose latent dimension by an inner leave-model-out split of the *sources* (20% held out); refit on all sources."""
        rng = np.random.RandomState(self.seed + 17)
        m, n = self.Ys.shape
        perm = rng.permutation(m)
        nv = max(2, m // 5)
        val, tr = perm[:nv], perm[nv:]
        kv = min(k_val, n // 4)
        subsets = [rng.choice(n, kv, replace=False) for _ in range(R)]
        accv = self.Ys[val].mean(1)
        best, best_d = None, None
        self.irt_val = {}
        for d in dims:
            if d >= len(tr):
                continue
            th, A, b = self.fit_irt(self.Ys[tr], d, seed=self.seed)
            err = 0.0
            for idx in subsets:
                st = fit_ability(A[idx], b[idx], self.Ys[val][:, idx], lam=1.0)
                est = sigmoid(st @ A.T + b[None, :]).mean(1)
                err += np.mean((est - accv) ** 2)
            err /= R
            self.irt_val[d] = err
            if best is None or err < best:
                best, best_d = err, d
        th, A, b = self.fit_irt(self.Ys, best_d, seed=self.seed)
        self.irt = (A, b)
        self.irt_d = best_d


def fit_ability(X, off, Y, lam=1.0, iters=12, lam_vec=None):
    """Batched ridge-logistic MAP. X (k x d) design, off (k,), Y (T x k) 0/1. Returns theta (T x d)."""
    T, k = Y.shape
    d = X.shape[1]
    lv = np.full(d, lam) if lam_vec is None else np.asarray(lam_vec, dtype=float)
    th = np.zeros((T, d))
    eye = np.diag(lv)
    for _ in range(iters):
        z = th @ X.T + off[None, :]
        p = sigmoid(z)
        g = (Y - p) @ X - th * lv[None, :]
        w = p * (1 - p)
        Hm = np.einsum("tk,kd,ke->tde", w, X, X) + eye[None]
        step = np.linalg.solve(Hm, g[..., None])[..., 0]
        step = np.clip(step, -3, 3)
        th = th + step
        if np.abs(step).max() < 1e-5:
            break
    return th


# ------------------------------------------------------------------ designs
def _alloc(weights, k, caps):
    """Integer allocation of k over strata proportional to weights, >=1 each if possible, <= caps (largest remainder)."""
    H = len(weights)
    kh = np.zeros(H, dtype=int)
    if k >= H:
        kh += 1
    w = np.asarray(weights, dtype=float)
    rem = k - kh.sum()
    while rem > 0:
        room = kh < caps
        if not room.any():
            break
        tgt = w * k / w.sum()
        # give next unit to stratum with largest deficit among those with room
        deficit = np.where(room, tgt - kh, -np.inf)
        j = int(np.argmax(deficit))
        kh[j] += 1
        rem -= 1
    while kh.sum() > k:  # only if k < H
        j = int(np.argmax(kh)); kh[j] -= 1
    return kh


def design_srs(n, k, U, **kw):
    idx = np.argpartition(U, k)[:k]
    return idx, np.full(k, 1.0 / k)


def design_strat(si, k, U, labels, allocation="prop", lam=0.5):
    """Stratified SRS. allocation: 'prop' (proportional) or 'ney' (Neyman, mixed with proportional by lam)."""
    n = len(U)
    H = labels.max() + 1
    Nh = np.bincount(labels, minlength=H)
    if allocation == "prop":
        a = Nh.astype(float)
    else:
        Sh = np.array([np.sqrt((si.p[labels == h] * (1 - si.p[labels == h])).mean()) for h in range(H)])
        Sbar = (Nh * Sh).sum() / n
        a = Nh * ((1 - lam) + lam * Sh / (Sbar + EPS))
    kh = _alloc(a, k, Nh)
    idx, w = [], []
    for h in range(H):
        mem = np.nonzero(labels == h)[0]
        if kh[h] == 0:
            continue
        sel = mem[np.argpartition(U[mem], kh[h] - 1)[: kh[h]]] if kh[h] < len(mem) else mem
        idx.append(sel)
        w.append(np.full(len(sel), Nh[h] / (n * len(sel))))
    return np.concatenate(idx), np.concatenate(w)


def inclusion_probs(score, k, lam=0.5):
    """pi_i = k * [(1-lam)/n + lam*score_i/sum(score)], capped at 1 (iterative), sums to k."""
    n = len(score)
    base = (1 - lam) / n + lam * score / score.sum()
    pi = np.minimum(k * base, 1.0)
    for _ in range(50):
        free = pi < 1.0
        need = k - (~free).sum()
        if need <= 0:
            break
        pi_f = k * base[free]
        pi_f = pi_f * need / pi_f.sum()
        pi_new = np.ones(n)
        pi_new[free] = pi_f
        if (pi_new[free] <= 1.0 + 1e-12).all():
            pi = np.minimum(pi_new, 1.0)
            break
        pi = np.minimum(pi_new, 1.0)
    return pi


def design_pps(si, k, U, U2, score="s", lam=0.5):
    """Fixed-size unequal-probability design (systematic PPS over a random order); HT weights 1/(n*pi)."""
    n = len(U)
    sc = si.s if score == "s" else si.s_top
    pi = inclusion_probs(sc, k, lam)
    order = np.argsort(U)
    cum = np.cumsum(pi[order])
    u0 = U2
    marks = u0 + np.arange(k)
    pos = np.searchsorted(cum, marks, side="right")
    pos = np.minimum(pos, n - 1)
    idx = order[pos]
    # systematic with pi<=1 can in rare numeric cases repeat an item; fix by replacing duplicates
    if len(np.unique(idx)) < k:
        idx = np.unique(idx)
        extra = k - len(idx)
        cand = np.setdiff1d(order[:], idx)
        idx = np.concatenate([idx, cand[:extra]])
    return idx, 1.0 / (n * pi[idx])


# ------------------------------------------------------------------ predictors
class PredCal:
    """2-parameter calibration on source item difficulty: sigma(a + b * z_i), z_i standardized logit of source accuracy."""
    name = "cal"

    def __init__(self, si):
        self.si = si
        self.X = np.stack([np.ones(si.n), si.x_cal], 1)

    def fit(self, idx, Yc):
        return fit_ability(self.X[idx], np.zeros(len(idx)), Yc, lam_vec=[0.1, 0.1])

    def predict(self, st, items):
        return sigmoid(st @ self.X[items].T)


class PredIRT:
    name = "irt"

    def __init__(self, si):
        self.si = si
        self.A, self.b = si.irt

    def fit(self, idx, Yc):
        return fit_ability(self.A[idx], self.b[idx], Yc, lam=1.0)

    def predict(self, st, items):
        return sigmoid(st @ self.A[items].T + self.b[items][None, :])


class PredRidge:
    """Ridge regression of the target's coreset outcomes on the sources' outcomes on the same items (the AIPW predictor
    of the data repository: sklearn Ridge(alpha=10), intercept); predictions on any item from the sources' outcomes."""
    name = "ridge"

    def __init__(self, si, alpha=10.0):
        self.si, self.alpha = si, alpha
        self.YsT = si.Ys.T.astype(np.float64)  # n x m

    def fit(self, idx, Yc):
        X = self.YsT[idx]                     # k x m
        xb = X.mean(0)
        Xc = X - xb
        yb = Yc.mean(1, keepdims=True)
        K = Xc @ Xc.T + self.alpha * np.eye(len(idx))
        C = np.linalg.solve(K, (Yc - yb).T)   # k x T
        w = Xc.T @ C                          # m x T
        return (w, xb, yb[:, 0])

    def predict(self, st, items):
        w, xb, yb = st
        return ((self.YsT[items] - xb) @ w).T + yb[:, None]


class PredSrc:
    """Source-only predictor: item difficulty p_i (target independent) -> unbiased control variate with any design."""
    name = "src"

    def __init__(self, si):
        self.si = si

    def fit(self, idx, Yc):
        return Yc.shape[0]

    def predict(self, st, items):
        return np.broadcast_to(self.si.p[items][None, :], (st, len(items)))


# ------------------------------------------------------------------ estimators
def est_plain(Yc, w):
    return Yc @ w


def est_model(pred, st, n):
    """Pure model-based prediction: mean over all n items of the fitted model (coreset residuals ignored)."""
    allitems = np.arange(n)
    return pred.predict(st, allitems).mean(1)


def est_diff(pred, st, Yc, idx, w, n):
    """Difference (AIPW / PPI-type) estimator: mean_all(g) + HT-mean(y - g). Fit on the full coreset => approx. unbiased."""
    allitems = np.arange(n)
    gbar = pred.predict(st, allitems).mean(1)
    gc = pred.predict(st, idx)
    return gbar + ((Yc - gc) @ w)


def est_diff_and_mb(pred, st, Yc, idx, w, n):
    allitems = np.arange(n)
    G = pred.predict(st, allitems)
    gbar = G.mean(1)
    gc = G[:, idx]
    return gbar + ((Yc - gc) @ w), gbar


def est_reg(pred, st, Yc, idx, w, n):
    """Shrinkage member (PPI++-type): ybar_w + lam*(gbar - gbar_w), lam = clip(cov/var, 0, 1) estimated on the coreset."""
    allitems = np.arange(n)
    G = pred.predict(st, allitems)
    gbar = G.mean(1)
    gc = G[:, idx]
    wn = w / w.sum()
    ym = Yc @ wn
    gm = gc @ wn
    cov = ((Yc - ym[:, None]) * (gc - gm[:, None])) @ wn
    var = ((gc - gm[:, None]) ** 2) @ wn
    lam = np.clip(cov / (var + EPS), 0.0, 1.0)
    return (Yc @ w) + lam * (gbar - gc @ w), lam
