"""GATE estimators. Every estimator maps (ctx, z, y) -> dict(est=..., ...). The regression family fits y on features
of (own treatment, neighbourhood treatment) by least squares (or a learner) and predicts every node's outcome under
the all-treated and all-control assignments; the estimate is the mean difference of the two predictions."""
from __future__ import annotations
from dataclasses import dataclass, field
import warnings
import numpy as np
import scipy.sparse as sp
from scipy.stats import binom


@dataclass
class Ctx:
    """Everything an estimator may use that does not depend on (z, y): graph, design, optional outcome model (oracle)."""
    graph: object
    design: object
    om: object = None          # OutcomeModel, only for the oracle regression
    kappas: tuple = (0.25,)
    ht_R: int = 2000
    seed: int = 0
    _cache: dict = field(default_factory=dict)

    def __post_init__(self):
        g = self.graph
        self.n = g.n
        self.A = g.A
        self.deg = g.deg
        self.dbar = self.deg.mean()
        self.logd = np.log(self.deg) - np.log(self.deg).mean()
        self.W = sp.diags(1.0 / self.deg) @ g.A
        self.ones = np.ones(self.n)
        self.zeros = np.zeros(self.n)

    def expo(self, z):
        e1 = self.W @ z
        return dict(z=z, e1=e1, e2=self.W @ e1, c=self.A @ z)

    def corner(self, v):
        if v == 1:
            return dict(z=self.ones, e1=self.ones, e2=self.ones, c=self.deg.astype(float))
        return dict(z=self.zeros, e1=self.zeros, e2=self.zeros, c=self.zeros)


# ------------------------------------------------------------------ feature maps (columns after the intercept)
def _f_L(x, c):
    return [x["z"], x["e1"]]


def _f_Lc(x, c):
    return [x["z"], x["c"]]


def _f_Q(x, c):
    return [x["z"], x["e1"], x["e1"] ** 2, x["z"] * x["e1"]]


def _f_C3(x, c):
    return [x["z"], x["e1"], x["e1"] ** 2, x["e1"] ** 3, x["z"] * x["e1"]]


def _f_G(x, c):
    return [x["z"], x["e1"], x["e2"], c.logd, x["z"] * x["e1"], x["e1"] * c.logd]


FEATURES = {"L": _f_L, "Lc": _f_Lc, "Q": _f_Q, "C3": _f_C3, "G": _f_G}


def design_matrix(ctx, name, x):
    cols = FEATURES[name](x, ctx)
    return np.column_stack([np.ones(ctx.n)] + cols)


def _solve(X, y):
    G = X.T @ X
    G[np.diag_indices_from(G)] += 1e-9 * np.trace(G) / G.shape[0]
    return G, np.linalg.solve(G, X.T @ y)


def ols_gate(X, y, X1, X0, want_lev=True):
    """OLS fit, corner prediction. t = mean(X1 - X0); lev = n t'(X'X)^-1 t = corner leverage (noise variance multiplier)."""
    n = X.shape[0]
    G, beta = _solve(X, y)
    t = (X1 - X0).mean(0)
    out = dict(est=float(t @ beta), beta=beta, t=t)
    if want_lev:
        out["lev"] = float(n * t @ np.linalg.solve(G, t))
        out["cond"] = float(np.linalg.cond(G / n))
    return out


def reg_ols(ctx, z, y, name, want_lev=True):
    X = design_matrix(ctx, name, ctx.expo(z))
    X1 = design_matrix(ctx, name, ctx.corner(1))
    X0 = design_matrix(ctx, name, ctx.corner(0))
    r = ols_gate(X, y, X1, X0, want_lev)
    r["X"] = X
    return r


def reg_oracle(ctx, z, y, want_lev=True):
    om = ctx.om
    X = om.oracle_phi(z)
    r = ols_gate(X, y, om.oracle_phi(ctx.ones), om.oracle_phi(ctx.zeros), want_lev)
    r["X"] = X
    return r


def diff_in_means(ctx, z, y):
    return dict(est=float(y[z == 1].mean() - y[z == 0].mean()))


