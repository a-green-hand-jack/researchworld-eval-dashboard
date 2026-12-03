"""Estimators of the GATE: difference in means, regression family, HT/Hajek exposure estimators.

A regression GATE estimator is defined by a feature map phi(z; G): fit y on phi(z) by OLS (or a learner),
predict at z=1 and z=0 on the same graph, and average the difference:
    tau_hat = mean_i [ f_i(phi_i(1)) - f_i(phi_i(0)) ].
For OLS tau_hat = dphi' beta with dphi = mean_i [phi_i(1) - phi_i(0)].
"""
from __future__ import annotations

import numpy as np
from scipy.stats import binom

from .graphs import Graph
from .outcomes import Mech, shape_map


# ----------------------------------------------------------------------------- features
def exposures(G: Graph, z: np.ndarray, need2: bool = True):
    g1 = G.W @ z
    return z, g1, (G.W2op @ z if need2 else None), G.A @ z


def _zdeg(G: Graph):
    ld = np.log(G.deg)
    return (ld - ld.mean()) / (ld.std() + 1e-12)


def feat(name: str, G: Graph, z: np.ndarray, mech: Mech | None = None, pown: np.ndarray | None = None):
    if name in ("Lp", "Qp", "Cp"):      # REG-L/Q/C plus the unit's own design saturation (mixed-saturation designs); the column is
        return np.c_[feat(name[0], G, z, mech), pown]    # the same at both corners, so it does not enter the contrast
    need2 = name in ("G", "Lg2") or (name == "O" and mech is not None and mech.w2 != 0)
    z, g1, g2, c1 = exposures(G, z, need2)
    one = np.ones_like(z)
    zd = _zdeg(G)
    if name == "L":       # Chin-style linear in own treatment and neighbour fraction
        return np.c_[one, z, g1]
    if name == "Lc":      # linear in neighbour count
        return np.c_[one, z, c1]
    if name == "Lg2":     # H10 family F_g2: fraction of 1-hop and of 2-hop neighbours treated
        return np.c_[one, z, g1, g2]
    if name == "Lc2":     # H10 family F_cnt2: count of treated 1-hop neighbours and of treated 2-hop non-backtracking walks
        return np.c_[one, z, c1, G.A @ c1 - G.deg * z]
    if name == "Lgc":     # H10 encompassing model fraction + count (tests fraction -> count and count -> fraction)
        return np.c_[one, z, g1, c1]
    if name == "Lcd":     # count + degree
        return np.c_[one, z, c1, G.deg]
    if name == "LD":      # fraction + degree + degree x treatment (adjusts for degree heterogeneity)
        return np.c_[one, z, g1, zd, zd * z]
    if name == "Q":       # quadratic in fraction with interaction
        return np.c_[one, z, g1, g1 ** 2, z * g1]
    if name == "C":       # cubic in fraction
        return np.c_[one, z, g1, g1 ** 2, g1 ** 3, z * g1]
    if name == "G":       # fixed rich graph-feature set (Han-Ugander style): 1-hop, 2-hop, degree, interactions
        return np.c_[one, z, g1, g2, g1 ** 2, z * g1, zd]
    if name == "O":       # correctly specified functional form (coefficients fitted)
        assert mech is not None
        if mech.indirect == "count":
            cols = [one, z, c1]
        else:
            cols = [one, z, g1] + ([shape_map(g1, mech)] if mech.kappa > 0 else [])
        if mech.w2 != 0:
            cols.append(g2)
        if mech.het_b != 0 or mech.conf_a != 0:
            cols += [zd, zd * z]
        return np.column_stack(cols)
    raise ValueError(name)


def ols_fit(X: np.ndarray, y: np.ndarray):
    XtX = X.T @ X
    try:
        P = np.linalg.pinv(XtX, hermitian=True, rcond=1e-11)
    except np.linalg.LinAlgError:       # LAPACK eigh can fail to converge on an extremely ill-conditioned X'X
        P = np.linalg.pinv(XtX, rcond=1e-11)
    beta = P @ (X.T @ y)
    return beta, P


def _kernel_cov(K, Xe):
    """sum_ij K_ij (x_i e_i)(x_j e_j)'  for a sparse or dense float32 0/1 kernel."""
    if isinstance(K, np.ndarray):
        Xe32 = Xe.astype(np.float32)
        return (Xe32.T @ (K @ Xe32)).astype(float)
    return Xe.T @ (K @ Xe)


