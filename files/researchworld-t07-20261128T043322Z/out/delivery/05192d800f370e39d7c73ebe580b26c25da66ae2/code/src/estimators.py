"""Source preparation (`Src`) and estimators of the full-benchmark accuracy from a target's answers on n items.

All estimators return theta_hat [T] for T target models given y = Yt[:, I]. Names:
  ht, mean, hajek          survey estimators (mean = unweighted subset mean)
  diff_src                 difference/GREG estimator, f = source item mean (no target data in f; design-unbiased)
  diff_rasch, diff_lr      difference estimator, f = Rasch / low-rank item model with ability fitted on the SAME sample
  dsplit_rasch, dsplit_lr  same with sample splitting: f fitted on half of I, residual term on the other half (approximately unbiased: bias ~ (|A|/N)(r_out-r_in), measured)
  oracle_lr, oracle_nn     difference estimator with TARGET-INFORMED f (unattainable bounds, never a method)
  pred_rasch, pred_lr      model prediction only: mean over all N items of f (biased, no residual term)
  pirt_rasch, pirt_lr      p-IRT-style: (n/N) ybar_I + (1-n/N) mean_{j not in I} f_j  (observed-fill; biased)
  gpirt_lr                 lam * ht + (1-lam) * pirt_lr, lam = b^2/(b^2+v) from source pseudo-targets (biased shrinkage)
  poststrat                post-stratification on source-mean difficulty (bins of equal size)
  reg_src                  regression (GREG) estimator on f = source mean, slope fitted on the sample
  ridge, knn, assessor     predictors learned from the sources' answers on the same n items
  pair_fix                 difference estimator with f = ONE source model's answer column m0, m0 fixed from the sources and the regime before any draw
                           (frontier: top-scoring source; iid / family: source medoid); design-unbiased (exact)
  pair_nn                  same with m0 = the source nearest (Hamming on the n sampled items) to the target; same-sample, approximately unbiased
"""
import numpy as np
from .lowrank import LowRank, sigmoid, logit


