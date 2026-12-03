"""Selection rules x estimators.  Every method function has the form

    f(ctx, Xte, k, hp, rng, R) -> {variant: preds (R, T)}   (rng: list of R per-draw Generators, shared across methods)

Xte (T, N) is the *full* 0/1 matrix of the models to predict; a method may read it ONLY at the columns it
selected (`Xte[:, idx]`); the truth never enters.  ctx holds the source matrix (and caches fitted only on it).
The per-draw subset is shared by all T models (needed for rank metrics).
"""
import numpy as np
import torch
from sklearn.cluster import KMeans
from sklearn.isotonic import IsotonicRegression
from . import irt


class Ctx:
    """Everything that is a function of the source matrix alone."""

    def __init__(self, Xtr, fam, seed=0, epochs=25):
        self.X = Xtr.astype(np.float64)
        self.fam = fam
        self.S, self.N = Xtr.shape
        self.seed = seed
        self.epochs = epochs
        self.p = self.X.mean(0)                 # item mean over sources
        self.acc = self.X.mean(1)                # source full scores
        self._irt = {}
        self._cache = {}

    def irt(self, D):
        if D not in self._irt:
            self._irt[D] = irt.fit_irt_newton(self.X, D, seed=self.seed, iters=self.epochs)
        return self._irt[D]

    def memo(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]


def _clip01(x):
    return np.clip(x, 0.0, 1.0)


# ----------------------------------------------------------------- selectors (return idx, pi)
def sel_srs(N, k, rng):
    idx = rng.choice(N, size=k, replace=False)
    return idx, np.full(k, k / N)