def reg_ols(name: str, G: Graph, z, y, mech=None, K=None, want_se=True, pown=None, Kx=None):
    """OLS regression GATE. Returns dict(tau, se_iid, se_hc, se_hac, L); `Kx` = {name: kernel} adds se_<name> and the
    coefficient standard errors coef_se_<name> (also coef_se_iid, coef_se_hc, beta) for the Wald tests of H10."""
    n = G.n
    X = feat(name, G, z, mech, pown)
    X1 = feat(name, G, np.ones(n), mech, pown)
    X0 = feat(name, G, np.zeros(n), mech, pown)
    dphi = (X1 - X0).mean(0)
    beta, P = ols_fit(X, y)
    e = y - X @ beta
    out = {"tau": float(dphi @ beta)}
    if want_se:
        XtX = X.T @ X
        k = np.linalg.matrix_rank(XtX, tol=1e-10 * np.linalg.norm(XtX, 2))
        s2 = e @ e / (n - k)
        v = P @ dphi
        out["beta"] = beta
        out["se_iid"] = float(np.sqrt(s2 * (dphi @ v)))
        Xe = X * e[:, None]
        out["se_hc"] = float(np.sqrt(max(v @ (Xe.T @ Xe) @ v, 0)))
        out["coef_se_iid"] = np.sqrt(np.maximum(s2 * np.diag(P), 0))
        out["coef_se_hc"] = np.sqrt(np.maximum(np.diag(P @ (Xe.T @ Xe) @ P), 0))
        if K is not None:
            S = _kernel_cov(K, Xe)                             # dense float32 kernel for cluster designs
            out["se_hac"] = float(np.sqrt(max(v @ S @ v, 0)))
            out["coef_se_hac"] = np.sqrt(np.maximum(np.diag(P @ S @ P), 0))
        for nm, Kn in (Kx or {}).items():
            S = _kernel_cov(Kn, Xe)
            out[f"se_{nm}"] = float(np.sqrt(max(v @ S @ v, 0)))
            out[f"coef_se_{nm}"] = np.sqrt(np.maximum(np.diag(P @ S @ P), 0))
        out["L"] = float(dphi @ v * n)
    return out


def dm(z, y):
    return float(y[z == 1].mean() - y[z == 0].mean()) if 0 < z.sum() < len(z) else np.nan


def reg_ml(G: Graph, z, y, seed=0):
    from sklearn.ensemble import HistGradientBoostingRegressor
    def F(zz):
        z_, g1, g2, c1 = exposures(G, zz)
        return np.c_[z_, g1, g2, c1, G.deg]
    m = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.1, max_leaf_nodes=15, min_samples_leaf=20,
                                      random_state=seed)
    m.fit(F(z), y)
    return float((m.predict(F(np.ones(G.n))) - m.predict(F(np.zeros(G.n)))).mean())


# ----------------------------------------------------------------------------- HT / Hajek
class ExposureDesign:
    """Exposure probabilities for the HT/Hajek estimators with relaxed exposure.

    unit i is treated-exposed if z_i=1 and the treated share of its neighbours is >= 1-kr;
    control-exposed if z_i=0 and the treated share is <= kr.  kr=0 is full ("all neighbours in arm") exposure.
    Probabilities are exact under Bernoulli(p); under cluster randomisation p^{#clusters touched} for kr=0
    and a Monte-Carlo estimate (B draws) for kr>0.
    """

    def __init__(self, G: Graph, p: float, kr: float, cluster=None, sampler=None, B=3000, rng=None):
        self.G, self.p, self.kr = G, p, kr
        d = G.deg
        self.k1 = np.ceil((1 - kr) * d - 1e-9)       # need count >= k1 for treated exposure
        self.k0 = np.floor(kr * d + 1e-9)            # need count <= k0 for control exposure
        if cluster is None:
            self.pi1 = p * binom.sf(self.k1 - 1, d, p)
            self.pi0 = (1 - p) * binom.cdf(self.k0, d, p)
        elif kr == 0:
            t = cluster.n_touched()
            self.pi1, self.pi0 = p ** t, (1 - p) ** t
        else:
            s1 = np.zeros(G.n)
            s0 = np.zeros(G.n)
            for _ in range(B):
                a, b = self.indicators(sampler(rng))
                s1 += a
                s0 += b
            self.pi1, self.pi0 = s1 / B, s0 / B

    def indicators(self, z):
        c = self.G.A @ z
        return ((z == 1) & (c >= self.k1)).astype(float), ((z == 0) & (c <= self.k0)).astype(float)