class Src:
    """Everything fitted once per source set (sources only)."""

    def __init__(self, S, d=2, lam=0.05, steps=300, seed=0, with_lr=True, inner="iid", src_fams=None):
        self.S = S.astype(np.float64)
        self.M, self.N = S.shape
        self.p = np.clip(self.S.mean(0), 1e-3, 1 - 1e-3)
        self.acc = self.S.mean(1)
        self.rasch = LowRank(0, lam, steps, seed=seed).fit(S)
        self.lr = LowRank(d, lam, steps, seed=seed).fit(S) if with_lr else self.rasch
        self.s = self.lr.resid_sd(self.S)
        self.info = self.lr.item_info()
        # item embedding for clustering: PCA-20 of the standardised item response columns
        X = self.S.T - self.S.T.mean(1, keepdims=True)
        U, sv, _ = np.linalg.svd(X, full_matrices=False) if self.M < 600 else np.linalg.svd(X, full_matrices=False)
        k = min(20, U.shape[1])
        self.Z = U[:, :k] * sv[:k]
        self.d = d
        self.folds = self.make_folds(inner, src_fams, seed)
        self.m0 = None

    def set_regime(self, regime):
        """Fix the single source column used by `pair_fix` from sources and regime only."""
        if regime == "frontier":
            self.m0 = int(np.argmax(self.acc))
        else:  # medoid under Hamming distance: argmin_i sum_j d(i,j) = argmin_i (M r_i - 2 S_i . sum_j S_j)
            c = self.S.sum(0)
            self.m0 = int(np.argmin(self.M * self.S.sum(1) - 2 * self.S @ c))

    # ----- learned-from-sources predictors on a fixed subset -----
    def make_folds(self, inner, src_fams, seed=0):
        """Inner validation folds over SOURCE models, of the same type as the outer shift ('matched') or iid.
        inner: 'iid' | 'frontier' | 'family'."""
        rng = np.random.default_rng(seed)
        M = self.M
        if inner == "frontier":
            order = np.argsort(self.acc)
            nv = max(2, int(round(0.2 * M)))
            return [(order[:-nv], order[-nv:])]
        if inner == "family" and src_fams is not None:
            fa = np.array(src_fams)
            fl = [f for f, c in zip(*np.unique(fa, return_counts=True)) if c >= 5]
            fl = sorted(fl, key=lambda f: -(fa == f).sum())[:5]
            if fl:
                return [(np.where(fa != f)[0], np.where(fa == f)[0]) for f in fl]
        perm = rng.permutation(M)
        parts = np.array_split(perm, 10)
        return [(np.concatenate([parts[j] for j in range(10) if j != i]), parts[i]) for i in range(10)]

    def ridge_fit(self, I, grid=(0.1, 1, 10, 100, 1000)):
        """Ridge regression of source full accuracy on source answers on I; alpha by validation on the inner folds."""
        X = self.S[:, I]
        y = self.acc
        err = np.zeros(len(grid))
        for tr, va in self.folds:
            xm = X[tr].mean(0)
            Xc = X[tr] - xm
            ym = y[tr].mean()
            lam_, Q = np.linalg.eigh(Xc @ Xc.T)
            lam_ = np.maximum(lam_, 0)
            Qr = Q.T @ (y[tr] - ym)
            Kva = (X[va] - xm) @ Xc.T
            for gi, a in enumerate(grid):
                pred = Kva @ (Q @ (Qr / (lam_ + a))) + ym
                err[gi] += ((pred - y[va]) ** 2).sum()
        a = grid[int(np.argmin(err))]
        xm = X.mean(0)
        Xc = X - xm
        ym = y.mean()
        w = Xc.T @ np.linalg.solve(Xc @ Xc.T + a * np.eye(self.M), y - ym)
        return xm, w, ym

    def knn_fit(self, I, ks=(1, 3, 5, 10, 20)):
        X = self.S[:, I]
        sq = (X ** 2).sum(1)
        err = np.zeros(len(ks))
        for tr, va in self.folds:
            D = (sq[va][:, None] + sq[tr][None] - 2 * X[va] @ X[tr].T) / len(I)
            order = np.argsort(D, 1)
            for ki, k in enumerate(ks):
                kk = min(k, len(tr))
                err[ki] += ((self.acc[tr][order[:, :kk]].mean(1) - self.acc[va]) ** 2).sum()
        return ks[int(np.argmin(err))]


def _fit_pred(model, I, y):
    W = model.fit_targets(I, y)
    return model.predict_all(W)


def _assessor_feat(src, k=16):
    """item features = top-k source-response principal components (precomputed in Src.Z, 20 dims)."""
    return src.Z[:, :k]