def sel_strat_equal(ctx, k, rng):
    """Equal allocation over H strata of equal size by source item mean; weights N_h/n_h applied via pi."""
    H = int(max(2, min(5, k // 5)))
    order = np.argsort(ctx.p + 1e-9 * np.random.default_rng(ctx.seed).standard_normal(ctx.N), kind="stable")
    strata = np.array_split(order, H)
    nh = np.full(H, k // H)
    nh[: k - nh.sum()] += 1
    idx, pi = [], []
    for h in range(H):
        take = rng.choice(strata[h], size=nh[h], replace=False)
        idx.append(take)
        pi.append(np.full(nh[h], nh[h] / len(strata[h])))
    return np.concatenate(idx), np.concatenate(pi)


def sade_design(ctx, k, alpha, c=0.5, shrink_m=20.0):
    """Source-stratified, variance-aware inclusion probabilities (sources only).
    p_i shrunk toward benchmark mean (few-source safeguard), pi ~ (1-alpha) sqrt(p(1-p)) + alpha uniform,
    floor c*k/N, cap 1, sum k; H strata by source item mean with whole-stratum sizes rounded."""
    S, N = ctx.S, ctx.N
    mu = ctx.p.mean()
    pt = (S * ctx.p + shrink_m * mu) / (S + shrink_m)
    s = np.sqrt(pt * (1 - pt)) + 1e-6
    q = (1 - alpha) * s / s.sum() + alpha / N
    pi = q * k
    floor = c * k / N
    for _ in range(50):
        pi = np.maximum(pi, floor)
        pi = np.minimum(pi, 1.0)
        free = (pi > floor) & (pi < 1.0)
        tot = pi.sum()
        if abs(tot - k) < 1e-9 or not free.any():
            break
        pi[free] *= 1 + (k - tot) / pi[free].sum()
    H = int(max(2, min(5, k // 5)))
    order = np.argsort(ctx.p + 1e-9 * np.random.default_rng(ctx.seed).standard_normal(N), kind="stable")
    strata = np.array_split(order, H)
    mass = np.array([pi[st].sum() for st in strata])
    nh = np.floor(mass).astype(int)
    rem = k - nh.sum()
    nh[np.argsort(-(mass - nh), kind="stable")[:rem]] += 1
    nh = np.minimum(nh, [len(st) for st in strata])
    pis = np.empty(N)
    for h, st in enumerate(strata):
        pis[st] = np.minimum(pi[st] * nh[h] / pi[st].sum(), 1.0)
    return strata, nh, pis


def sel_sade(ctx, k, alpha, rng, design=None):
    strata, nh, pis = design if design is not None else sade_design(ctx, k, alpha)
    idx = []
    for h, st in enumerate(strata):
        if nh[h] == 0:
            continue
        perm = rng.permutation(st)
        c = np.cumsum(pis[perm])
        u = rng.random()
        pick = np.floor(c - u + 1e-12) - np.floor(np.concatenate([[0.0], c[:-1]]) - u + 1e-12)
        take = perm[pick > 0.5]
        idx.append(take)
    idx = np.concatenate(idx)
    return idx, pis[idx]


# ----------------------------------------------------------------- helpers for IRT estimators
def _theta(Y, A, b, idx, lam=1.0):
    return irt.ability_map(Y, A[idx], b[idx], lam=lam)


def _mean_prob_all(th, A, b):
    z = torch.as_tensor(th, dtype=torch.float32) @ torch.as_tensor(A, dtype=torch.float32).T + torch.as_tensor(b, dtype=torch.float32)
    return torch.sigmoid(z).mean(1).double().numpy()


def _prob_at(th, A, b, idx):
    z = th @ A[idx].T + b[idx]
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


WGRID = (0.0, 0.25, 0.5, 0.75, 1.0)


def _diff_est(ctx, Xte, k, hp, rng, R, selector):
    """Difference estimator: mean_i m_i + w * (1/N) sum_{s}(y-m)/pi, m from item model (D) fitted on sources,
    ability fitted by MAP on the k answers.  Returns variants over w."""
    D = hp["D"]
    A, b, _ = ctx.irt(D)
    N = ctx.N
    out = {w: np.empty((R, Xte.shape[0])) for w in WGRID}
    out.update({("var", w): np.empty((R, Xte.shape[0])) for w in WGRID})
    for r in range(R):
        idx, pi = selector(rng[r])
        Y = Xte[:, idx].astype(np.float64)
        th = _theta(Y, A, b, idx)
        mbar = _mean_prob_all(th, A, b)
        resid = (Y - _prob_at(th, A, b, idx))
        res = (resid / pi).sum(1) / N
        # plug-in variance of w*(1/N) sum (y-m)/pi : Poisson/SRS style, fpc via (1-pi)
        v1 = ((1 - pi) * (resid / pi) ** 2).sum(1) / N ** 2
        for w in WGRID:
            out[w][r] = _clip01(mbar + w * res)
            out[("var", w)][r] = w ** 2 * v1
    return out


def m_sade(ctx, Xte, k, hp, rng, R):
    alpha = hp["alpha"]
    design = ctx.memo(("sadedesign", k, alpha), lambda: sade_design(ctx, k, alpha))
    return _diff_est(ctx, Xte, k, hp, rng, R, lambda g: sel_sade(ctx, k, alpha, g, design))


def m_srs_diff(ctx, Xte, k, hp, rng, R):
    return _diff_est(ctx, Xte, k, hp, rng, R, lambda g: sel_srs(ctx.N, k, g))


def m_sade_sel_ht(ctx, Xte, k, hp, rng, R):
    """selection alone: SADE design + (a) plain sample mean (b) Horvitz-Thompson mean."""
    alpha = hp["alpha"]
    design = ctx.memo(("sadedesign", k, alpha), lambda: sade_design(ctx, k, alpha))
    o1, o2 = np.empty((R, Xte.shape[0])), np.empty((R, Xte.shape[0]))
    for r in range(R):
        idx, pi = sel_sade(ctx, k, alpha, rng[r], design)
        Y = Xte[:, idx].astype(np.float64)
        o1[r] = Y.mean(1)
        o2[r] = _clip01((Y / pi).sum(1) / ctx.N)
    return {"sample_mean": o1, "ht_mean": o2}


# ----------------------------------------------------------------- simple baselines
def m_srs_mean(ctx, Xte, k, hp, rng, R):
    out = np.empty((R, Xte.shape[0]))
    var = np.empty((R, Xte.shape[0]))
    for r in range(R):
        idx, _ = sel_srs(ctx.N, k, rng[r])
        Y = Xte[:, idx]
        out[r] = Y.mean(1)
        var[r] = (1 - k / ctx.N) * Y.var(1, ddof=1) / k
    return {None: out, ("var", None): var}


def m_strat_mean(ctx, Xte, k, hp, rng, R):
    out = np.empty((R, Xte.shape[0]))
    for r in range(R):
        idx, pi = sel_strat_equal(ctx, k, rng[r])
        out[r] = (Xte[:, idx] / pi).sum(1) / ctx.N
    return {None: out}


def m_srs_cal(ctx, Xte, k, hp, rng, R):
    """SRS + monotone (isotonic) / linear calibration learned on sources from the same subset."""
    oi, ol = np.empty((R, Xte.shape[0])), np.empty((R, Xte.shape[0]))
    for r in range(R):
        idx, _ = sel_srs(ctx.N, k, rng[r])
        ssrc = ctx.X[:, idx].mean(1)
        ste = Xte[:, idx].mean(1)
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(ssrc, ctx.acc)
        oi[r] = iso.predict(ste)
        if np.ptp(ssrc) > 1e-9:
            sl, ic = np.polyfit(ssrc, ctx.acc, 1)
        else:
            sl, ic = 0.0, ctx.acc.mean()
        ol[r] = _clip01(sl * ste + ic)
    return {"iso": oi, "lin": ol}


def m_src_mean(ctx, Xte, k, hp, rng, R):
    return {None: np.full((1, Xte.shape[0]), ctx.acc.mean())}


def m_knn(ctx, Xte, k, hp, rng, R):
    K = min(hp["K"], ctx.S)
    op, oa = np.empty((R, Xte.shape[0])), np.empty((R, Xte.shape[0]))
    for r in range(R):
        idx, _ = sel_srs(ctx.N, k, rng[r])
        Ys = ctx.X[:, idx]
        Y = Xte[:, idx].astype(np.float64)
        d = (Y[:, None, :] != Ys[None, :, :]).sum(2) + 1e-6 * rng[r].random((Y.shape[0], ctx.S))
        nb = np.argsort(d, axis=1)[:, :K]
        op[r] = ctx.acc[nb].mean(1)
        sm = Ys.mean(1)
        oa[r] = _clip01(Y.mean(1) + (ctx.acc[nb] - sm[nb]).mean(1))
    return {"plain": op, "adj": oa}


def _omp_select(ctx, k):
    X = ctx.X
    Xc = X - X.mean(0)
    sd = np.sqrt((Xc ** 2).mean(0)) + 1e-9
    Z = Xc / sd
    y = ctx.acc - ctx.acc.mean()
    sel, r = [], y.copy()
    avail = np.ones(ctx.N, bool)
    for _ in range(k):
        sc = np.abs(Z.T @ r)
        sc[~avail] = -1
        j = int(np.argmax(sc))
        sel.append(j)
        avail[j] = False
        Zs = Z[:, sel]
        coef, *_ = np.linalg.lstsq(Zs, y, rcond=None)
        r = y - Zs @ coef
    return np.array(sel)


def m_bestk(ctx, Xte, k, hp, rng, R):
    """best-k items from sources (OMP on the standardised source matrix, validated by the ridge grid) + ridge map."""
    lam = hp["lam"]
    idx = ctx.memo(("omp", k), lambda: _omp_select(ctx, k))
    Xs = ctx.X[:, idx]
    mu = Xs.mean(0)
    Xc = Xs - mu
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(k), Xc.T @ (ctx.acc - ctx.acc.mean()))
    pred = _clip01(ctx.acc.mean() + (Xte[:, idx] - mu) @ w)
    return {None: pred[None, :]}


# ----------------------------------------------------------------- anchors (AP) and tinyBenchmarks
def _kmeans_anchors(E, k, seed):
    km = KMeans(n_clusters=k, n_init=1, max_iter=60, random_state=seed).fit(E)
    d = ((E[:, None, :] - km.cluster_centers_[None]) ** 2).sum(2) if E.shape[0] * k < 2e6 else None
    if d is None:
        anchors = np.empty(k, int)
        for c in range(k):
            mem = np.where(km.labels_ == c)[0]
            if len(mem) == 0:
                anchors[c] = -1
                continue
            dd = ((E[mem] - km.cluster_centers_[c]) ** 2).sum(1)
            anchors[c] = mem[np.argmin(dd)]
    else:
        anchors = np.empty(k, int)
        for c in range(k):
            mem = np.where(km.labels_ == c)[0]
            anchors[c] = mem[np.argmin(d[mem, c])] if len(mem) else -1
    sizes = np.bincount(km.labels_, minlength=k)
    ok = anchors >= 0
    return anchors[ok], sizes[ok] / sizes[ok].sum()


def _ap_design(ctx, k):
    Z = (ctx.X - ctx.X.mean(0)).T
    nz = np.linalg.norm(Z, axis=1, keepdims=True)
    Z = Z / np.maximum(nz, 1e-12)
    return _kmeans_anchors(Z, k, ctx.seed)


def m_ap(ctx, Xte, k, hp, rng, R):
    anchors, w = ctx.memo(("ap", k), lambda: _ap_design(ctx, k))
    return {None: (Xte[:, anchors] @ w)[None, :]}


def _tiny_design(ctx, k, D):
    A, b, _ = ctx.irt(D)
    E = np.hstack([A, b[:, None]])
    return _kmeans_anchors(E, k, ctx.seed)


def m_tiny(ctx, Xte, k, hp, rng, R):
    """tinyBenchmarks-style: anchors = kmeans on IRT item embedding (a,b); ability MAP from anchors.
    variants: 'pirt' (lambda=k/N rule), and lam in grid: lam*anchor-weighted mean + (1-lam)*IRT mean (tuned)."""
    D = hp["D"]
    A, b, _ = ctx.irt(D)
    anchors, wts = ctx.memo(("tiny", k, D), lambda: _tiny_design(ctx, k, D))
    kk = len(anchors)
    Y = Xte[:, anchors].astype(np.float64)
    th = _theta(Y, A, b, anchors)
    mall = _mean_prob_all(th, A, b)
    sall = _prob_at(th, A, b, anchors).sum(1)
    N = ctx.N
    irt_unseen = (mall * N - sall) / (N - kk)
    lam = kk / N
    out = {"pirt": _clip01(lam * Y.mean(1) + (1 - lam) * irt_unseen)[None, :]}
    wm = Y @ wts
    for l in (0.0, 0.25, 0.5, 0.75, 1.0):
        out[("lam", l)] = _clip01(l * wm + (1 - l) * mall)[None, :]
    # gp-IRT rule: lambda = b^2/(v+b^2) from a held-out 20% of sources (nested fit), as in the published recipe
    lam_gp = ctx.memo(("gplam", k, D), lambda: _gp_lambda(ctx, k, D))
    out["gp"] = _clip01(lam_gp * wm + (1 - lam_gp) * out["pirt"][0])[None, :]
    return out


def _gp_lambda(ctx, k, D):
    S = ctx.S
    fams = np.unique(ctx.fam)
    rng = np.random.default_rng(ctx.seed + 17)
    vf = set(rng.choice(fams, size=max(1, int(round(0.2 * len(fams)))), replace=False))
    val = np.array([f in vf for f in ctx.fam])
    if val.sum() < 1 or (~val).sum() < 3:
        return 0.5
    Atr, btr, _ = irt.fit_irt_newton(ctx.X[~val], D, seed=ctx.seed, iters=ctx.epochs)
    seen = np.arange(0, ctx.N, 2)
    uns = np.arange(1, ctx.N, 2)
    Yv = ctx.X[val][:, seen]
    th = irt.ability_map(Yv, Atr[seen], btr[seen])
    pu = _prob_at(th, Atr, btr, uns).mean(1)
    err = np.abs(pu - ctx.X[val][:, uns].mean(1)).mean()
    v = ctx.X.var(1).mean() / (4 * k)
    return float(err ** 2 / (v + err ** 2))


# ----------------------------------------------------------------- metabench-style
def _info_select(ctx, k, D):
    A, b, th = ctx.irt(D)
    z = th @ A.T + b
    p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
    info = ((A ** 2).sum(1)) * (p * (1 - p)).mean(0)
    return np.argsort(-info, kind="stable")[:k]


def m_metabench(ctx, Xte, k, hp, rng, R):
    """information top-k selection + map from the MAP ability (fitted on the k answers) to the full score,
    the map being learned on sources (isotonic for D=1, ridge on [theta, theta^2] otherwise)."""
    D = hp["D"]
    A, b, _ = ctx.irt(D)
    idx = ctx.memo(("info", k, D), lambda: _info_select(ctx, k, D))
    ths = _theta(ctx.X[:, idx], A, b, idx)
    tht = _theta(Xte[:, idx].astype(np.float64), A, b, idx)
    if D == 1:
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(ths[:, 0], ctx.acc)
        pred = iso.predict(tht[:, 0])
    else:
        F = lambda t: np.hstack([np.ones((len(t), 1)), t, t ** 2])
        Fs = F(ths)
        w = np.linalg.solve(Fs.T @ Fs + 1e-2 * np.eye(Fs.shape[1]), Fs.T @ ctx.acc)
        pred = _clip01(F(tht) @ w)
    return {None: pred[None, :]}


# ----------------------------------------------------------------- assessor (Pacchiardi-style, adapted)
def _assessor_feats(ctx):
    Xc = ctx.X - ctx.X.mean(0)
    U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    q = min(5, len(s))
    F = Vt[:q].T * np.sqrt(ctx.S) / (s[:q] + 1e-9) * 1.0   # standardised item loadings
    F = F / (F.std(0) + 1e-9)
    mu = (ctx.S * ctx.p + 20 * ctx.p.mean()) / (ctx.S + 20)
    lg = np.log(mu / (1 - mu))
    lg = (lg - lg.mean()) / (lg.std() + 1e-9)
    return np.hstack([np.ones((ctx.N, 1)), lg[:, None], F])


def m_assessor(ctx, Xte, k, hp, rng, R):
    """Assessor trained on the target's k answers on randomly chosen reference items; item features from the
    sources (logit item mean, top-5 SVD loadings); prediction = mean over all N items (seen items replaced by truth)."""
    F = ctx.memo(("assfeat",), lambda: _assessor_feats(ctx))
    lam = hp["lam"]
    out = np.empty((R, Xte.shape[0]))
    N = ctx.N
    for r in range(R):
        idx, _ = sel_srs(N, k, rng[r])
        Y = Xte[:, idx].astype(np.float64)
        w = irt.ability_map(Y, F[idx], np.zeros(k), lam=lam)
        pall = _mean_prob_all(w, F, np.zeros(N))
        pk = _prob_at(w, F, np.zeros(N), idx).sum(1)
        out[r] = _clip01((Y.sum(1) + pall * N - pk) / N)
    return {None: out}


# ----------------------------------------------------------------- registry
REG = {
    "SRS": dict(fn=m_srs_mean, grid=[{}], stoch=True),
    "STRAT": dict(fn=m_strat_mean, grid=[{}], stoch=True),
    "SRS_CAL": dict(fn=m_srs_cal, grid=[{}], stoch=True),
    "SRC_MEAN": dict(fn=m_src_mean, grid=[{}], stoch=False),
    "KNN": dict(fn=m_knn, grid=[{"K": K} for K in (3, 10, 30)], stoch=True),
    "BESTK": dict(fn=m_bestk, grid=[{"lam": l} for l in (0.1, 1.0, 10.0, 100.0)], stoch=False),
    "AP": dict(fn=m_ap, grid=[{}], stoch=False),
    "TINY": dict(fn=m_tiny, grid=[{"D": D} for D in (1, 3)], stoch=False),
    "METABENCH": dict(fn=m_metabench, grid=[{"D": D} for D in (1, 3)], stoch=False),
    "ASSESSOR": dict(fn=m_assessor, grid=[{"lam": l} for l in (0.3, 3.0, 30.0)], stoch=True),
    "SRS_DIFF": dict(fn=m_srs_diff, grid=[{"D": D} for D in (1, 3)], stoch=True),
    "SADE": dict(fn=m_sade, grid=[{"D": D, "alpha": a} for D in (1, 3) for a in (0.0, 0.5, 1.0)], stoch=True),
    "SADE_SEL": dict(fn=m_sade_sel_ht, grid=[{"alpha": a} for a in (0.0, 0.5, 1.0)], stoch=True),
}