def ht_hajek(ed: ExposureDesign, z, y):
    I1, I0 = ed.indicators(z)
    n = len(z)
    w1 = np.divide(I1, ed.pi1, out=np.zeros(n), where=ed.pi1 > 0)
    w0 = np.divide(I0, ed.pi0, out=np.zeros(n), where=ed.pi0 > 0)
    ht = float((w1 * y).sum() / n - (w0 * y).sum() / n)
    s1, s0 = w1.sum(), w0.sum()
    haj = float((w1 * y).sum() / s1 - (w0 * y).sum() / s0) if s1 > 0 and s0 > 0 else np.nan
    return ht, haj, int(I1.sum()), int(I0.sum())


# ----------------------------------------------------------------------------- data-only diagnostic
def extrap_validation(G: Graph, z, y, q: float = 0.2):
    """Primary diagnostic (pre-registered, H6): extrapolation validation of the linear exposure model.

    Rank units by their observed neighbour fraction g1.  Fit y ~ (1, z, g1) on the lower (1-q) share and
    predict the upper q share (held-out upper tail); symmetrically fit on the upper (1-q) share and predict
    the lower q share.  r_hi, r_lo = mean signed prediction errors of the tails, at mean tail exposures
    gbar_hi, gbar_lo, measured from the mean exposure of the corresponding training set.  The slope surplus
    of a tail is s = r / (gbar_tail - gbar_train); extending the tail slope surplus to the corner gives
        B_hat = (1 - gbar_hi) * s_hi + gbar_lo * s_lo
    an estimate of  tau - tau_hat_L  (extrapolation bias of the linear estimator).  Returns (B_hat, s_hi, s_lo).
    """
    g1 = G.W @ z
    X = np.c_[np.ones(G.n), z, g1]
    order = np.argsort(g1, kind="stable")
    k = int(round(q * G.n))
    lo, hi = order[:k], order[-k:]
    out = []
    for train, test in ((order[:-k], hi), (order[k:], lo)):
        b = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
        r = float((y[test] - X[test] @ b).mean())
        gap = float(g1[test].mean() - g1[train].mean())
        out.append((r, gap, float(g1[test].mean())))
    (r_hi, gap_hi, gb_hi), (r_lo, gap_lo, gb_lo) = out
    s_hi = r_hi / gap_hi if abs(gap_hi) > 1e-9 else 0.0
    s_lo = r_lo / gap_lo if abs(gap_lo) > 1e-9 else 0.0
    B = (1 - gb_hi) * s_hi + gb_lo * s_lo
    return float(B), float(s_hi), float(s_lo)


def extrap_score_idea(G: Graph, z, y, p: float, q: float = 0.75):
    """Idea-repo pre-registered primary score (`Preregistration` page): REG-L is fitted on units with g <= the
    q-quantile of the observed neighbour fraction g and predicts the units above it; e_tail = mean prediction error,
    score_hi = |e_tail| (1-p) / (mean g_tail - g_q).  The control corner is the mirror image (fit on g >= the
    (1-q)-quantile, predict below, scale by p).  Returns (score_hi + score_lo, score_hi, score_lo, parts) with parts = [(e_tail, gap, corner distance)] for the
    hi and lo corner (the quadratic-scaling variant of the score is |e_tail| (dist/gap)^2)."""
    g1 = G.W @ z
    X = np.c_[np.ones(G.n), z, g1]
    out = []
    parts = []
    for side in (1, -1):
        gg = g1 if side == 1 else -g1
        thr = np.quantile(gg, q)
        tr, te = gg <= thr, gg > thr
        if te.sum() < 5:
            out.append(0.0)
            parts.append((0.0, 1.0, (1 - p) if side == 1 else p))
            continue
        b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        e = float((y[te] - X[te] @ b).mean())
        gap = abs(float(g1[te].mean()) - (thr if side == 1 else -thr))
        out.append(abs(e) * ((1 - p) if side == 1 else p) / max(gap, 1e-9))
        parts.append((e, max(gap, 1e-9), (1 - p) if side == 1 else p))
    return float(sum(out)), out[0], out[1], parts