# ------------------------------------------------------------------ design-based estimators
def exact_bernoulli_probs(deg, p, kappa):
    """Exact P(unit i is in exposure 'full' / 'none') under Bernoulli(p) from the degree alone: the unit's own arm and the number of treated
    neighbours Binomial(d_i, p) (independent of z_i).  full: z=1 and treated fraction >= 1-kappa; none: z=0 and treated fraction <= kappa.
    kappa = 0 gives p^(d+1) and (1-p)^(d+1)."""
    d = deg.astype(int)
    kmin = np.ceil((1 - kappa) * d - 1e-9).astype(int)
    kmax = np.floor(kappa * d + 1e-9).astype(int)
    return p * binom.sf(kmin - 1, d, p), (1 - p) * binom.cdf(kmax, d, p)


def _ht_probs(ctx, kappa, exact=False):
    """P(node i is in exposure 'full' / 'none') under the design.  kappa=0: whole closed neighbourhood in one arm
    (exact: p^K_i, (1-p)^K_i with K_i the number of clusters it touches).  kappa>0: own arm + treated fraction of
    neighbours >= 1-kappa (resp. <= kappa), by Monte Carlo over ht_R draws of the design (independent of the data)."""
    key = ("ht", kappa, exact)
    if key in ctx._cache:
        return ctx._cache[key]
    d, p = ctx.design, ctx.design.p
    if exact:                    # Bernoulli designs only (added for H3', Brief rev. 5): no Monte Carlo error in the probabilities
        assert d.K == ctx.n, "exact relaxed probabilities need a Bernoulli design"
        res = exact_bernoulli_probs(ctx.deg, p, kappa)
    elif kappa == 0:
        from .designs import closed_nbhd_clusters
        K = closed_nbhd_clusters(ctx.A, d.cl)
        res = (p ** K, (1 - p) ** K)
    else:
        rng = np.random.default_rng(ctx.seed + 31337)
        p1 = np.zeros(ctx.n); p0 = np.zeros(ctx.n)
        R = ctx.ht_R; chunk = max(1, int(2e7 // ctx.n))
        done = 0
        while done < R:
            m = min(chunk, R - done)
            Z = d.draw_many(rng, m)
            E = ctx.W @ Z
            p1 += ((Z == 1) & (E >= 1 - kappa - 1e-12)).sum(1)
            p0 += ((Z == 0) & (E <= kappa + 1e-12)).sum(1)
            done += m
        res = (p1 / R, p0 / R)
    ctx._cache[key] = res
    return res


def ht_gate(ctx, z, y, kappa=0.0, hajek=False, exact=False):
    p1, p0 = _ht_probs(ctx, kappa, exact)
    e1 = ctx.W @ z
    if kappa == 0:
        m1 = (z == 1) & (ctx.A @ z == ctx.deg)
        m0 = (z == 0) & (ctx.A @ z == 0)
    else:
        m1 = (z == 1) & (e1 >= 1 - kappa - 1e-12)
        m0 = (z == 0) & (e1 <= kappa + 1e-12)
    n1, n0 = m1.sum(), m0.sum()
    ok1, ok0 = m1 & (p1 > 0), m0 & (p0 > 0)
    if hajek:
        if ok1.sum() == 0 or ok0.sum() == 0:
            return dict(est=np.nan, n_full=int(n1), n_none=int(n0))
        w1 = 1 / p1[ok1]; w0 = 1 / p0[ok0]
        est = (w1 * y[ok1]).sum() / w1.sum() - (w0 * y[ok0]).sum() / w0.sum()
    else:
        est = (y[ok1] / p1[ok1]).sum() / ctx.n - (y[ok0] / p0[ok0]).sum() / ctx.n
    return dict(est=float(est), n_full=int(n1), n_none=int(n0))


# ------------------------------------------------------------------ learned regressors
def reg_ml(ctx, z, y, kind="gbm", seed=0):
    x = ctx.expo(z)
    X = np.c_[x["z"], x["e1"], x["e2"], x["c"], ctx.logd]
    c1, c0 = ctx.corner(1), ctx.corner(0)
    X1 = np.c_[c1["z"], c1["e1"], c1["e2"], c1["c"], ctx.logd]
    X0 = np.c_[c0["z"], c0["e1"], c0["e2"], c0["c"], ctx.logd]
    if kind == "gbm":
        from sklearn.ensemble import HistGradientBoostingRegressor
        m = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.1, max_iter=150, min_samples_leaf=20,
                                          random_state=seed)
    elif kind == "rf":
        from sklearn.ensemble import RandomForestRegressor
        m = RandomForestRegressor(n_estimators=100, min_samples_leaf=5, max_features=0.6, n_jobs=1, random_state=seed)
    else:
        raise ValueError(kind)
    m.fit(X, y)
    return dict(est=float((m.predict(X1) - m.predict(X0)).mean()))


# ------------------------------------------------------------------ REG-O: correctly specified form, fitted parameters
def reg_oracle_nls(ctx, z, y, want_lev=False):
    """REG-O (estimation-only reference): the generator's functional form with all parameters fitted by (profile) least
    squares. The curvature parameter of exp/pow families is fitted by 1-D bounded search; the remaining parameters are
    linear. For forms without a curvature parameter this is ordinary LS on the true features."""
    om = ctx.om
    if not om.has_par:
        return reg_oracle(ctx, z, y, want_lev)
    from scipy.optimize import minimize_scalar
    lo, hi = (-8.0, 8.0) if om.kind == "exp" else (0.15, 4.0)

    def sse(par):
        X = om.oracle_phi(z, par)
        G, beta = _solve(X, y)
        r = y - X @ beta
        return float(r @ r)

    # coarse grid then refine (the profile can be flat / multimodal when exposure has little spread)
    grid = np.linspace(lo, hi, 9)
    vals = [sse(p) for p in grid]
    j = int(np.argmin(vals))
    a, b = grid[max(j - 1, 0)], grid[min(j + 1, len(grid) - 1)]
    res = minimize_scalar(sse, bounds=(a, b), method="bounded", options=dict(xatol=1e-3))
    par = res.x
    X = om.oracle_phi(z, par)
    out = ols_gate(X, y, om.oracle_phi(ctx.ones, par), om.oracle_phi(ctx.zeros, par), want_lev)
    out["par_hat"] = float(par)
    out["X"] = X
    return out


# ------------------------------------------------------------------ inference for the OLS family
def hc_se(X, y, beta, t):
    """HC0 sandwich s.e. of t'beta (independent-unit sandwich; ignores dependence between neighbours)."""
    n = X.shape[0]
    r = y - X @ beta
    G = X.T @ X
    G[np.diag_indices_from(G)] += 1e-9 * np.trace(G) / G.shape[0]
    Gi = np.linalg.inv(G)
    M = (X * (r ** 2)[:, None]).T @ X
    return float(np.sqrt(t @ Gi @ M @ Gi @ t))


def iid_se(X, y, beta, t):
    """Textbook homoskedastic OLS s.e. of t'beta."""
    n, q = X.shape
    r = y - X @ beta
    s2 = (r @ r) / (n - q)
    G = X.T @ X
    G[np.diag_indices_from(G)] += 1e-9 * np.trace(G) / G.shape[0]
    return float(np.sqrt(s2 * t @ np.linalg.solve(G, t)))


def block_boot(X, y, t, blocks, B, rng):
    """Block (cluster) bootstrap of t'beta: resample graph clusters with replacement, refit. Returns B estimates.
    Features are those computed from the observed assignment (Han-Ugander style)."""
    K = blocks.max() + 1
    q = X.shape[1]
    S = np.zeros((K, q, q)); T = np.zeros((K, q))
    np.add.at(S, blocks, X[:, :, None] * X[:, None, :])
    np.add.at(T, blocks, X * y[:, None])
    k = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)      # B x K counts
    G = np.einsum("bk,kij->bij", k, S)
    Tb = k @ T
    G[:, np.arange(q), np.arange(q)] += 1e-9 * np.trace(G, axis1=1, axis2=2)[:, None] / q
    try:
        beta = np.linalg.solve(G, Tb[:, :, None])[:, :, 0]
    except np.linalg.LinAlgError:
        beta = np.array([np.linalg.lstsq(G[b], Tb[b], rcond=None)[0] for b in range(B)])
    return beta @ t


