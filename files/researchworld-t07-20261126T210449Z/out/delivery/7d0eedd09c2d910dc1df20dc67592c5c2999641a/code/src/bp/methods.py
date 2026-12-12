"""Estimators of a new model's full-benchmark accuracy from n items.

All estimators take the same context (source matrix S, test matrix Yt) and the same item draws
(common random numbers) and return (est, se) with est, se of shape (t, D): t test models, D draws
of the item subset. `se` is the model-based standard error (np.nan when the method has none).
Test outcomes are used only on the selected items; selection and fitting use S and the n outcomes.
"""
import numpy as np
from sklearn.cluster import KMeans
from sklearn.isotonic import isotonic_regression

from . import irt as irtm


def draw_indices(N, n, D, rng):
    return np.argsort(rng.random((D, N)), axis=1)[:, :n]


class Ctx:
    """Everything derived from sources only (nothing from test models)."""

    def __init__(self, S, Yt, seed=0, front=0.2, irt_cfg=None, fam_src=None):
        self.S, self.Yt = S, Yt
        self.m, self.N = S.shape
        self.t = Yt.shape[0]
        self.seed = seed
        self.s_all = S.mean(0)
        acc = S.mean(1)
        top = np.argsort(acc)[-max(3, int(round(front * self.m))):]
        self.s_front = S[top].mean(0)
        self.fam_src = fam_src
        self.acc_src = acc
        self.irt_cfg = irt_cfg or dict(d=1, prec=0.05)
        self._cache = {}

    def cache(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def cov(self, name):
        """Source item covariate: s (all-source solve rate), sfXX (solve rate over the strongest XX% of sources;
        sf = sf20), sd (organisation-deduplicated solve rate: each organisation weighs 1/size, then average)."""
        if name == "s":
            return self.s_all
        if name == "sf":
            return self.s_front
        if name.startswith("sf"):
            q = int(name[2:]) / 100
            top = np.argsort(self.acc_src)[-max(3, int(round(q * self.m))):]
            return self.S[top].mean(0)
        if name == "sd":
            fam = np.asarray(self.fam_src)
            w = np.array([1.0 / (fam == f).sum() for f in fam])
            return (w[:, None] * self.S).sum(0) / w.sum()
        raise ValueError(name)

    # ---- source-derived item features ------------------------------------------------
    def feat(self, name):
        def make():
            if name == "s":
                F = self.s_all[:, None]
            elif name == "sf":
                F = np.stack([self.s_all, self.s_front], 1)
            elif name.startswith("s") and name not in ("s", "sf"):
                F = np.stack([self.s_all, self.cov(name)], 1) if name.startswith("sf") else self.cov(name)[:, None]
            elif name.startswith("pca"):
                r = int(name[3:])
                Sc = self.S - self.S.mean(0)
                _, sv, Vt = np.linalg.svd(Sc, full_matrices=False)
                F = Vt[:r].T * sv[:r]
            else:
                raise ValueError(name)
            F = (F - F.mean(0)) / (F.std(0) + 1e-8)
            return F.astype(np.float64)
        return self.cache(("feat", name), make)

    def strata(self, cov_name, K):
        """K equal-size strata of items ordered by a source covariate (ties broken by fixed jitter)."""
        def make():
            cov = self.cov(cov_name)
            jit = np.random.default_rng(self.seed + 1).random(self.N) * 1e-9
            order = np.argsort(cov + jit, kind="stable")
            lab = np.empty(self.N, dtype=np.int64)
            for k, part in enumerate(np.array_split(np.arange(self.N), K)):
                lab[order[part]] = k
            return lab
        return self.cache(("strata", cov_name, K), make)

    def irt(self):
        def make():
            return irtm.fit_irt(self.S, d=self.irt_cfg["d"], seed=self.seed)
        return self.cache(("irt", self.irt_cfg["d"]), make)


# ---------------------------------------------------------------------------------------
def rand_mean(ctx, idx):
    y = ctx.Yt[:, idx]  # (t,D,n)
    n = idx.shape[1]
    est = y.mean(-1)
    var = y.var(-1, ddof=1)
    se = np.sqrt((1 - n / ctx.N) * var / n)
    return est, se


def ppi_uncalibrated(ctx, idx):
    """Difference estimator with the raw source accuracy as predictor (lambda = 1)."""
    y = ctx.Yt[:, idx]
    s = ctx.s_all[idx]  # (D,n)
    n = idx.shape[1]
    r = y - s
    est = r.mean(-1) + ctx.s_all.mean()
    se = np.sqrt((1 - n / ctx.N) * r.var(-1, ddof=1) / n)
    return est, se


def regression(ctx, idx, feat="s", ridge=1e-3):
    """Regression (difference / PPI++ type) estimator with source-built item features:
    est = ybar_I + (phibar_N - phibar_I) . beta, beta by OLS on the n sampled items."""
    F = ctx.feat(feat)
    y = ctx.Yt[:, idx].astype(np.float64)  # (t,D,n)
    X = F[idx]  # (D,n,p)
    n, p = idx.shape[1], F.shape[1]
    xbar = X.mean(1)  # (D,p)
    Xc = X - xbar[:, None, :]
    ybar = y.mean(-1)  # (t,D)
    yc = y - ybar[..., None]
    G = np.einsum("dnp,dnq->dpq", Xc, Xc) + ridge * n * np.eye(p)
    rhs = np.einsum("dnp,tdn->dpt", Xc, yc)
    beta = np.linalg.solve(G, rhs)  # (D,p,t)
    est = ybar + np.einsum("dp,dpt->td", F.mean(0)[None, :] - xbar, beta)
    res = yc - np.einsum("dnp,dpt->tdn", Xc, beta)
    s2 = (res ** 2).sum(-1) / max(n - p - 1, 1)
    se = np.sqrt((1 - n / ctx.N) * s2 / n)
    return est, se


def _strat_est(ctx, ysel, lab_sel, K, iso, Nk):
    """ysel (t,D,n) outcomes, lab_sel (D,n) strata of the selected items. Stratified mean with
    population weights Nk/N; empty strata take the sample mean; optional isotonic smoothing of
    stratum means (increasing in stratum index = easier for sources) with weights = counts."""
    t, D, n = ysel.shape
    H = np.zeros((D, n, K))
    np.put_along_axis(H, lab_sel[..., None], 1.0, axis=2)
    cnt = H.sum(1)  # (D,K)
    tot = np.einsum("tdn,dnk->tdk", ysel, H)
    ybar = ysel.mean(-1, keepdims=True)
    mk = np.where(cnt[None] > 0, tot / np.maximum(cnt[None], 1), ybar)
    W = Nk / Nk.sum()
    est = (mk * W).sum(-1)
    # within-stratum variance estimate (strata with <2 items contribute 0 to variance: flagged by caller)
    sq = np.einsum("tdn,dnk->tdk", ysel ** 2, H)
    var_k = np.where(cnt[None] > 1, (sq - cnt[None] * mk ** 2) / np.maximum(cnt[None] - 1, 1), 0.0)
    se = np.sqrt((W ** 2 * (1 - cnt[None] / Nk) * var_k / np.maximum(cnt[None], 1)).sum(-1))
    if iso:
        est_iso = np.empty_like(est)
        for ti in range(t):
            for di in range(D):
                w = np.maximum(cnt[di], 1e-6)
                fit = isotonic_regression(mk[ti, di], sample_weight=w, increasing=True)
                est_iso[ti, di] = (fit * W).sum()
        est = est_iso
    return est, se


def post_stratified(ctx, idx, cov="s", iso=False, K=None):
    n = idx.shape[1]
    K = K or max(2, n // 5)
    lab = ctx.strata(cov, K)
    Nk = np.bincount(lab, minlength=K).astype(float)
    return _strat_est(ctx, ctx.Yt[:, idx], lab[idx], K, iso, Nk)


def pre_stratified_idx(ctx, n, D, rng, cov="s", K=None):
    """Proportional-allocation stratified design: n/K items per stratum, SRS within stratum."""
    K = K or max(2, n // 5)
    lab = ctx.strata(cov, K)
    nk = np.full(K, n // K)
    nk[: n - nk.sum()] += 1  # only if n not divisible by K (not used in the pre-specified grid)
    key = lab[None, :] + rng.random((D, ctx.N)) * 0.999
    order = np.argsort(key, axis=1)  # grouped by stratum, random within
    Nk = np.bincount(lab, minlength=K)
    starts = np.concatenate([[0], np.cumsum(Nk)[:-1]])
    picks = np.concatenate([starts[k] + np.arange(nk[k]) for k in range(K)])
    return order[:, picks]


def neyman_alloc(ctx, n, cov="s", K=None):
    """Neyman-type allocation fitted on the sources only: n_k proportional to N_k sqrt(p_k (1 - p_k)), p_k = mean source covariate (source solve rate) of stratum k, at least one
    item per stratum (n >= K), at most N_k; rounded by largest remainders to sum to n. Deterministic given the sources (no test-model information)."""
    K = K or max(2, n // 5)
    lab = ctx.strata(cov, K)
    Nk = np.bincount(lab, minlength=K).astype(float)
    p = np.clip(np.array([ctx.cov(cov)[lab == k].mean() for k in range(K)]), 0.02, 0.98)
    w = Nk * np.sqrt(p * (1 - p))
    tgt = np.minimum(np.maximum(w / w.sum() * n, 1.0), Nk)
    for _ in range(50):  # rescale the unconstrained strata until the total is n
        fixed = (tgt <= 1.0 + 1e-12) | (tgt >= Nk - 1e-12)
        free = ~fixed
        if not free.any():
            break
        scale = (n - tgt[fixed].sum()) / tgt[free].sum()
        new = np.minimum(np.maximum(tgt[free] * scale, 1.0), Nk[free])
        if np.allclose(new, tgt[free]):
            break
        tgt[free] = new
    nk = np.floor(tgt).astype(int)
    rem = n - nk.sum()
    frac = tgt - nk
    frac[nk >= Nk] = -1
    for k in np.argsort(-frac)[:max(rem, 0)]:
        nk[k] += 1
    return nk


def neyman_idx(ctx, n, D, rng, cov="s", K=None):
    """Stratified design with the Neyman-type allocation of neyman_alloc: n_k items per stratum, simple random sampling within stratum."""
    K = K or max(2, n // 5)
    lab = ctx.strata(cov, K)
    nk = neyman_alloc(ctx, n, cov, K)
    key = lab[None, :] + rng.random((D, ctx.N)) * 0.999
    order = np.argsort(key, axis=1)
    Nk = np.bincount(lab, minlength=K)
    starts = np.concatenate([[0], np.cumsum(Nk)[:-1]])
    picks = np.concatenate([starts[k] + np.arange(nk[k]) for k in range(K)])
    return order[:, picks]


def neyman_stratified(ctx, idx, cov="s", iso=False, K=None):
    """Estimator of a design with unequal allocation: stratified mean with population weights N_k/N (the same code as the post-stratified estimator)."""
    return post_stratified(ctx, idx, cov, iso=iso, K=K)


def pre_stratified(ctx, idx, cov="s", iso=False, K=None):
    n = idx.shape[1]
    K = K or max(2, n // 5)
    lab = ctx.strata(cov, K)
    Nk = np.bincount(lab, minlength=K).astype(float)
    return _strat_est(ctx, ctx.Yt[:, idx], lab[idx], K, iso, Nk)


# ---- anchors ------------------------------------------------------------------------------
def anchor_idx(ctx, n):
    """Anchor points: k-means on items' source response vectors; anchor = item nearest to each
    centroid; weight = cluster size / N. Deterministic given sources."""
    def make():
        X = ctx.S.T.astype(np.float32)  # (N, m)
        km = KMeans(n_clusters=n, n_init=1, random_state=ctx.seed, max_iter=100).fit(X)
        anchors = np.empty(n, dtype=np.int64)
        for c in range(n):
            mem = np.where(km.labels_ == c)[0]
            if len(mem) == 0:
                anchors[c] = np.random.default_rng(ctx.seed + c).integers(ctx.N)
                continue
            dd = ((X[mem] - km.cluster_centers_[c]) ** 2).sum(1)
            anchors[c] = mem[np.argmin(dd)]
        w = np.bincount(km.labels_, minlength=n) / ctx.N
        return anchors, w
    return ctx.cache(("anchor", n), make)


def anchor_est(ctx, n, D):
    a, w = anchor_idx(ctx, n)
    est = (ctx.Yt[:, a] * w).sum(1)  # (t,)
    # items with zero-weight clusters (empty clusters) were re-drawn: weights then sum <1; renormalise
    est = est / w.sum()
    return np.repeat(est[:, None], D, 1), np.full((ctx.t, D), np.nan)


# ---- IRT based ------------------------------------------------------------------------------
def irt_random(ctx, idx, aipw=False):
    A, b = ctx.irt()
    y = ctx.Yt[:, idx]
    th = irtm.map_ability(A, b, idx, y, prec=ctx.irt_cfg["prec"])
    g_mean = irtm.predict_all(A, b, th)  # (t,D)
    if not aipw:
        return g_mean, np.full_like(g_mean, np.nan)
    gI = irtm.item_probs(A, b, th, idx)
    r = y - gI
    n = idx.shape[1]
    est = g_mean + r.mean(-1)
    se = np.sqrt((1 - n / ctx.N) * r.var(-1, ddof=1) / n)
    return est, se


def tiny(ctx, n, D, lam=0.5):
    """Anchors + IRT (tinyBenchmarks-style): ability from the anchors' outcomes, estimate =
    lam * weighted anchor mean + (1-lam) * IRT-predicted mean (fixed lam, chosen a priori)."""
    a, w = anchor_idx(ctx, n)
    A, b = ctx.irt()
    idx = np.repeat(a[None, :], 1, 0)
    y = ctx.Yt[:, idx]  # (t,1,n)
    th = irtm.map_ability(A, b, idx, y, prec=ctx.irt_cfg["prec"])
    g = irtm.predict_all(A, b, th)[:, 0]
    wa = (ctx.Yt[:, a] * w).sum(1) / w.sum()
    est = lam * wa + (1 - lam) * g
    return np.repeat(est[:, None], D, 1), np.full((ctx.t, D), np.nan)