def reg_gcn(G: Graph, z, y, seed=0, hidden=16, epochs=300, lr=0.02):
    """Two-layer GCN regressor (Kipf & Welling): input x_i = z_i, symmetric-normalised adjacency with self loops;
    fit by Adam on squared error; predict at z=1 and z=0 on the same graph."""
    import torch
    import scipy.sparse as sp
    torch.manual_seed(seed)
    n = G.n
    A = G.A + sp.identity(n)
    dinv = 1 / np.sqrt(np.asarray(A.sum(1)).ravel())
    An = (sp.diags(dinv) @ A @ sp.diags(dinv)).tocoo()
    S = torch.sparse_coo_tensor(np.vstack([An.row, An.col]), An.data.astype(np.float32), (n, n)).coalesce()
    yt = torch.tensor(y, dtype=torch.float32)
    mu, sd = yt.mean(), yt.std()
    yt = (yt - mu) / sd
    W1 = torch.nn.Linear(1, hidden)
    W2 = torch.nn.Linear(hidden, hidden)
    W3 = torch.nn.Linear(hidden, 1)
    params = list(W1.parameters()) + list(W2.parameters()) + list(W3.parameters())
    opt = torch.optim.Adam(params, lr=lr)

    def fwd(zz):
        x = torch.tensor(zz, dtype=torch.float32)[:, None]
        h = torch.relu(torch.sparse.mm(S, W1(x)))
        h = torch.relu(torch.sparse.mm(S, W2(h)))
        return W3(h).squeeze(-1)
    z_t = z
    for _ in range(epochs):
        opt.zero_grad()
        loss = ((fwd(z_t) - yt) ** 2).mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        return float(((fwd(np.ones(n)) - fwd(np.zeros(n))) * sd).mean())


def reg_gnn(G: Graph, z, y, seed=0, hidden=32, epochs=300, lr=0.01, wd=1e-3):
    """Message-passing regressor with separate self / neighbour-mean weights (GraphSAGE-style, mean aggregator, 2 layers)
    and a linear skip from [z_i, mean_j z_j]; Adam + weight decay.  Unlike the Kipf GCN above it can separate the unit's
    own treatment from its neighbours' (the GCN's self-loop mixes them), and the skip lets it represent the linear fit."""
    import torch
    import scipy.sparse as sp
    torch.manual_seed(seed)
    n = G.n
    P = (sp.diags(1 / np.maximum(G.deg, 1)) @ G.A).tocoo()
    S = torch.sparse_coo_tensor(np.vstack([P.row, P.col]), P.data.astype(np.float32), (n, n)).coalesce()
    yt = torch.tensor(y, dtype=torch.float32)
    mu, sd = yt.mean(), yt.std()
    yt = (yt - mu) / sd
    L = torch.nn.Linear
    Ws1, Wn1, Ws2, Wn2, W3, Wsk = L(1, hidden), L(1, hidden, bias=False), L(hidden, hidden), L(hidden, hidden, bias=False), L(hidden, 1), L(2, 1)
    mods = [Ws1, Wn1, Ws2, Wn2, W3, Wsk]
    opt = torch.optim.Adam([p for m in mods for p in m.parameters()], lr=lr, weight_decay=wd)

    def fwd(zz):
        x = torch.tensor(zz, dtype=torch.float32)[:, None]
        nx = torch.sparse.mm(S, x)
        h = torch.relu(Ws1(x) + Wn1(nx))
        h = torch.relu(Ws2(h) + Wn2(torch.sparse.mm(S, h)))
        return (W3(h) + Wsk(torch.cat([x, nx], 1))).squeeze(-1)
    for _ in range(epochs):
        opt.zero_grad()
        loss = ((fwd(z) - yt) ** 2).mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        return float(((fwd(np.ones(n)) - fwd(np.zeros(n))) * sd).mean())


def _library(G: Graph, z):
    z_, g1, g2, c1 = exposures(G, z, True)
    zd = _zdeg(G)
    return np.c_[z_, g1, g2, g1 ** 2, z_ * g1, g1 * g2, g2 ** 2, zd, zd * z_, zd * g1, c1 / G.deg.mean()]


def reg_select(G: Graph, z, y, rng, split=False):
    """REG-G with data-driven feature selection (adaptive): LassoCV picks features from a library, OLS refit
    on the selected columns, predict at the corners.  split=True selects on a random half of the units and
    refits on the other half (sample splitting; units are dependent, so this is only a heuristic)."""
    from sklearn.linear_model import LassoCV
    n = G.n
    F, F1, F0 = _library(G, z), _library(G, np.ones(n)), _library(G, np.zeros(n))
    mu, sd = F.mean(0), F.std(0) + 1e-12
    Fs = (F - mu) / sd
    idx = rng.permutation(n)
    a, b = (idx[: n // 2], idx[n // 2:]) if split else (np.arange(n), np.arange(n))
    las = LassoCV(cv=3, alphas=20, max_iter=2000, random_state=int(rng.integers(2**31))).fit(Fs[a], y[a])
    sel = np.where(np.abs(las.coef_) > 0)[0]
    X = np.c_[np.ones(n), F[:, sel]]
    X1 = np.c_[np.ones(n), F1[:, sel]]
    X0 = np.c_[np.ones(n), F0[:, sel]]
    beta, _ = ols_fit(X[b], y[b])
    return float(((X1 - X0).mean(0)) @ beta), int(len(sel))