# ------------------------------------------------------------------ H10: GCN (message passing) and feature selection
def reg_gcn(ctx, z, y, hidden=16, layers=2, epochs=200, seed=0):
    """Mean-aggregation GNN (GraphSAGE/GCN style): H' = act(H Ws + (W H) Wn + b), `layers` rounds so the receptive field is
    `layers` hops, linear read-out of the final node state.  Input is the node's own assignment only (the graph supplies the
    exposure).  Trained by Adam on squared error, predicts at the all-treated and all-control assignments."""
    import torch
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    W = ctx.W.tocoo()
    Wt = torch.sparse_coo_tensor(np.vstack([W.row, W.col]), W.data.astype(np.float32), W.shape).coalesce()
    ys = (y - y.mean()) / (y.std() + 1e-9)

    class Net(torch.nn.Module):
        def __init__(s):
            super().__init__()
            dims = [1] + [hidden] * layers
            s.ws = torch.nn.ModuleList([torch.nn.Linear(dims[i], dims[i + 1]) for i in range(layers)])
            s.wn = torch.nn.ModuleList([torch.nn.Linear(dims[i], dims[i + 1], bias=False) for i in range(layers)])
            s.out = torch.nn.Linear(hidden, 1)

        def forward(s, h):
            for a, b in zip(s.ws, s.wn):
                h = torch.relu(a(h) + b(torch.sparse.mm(Wt, h)))
            return s.out(h).squeeze(-1)

    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=0.02, weight_decay=1e-4)
    Z = torch.tensor(z, dtype=torch.float32).unsqueeze(1)
    Y = torch.tensor(ys, dtype=torch.float32)
    for _ in range(epochs):
        opt.zero_grad()
        loss = torch.mean((net(Z) - Y) ** 2)
        loss.backward()
        opt.step()
    with torch.no_grad():
        n = len(z)
        p1 = net(torch.ones(n, 1)).mean().item()
        p0 = net(torch.zeros(n, 1)).mean().item()
    return dict(est=float((p1 - p0) * y.std()), train_mse=float(loss.item()))