def estimate(src, tgt, I, pi, kind, rng, wts=None):
    """tgt: dict with Yt [T,N], F_orc_lr [T,N], F_orc_nn [T,N]. pi: inclusion probs of ALL items (None if deterministic).
    Returns dict name -> theta_hat [T]; also dict 'ci_<name>' half-width (95%) for some design-based ones."""
    Yt, N = tgt["Yt"], src.N
    n = len(I)
    y = Yt[:, I]
    out = {}
    ci = {}
    out["mean"] = y.mean(1)
    if pi is not None:
        w = 1.0 / pi[I]
        out["ht"] = (y * w).sum(1) / N
        out["hajek"] = (y * w).sum(1) / w.sum()
    else:
        out["ht"] = out["mean"]

    def diff(F, w=w if pi is not None else None, Iuse=I, yuse=y):
        return F.mean(1, dtype=np.float64) + ((yuse - F[:, Iuse]) * w).sum(1) / N

    def var_hajek(e, pi_I):
        """Brewer/Hajek high-entropy approximation of Var(HT of e) for fixed-size design; e [T, n]."""
        c = (1 - pi_I) * n / (n - 1)
        z = e / pi_I
        zb = (c * z).sum(1, keepdims=True) / c.sum()
        return (c * (z - zb) ** 2).sum(1) / N ** 2

    def add_ci(name, theta, e):
        if kind == "strat":
            v = np.zeros(e.shape[0])
            pos = 0
            # stratified HT: 2 units per stratum, stratum sizes N_h = 2/pi
            Nh = 2.0 / pi[I].reshape(-1, 2)[:, 0]
            e2 = e.reshape(e.shape[0], -1, 2)
            s2 = ((e2[:, :, 0] - e2[:, :, 1]) ** 2) / 2
            v = ((Nh / N) ** 2 * (1 - 2 / Nh) * s2 / 2).sum(1)
        elif kind in ("srs", "neyman", "info"):
            v = var_hajek(e, pi[I])
        else:
            return
        ci[name] = 1.96 * np.sqrt(np.maximum(v, 0))

    Fits = {}
    mask = np.ones(N, bool)
    mask[I] = False
    for nm, m in (("rasch", src.rasch), ("lr", src.lr)):
        F = _fit_pred(m, I, y)
        Fits[nm] = F
        out["pred_" + nm] = F.mean(1, dtype=np.float64)
        out["pirt_" + nm] = (n / N) * y.mean(1) + F[:, mask].sum(1, dtype=np.float64) / N
    if wts is not None:
        out["anchor_w"] = (y * wts[None, :]).sum(1)
    if pi is not None and kind != "anchor":
        add_ci("ht", out["ht"], y)
    if pi is not None:
        # difference estimator with source-mean f (no target data in f)
        Fs = np.broadcast_to(src.p, (Yt.shape[0], N))
        out["diff_src"] = diff(Fs)
        if src.m0 is not None:
            # one source column as f: exact (m0 fixed before the draw) and same-sample nearest source
            Fm = np.broadcast_to(src.S[src.m0], (Yt.shape[0], N))
            out["pair_fix"] = diff(Fm)
            X = src.S[:, I]
            D = ((y ** 2).sum(1)[:, None] + (X ** 2).sum(1)[None] - 2 * y @ X.T)
            out["pair_nn"] = diff(src.S[np.argmin(D, 1)])
        if kind != "anchor":
            add_ci("diff_src", out["diff_src"], y - src.p[I])
        # Rasch / low-rank, same sample
        for nm in ("rasch", "lr"):
            F = Fits[nm]
            out["diff_" + nm] = diff(F)
            if kind != "anchor":
                add_ci("diff_" + nm, out["diff_" + nm], y - F[:, I])
        # sample-split variants (approximately unbiased, not exact; see PRESPEC correction)
        perm = rng.permutation(n)
        n2 = n // 2
        I1, I2 = I[perm[n2:]], I[perm[:n2]]
        w2 = 1.0 / (pi[I2] * n2 / n)
        for nm, m in (("rasch", src.rasch), ("lr", src.lr)):
            F = _fit_pred(m, I1, Yt[:, I1])
            out["dsplit_" + nm] = diff(F, w=w2, Iuse=I2, yuse=Yt[:, I2])
        # oracle f (target-informed) with the full design weights
        out["oracle_lr"] = diff(tgt["F_orc_lr"])
        out["oracle_nn"] = diff(tgt["F_orc_nn"])
        # gp-IRT-style shrinkage: lambda from source pseudo-targets (sources answer I only)
        Ysrc_I = src.S[:, I]
        Fsrc = _fit_pred(src.lr, I, Ysrc_I)
        mask = np.ones(N, bool)
        mask[I] = False
        pirt_src = (n / N) * Ysrc_I.mean(1) + Fsrc[:, mask].sum(1, dtype=np.float64) / N
        b2 = np.mean((pirt_src - src.acc) ** 2)
        pbar = src.acc.mean()
        v = pbar * (1 - pbar) / n * (1 - n / N)
        lam = b2 / (b2 + v)
        out["gpirt_lr"] = lam * out["ht"] + (1 - lam) * out["pirt_lr"]
        ci["lam_gp"] = lam
    if kind == "srs":
        # post-stratification on source-mean difficulty and regression estimator
        nb = max(2, min(10, n // 5))
        order = np.argsort(src.p)
        bins = np.array_split(order, nb)
        lab = np.zeros(N, int)
        for k, b in enumerate(bins):
            lab[b] = k
        W = np.array([len(b) for b in bins]) / N
        yl = lab[I]
        th = np.zeros(y.shape[0])
        for k in range(nb):
            sel = yl == k
            if sel.sum() == 0:
                th += W[k] * y.mean(1)
            else:
                th += W[k] * y[:, sel].mean(1)
        out["poststrat"] = th
        x = src.p[I]
        xc = x - x.mean()
        beta = ((y - y.mean(1, keepdims=True)) * xc).sum(1) / max((xc ** 2).sum(), 1e-9)
        out["reg_src"] = y.mean(1) + beta * (src.p.mean() - x.mean())
    # predictors learned from the sources' answers on the same n items
    xm, wr, ym = src.ridge_fit(I)
    out["ridge"] = np.clip((y - xm) @ wr + ym, 0, 1)
    k = src.knn_fit(I)
    X = src.S[:, I]
    D = ((y ** 2).sum(1)[:, None] + (X ** 2).sum(1)[None] - 2 * y @ X.T) / n
    nn = np.argsort(D, 1)[:, :k]
    out["knn"] = src.acc[nn].mean(1)
    # assessor with source-profile item features (PCA-16): logistic ridge on the target's n items, predict the rest
    Zf = _assessor_feat(src)
    Xa = np.concatenate([np.ones((n, 1)), Zf[I] / (Zf.std(0) + 1e-9)], 1)
    Xall = np.concatenate([np.ones((N, 1)), Zf / (Zf.std(0) + 1e-9)], 1)
    R = np.eye(Xa.shape[1]) * 1.0
    R[0, 0] = 1e-3
    XXa = (Xa[:, :, None] * Xa[:, None, :]).reshape(n, -1)
    W = np.zeros((y.shape[0], Xa.shape[1]))
    W[:, 0] = logit(np.clip(y.mean(1), 0.05, 0.95))
    for _ in range(12):
        P = sigmoid(W @ Xa.T)
        G = (y - P) @ Xa - W @ R
        V = P * (1 - P)
        H = (V @ XXa).reshape(Xa.shape[1] and y.shape[0], Xa.shape[1], Xa.shape[1]) + R
        W = W + np.linalg.solve(H, G[:, :, None])[:, :, 0]
    Fa = sigmoid(W @ Xall.T)
    mask = np.ones(N, bool)
    mask[I] = False
    out["assessor"] = (n / N) * y.mean(1) + Fa[:, mask].sum(1) / N
    return out, ci


def target_cache(src, Yt, d=2):
    """Per-target quantities fixed by the target's full answers (used only for oracle bounds and diagnostics)."""
    Yt = Yt.astype(np.float64)
    T, N = Yt.shape
    allI = np.arange(N)
    W = src.lr.fit_targets(allI, Yt, ridge=2.0)
    F_lr = src.lr.predict_all(W)
    # nearest source (by Hamming distance on all items): its row as f
    Ysrc = src.S
    D = (Yt @ (1 - Ysrc).T + (1 - Yt) @ Ysrc.T) / N  # Hamming rate [T, Ms]
    nn = D.argmin(1)
    return dict(Yt=Yt, F_orc_lr=F_lr, F_orc_nn=Ysrc[nn], theta=Yt.mean(1), nn_dist=D.min(1),
                gap=np.abs(Yt.mean(1)[:, None] - src.acc[None, :]).min(1))