def _pool(ctx, x):
    """Candidate pool for selection: z, polynomials of e1 up to cubic, z*e1, z*e1^2, e2, e2^2, logd, e1*logd, count."""
    g, zz = x["e1"], x["z"]
    return np.column_stack([zz, g, g ** 2, g ** 3, zz * g, zz * g ** 2, x["e2"], x["e2"] ** 2, ctx.logd, g * ctx.logd, x["c"] / ctx.deg.mean()])


def reg_select(ctx, z, y, crit="bic", split=False, seed=0):
    """Fixed pool, then choose features by `crit` in {'aic','bic','lasso'} (lasso: LassoCV selects, OLS refits) and refit OLS.
    split=True selects on a random half of the units and refits on the other half (honest post-selection fit).  The estimate
    is the OLS refit predicted at the corners (intercept + z, always kept)."""
    from sklearn.linear_model import LassoCV
    x = ctx.expo(z)
    P = _pool(ctx, x)
    c1, c0 = ctx.corner(1), ctx.corner(0)
    P1, P0 = _pool(ctx, c1), _pool(ctx, c0)
    n, k = P.shape
    rng = np.random.default_rng(seed)
    idx = rng.permutation(n)
    sel_idx = idx[: n // 2] if split else idx
    fit_idx = idx[n // 2:] if split else idx
    mu, sd = P[sel_idx].mean(0), P[sel_idx].std(0) + 1e-9
    Ps = (P - mu) / sd
    base = [0]          # keep z
    if crit == "lasso":
        m = LassoCV(cv=5, alphas=30, random_state=seed, max_iter=3000).fit(Ps[sel_idx], y[sel_idx])
        chosen = sorted(set(base) | set(np.flatnonzero(np.abs(m.coef_) > 1e-8).tolist()))
    else:
        chosen = list(base)
        def ic(cols):
            X = np.c_[np.ones(len(sel_idx)), Ps[sel_idx][:, cols]]
            b = np.linalg.lstsq(X, y[sel_idx], rcond=None)[0]
            rss = float(((y[sel_idx] - X @ b) ** 2).sum())
            m_ = len(sel_idx)
            return m_ * np.log(rss / m_) + (np.log(m_) if crit == "bic" else 2.0) * (len(cols) + 1)
        cur = ic(chosen)
        improved = True
        while improved:       # forward selection by information criterion
            improved = False
            best = None
            for j in range(k):
                if j in chosen:
                    continue
                v = ic(chosen + [j])
                if v < cur - 1e-9 and (best is None or v < best[0]):
                    best = (v, j)
            if best:
                chosen.append(best[1]); cur = best[0]; improved = True
    cols = sorted(chosen)
    X = np.c_[np.ones(len(fit_idx)), P[fit_idx][:, cols]]
    b = np.linalg.lstsq(X, y[fit_idx], rcond=None)[0]
    est = float(b[1:] @ (P1[:, cols].mean(0) - P0[:, cols].mean(0)))
    return dict(est=est, nsel=len(cols))
