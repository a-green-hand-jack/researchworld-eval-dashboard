"""Simulator for regression-based GATE estimation under network interference.

Model: y_i(z) = a_i + b z_i + c g(x_i) + sigma eps_i, x_i = treated-neighbour fraction (0 for isolates),
g(0)=0, g(1)=1. True GATE = b + c * mean(deg_i > 0) (exact).  Direct effect b = 1 (errors are in units of b).
"""
import numpy as np, scipy.sparse as sp, zlib, os, gzip, warnings
warnings.filterwarnings("ignore")
from scipy.stats import binom

# ----------------------------------------------------------------------------- graphs
def _adj_from_edges(i, j, n):
    A = sp.coo_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), shape=(n, n)).tocsr()
    A.setdiag(0); A.eliminate_zeros(); A.data[:] = 1.0
    return A.tocsr()

def dcsbm(n, d, K=1, mix=0.0, sigma_w=0.0, rng=None):
    """Degree-corrected SBM, K equal contiguous blocks. Each edge: endpoint i ~ w; partner from own block
    (prob 1-mix) or from all units (prob mix), both ~ w. K=1, sigma_w=0 is Erdos-Renyi. Returns (A, block)."""
    rng = rng or np.random.default_rng()
    block = np.arange(n) * K // n
    w = np.exp(sigma_w * rng.standard_normal(n) - sigma_w ** 2 / 2)
    cw = np.cumsum(w)
    starts = np.searchsorted(block, np.arange(K)); ends = np.r_[starts[1:], n]
    lo = np.where(starts > 0, cw[np.maximum(starts - 1, 0)], 0.0); hi = cw[ends - 1]
    m = int(round(n * d / 2))
    i = np.minimum(np.searchsorted(cw, rng.random(m) * cw[-1]), n - 1)
    glob = rng.random(m) < mix
    u = rng.random(m)
    tgt = np.where(glob, u * cw[-1], lo[block[i]] + u * (hi[block[i]] - lo[block[i]]))
    j = np.minimum(np.searchsorted(cw, tgt), n - 1)
    return _adj_from_edges(i, j, n), block

def ba_graph(n, d, rng):
    import networkx as nx
    G = nx.barabasi_albert_graph(n, max(1, int(round(d / 2))), seed=int(rng.integers(2 ** 31)))
    return nx.to_scipy_sparse_array(G, format="csr", dtype=float)

def ws_graph(n, d, rng, beta=0.1):
    import networkx as nx
    k = max(2, int(2 * round(d / 2)))
    G = nx.watts_strogatz_graph(n, k, beta, seed=int(rng.integers(2 ** 31)))
    return nx.to_scipy_sparse_array(G, format="csr", dtype=float)

def louvain(A, seed=0):
    import networkx as nx
    G = nx.from_scipy_sparse_array(A)
    comms = nx.community.louvain_communities(G, seed=seed)
    cl = np.empty(A.shape[0], int)
    for c, s in enumerate(comms): cl[list(s)] = c
    return cl

_REAL = {}
def real_graph(name, raw="data/raw"):
    if name in _REAL: return _REAL[name]
    if name == "stanford3":
        from scipy.io import mmread
        A = sp.csr_matrix(mmread(os.path.join(raw, "socfb-Stanford3.mtx")))
    elif name == "ego":
        e = np.loadtxt(gzip.open(os.path.join(raw, "facebook_combined.txt.gz")), dtype=int)
        n = e.max() + 1; A = _adj_from_edges(e[:, 0], e[:, 1], n)
    else: raise ValueError(name)
    A = ((A + A.T) > 0).astype(float).tocsr(); A.setdiag(0); A.eliminate_zeros()
    cache = os.path.join(raw, f"{name}_louvain.npy")
    if os.path.exists(cache): cl = np.load(cache)
    else: cl = louvain(A, 0); np.save(cache, cl)
    _REAL[name] = (A, cl); return A, cl

class Graph:
    def __init__(self, A, clusters):
        self.A = sp.csr_matrix(A); self.n = A.shape[0]
        self.deg = np.asarray(self.A.sum(1)).ravel()
        self.nz = self.deg > 0
        self.inv = np.where(self.nz, 1.0 / np.maximum(self.deg, 1), 0.0)
        self.cl = np.unique(clusters, return_inverse=True)[1]
        self.nc = self.cl.max() + 1
        # fraction of edge endpoints leaving their cluster (conductance-like clusterability measure)
        r, c = self.A.nonzero(); self.cut = float(np.mean(self.cl[r] != self.cl[c]))
        self.ld = np.log1p(self.deg); self.ldc = self.ld - self.ld.mean()
        self.strata = np.digitize(self.deg, np.unique(np.quantile(self.deg, np.linspace(0, 1, 11)[1:-1])))
        self._ccount = None
    def expo(self, z):
        cnt = self.A @ z
        return cnt, cnt * self.inv
    def closed_cluster_count(self, cl=None):
        """|clusters spanned by closed neighbourhood| per unit, for a given cluster labelling."""
        cl = self.cl if cl is None else cl
        C = sp.csr_matrix((np.ones(self.n), (np.arange(self.n), cl)), shape=(self.n, cl.max() + 1))
        M = (self.A + sp.identity(self.n, format="csr")) @ C
        M.data[:] = 1.0
        return np.asarray(M.sum(1)).ravel()

def make_graph(spec, rng):
    """spec: dict(fam, n, d, K, mix, sigma_w, kc) ; fam in dcsbm|ba|ws|stanford3|ego. kc: # design clusters (dcsbm: merges blocks)."""
    fam = spec["fam"]
    if fam == "dcsbm":
        A, blk = dcsbm(spec["n"], spec["d"], spec.get("K", 1), spec.get("mix", 0.0), spec.get("sigma_w", 0.0), rng)
        kc = spec.get("kc") or spec.get("K", 1)
        cl = blk // max(1, spec.get("K", 1) // kc)
        if spec.get("recovered"): cl = louvain(A, int(rng.integers(1000)))   # design clusters recovered from the graph, not planted
        g = Graph(A, cl); g.block = blk; return g
    if fam == "reg":   # ~d-regular: union of d/2 random permutations (duplicates removed; realised mean degree recorded)
        n = spec["n"]; i = np.concatenate([np.arange(n)] * (spec["d"] // 2))
        j = np.concatenate([rng.permutation(n) for _ in range(spec["d"] // 2)])
        g = Graph(_adj_from_edges(i, j, n), np.zeros(n, int)); g.block = g.cl; return g
    if fam in ("ba", "ws"):
        A = ba_graph(spec["n"], spec["d"], rng) if fam == "ba" else ws_graph(spec["n"], spec["d"], rng)
        g = Graph(A, louvain(A, int(rng.integers(1000)))); g.block = g.cl; return g
    A, cl = real_graph(fam); g = Graph(A, cl); g.block = g.cl; return g

# ----------------------------------------------------------------------------- mechanism
def make_g(mech):
    """mech: ('exp',k): g=(e^{kx}-1)/(e^k-1) (k>0 convex, k<0 concave, 0 linear); ('thr',tau): clip((x-tau)/(1-tau),0,1)."""
    kind, k = mech
    if kind == "pow": return lambda x: x ** k
    if kind == "exp":
        if abs(k) < 1e-9: return lambda x: x
        return lambda x: np.expm1(k * x) / np.expm1(k)
    return lambda x: np.clip((x - k) / (1 - k), 0, 1)

def true_gate(g, gamma, b=1.0):
    return b + gamma * b * float(np.mean(g.nz))

def baseline(g, noise, rng):
    a = noise.get("a_iid", 0.0) * rng.standard_normal(g.n)
    if noise.get("a_comm", 0.0) > 0:
        a = a + noise["a_comm"] * rng.standard_normal(g.block.max() + 1)[g.block]
    return a

# ----------------------------------------------------------------------------- designs
def assign(g, design, rng):
    kind, p = design["kind"], design["p"]
    if kind == "bern": return (rng.random(g.n) < p).astype(float)
    if kind == "complete":
        z = np.zeros(g.n); z[rng.permutation(g.n)[: int(round(p * g.n))]] = 1; return z
    if kind == "gcr": return (rng.random(g.nc) < p).astype(float)[g.cl]
    if kind == "gcr_div":
        s = min(p, 1 - p); pc = rng.uniform(p - s, p + s, g.nc)
        return (rng.random(g.nc) < pc).astype(float)[g.cl]
    raise ValueError(kind)

def design_clusters(g, design):
    return g.cl if design["kind"] in ("gcr", "gcr_div") else None

# ----------------------------------------------------------------------------- estimators
def feats(name, z, x, cnt, g, gfun):
    one = np.ones(g.n)
    ld = g.ldc; md = g.deg.mean()
    if name == "ols_frac": return np.c_[one, z, x]
    if name == "ols_cnt": return np.c_[one, z, cnt / md]
    if name == "ols_deg": return np.c_[one, z, x, ld, z * ld, x * ld]
    if name == "ols_quad": return np.c_[one, z, x, x ** 2, z * x]
    if name == "oracle": return np.c_[one, z, gfun(x)]
    if name == "lasso_pool": return np.c_[z, x, x ** 2, x ** 3, cnt / md, ld, z * x, z * ld, x * ld, x ** 2 * z]
    raise ValueError(name)

def cf_state(g):
    """counterfactual all-treated / all-control states (z, x, cnt) per unit."""
    xa = g.nz.astype(float)
    return (np.ones(g.n), xa, g.deg), (np.zeros(g.n), np.zeros(g.n), np.zeros(g.n))

def _solve(A, b):
    # exactly collinear features (e.g. x == z when clusters have no cross edges) give the minimum-norm solution; the GATE
    # contrast is still identified there because the counterfactual states lie in the same subspace
    try: return np.linalg.solve(A, b)
    except np.linalg.LinAlgError: return np.linalg.lstsq(A, b, rcond=1e-10)[0]

def ols_fit(X, y, w=None):
    if w is None: XtX = X.T @ X; Xty = X.T @ y
    else: Xw = X * w[:, None]; XtX = Xw.T @ X; Xty = Xw.T @ y
    return _solve(XtX, Xty), XtX

def fit_linear(name, z, x, cnt, y, g, gfun):
    X = feats(name, z, x, cnt, g, gfun)
    (z1, x1, c1), (z0, x0, c0) = cf_state(g)
    D = (feats(name, z1, x1, c1, g, gfun) - feats(name, z0, x0, c0, g, gfun)).mean(0)
    beta, XtX = ols_fit(X, y)
    return dict(X=X, D=D, beta=beta, XtX=XtX, tau=float(D @ beta), res=y - X @ beta)

def lasso_post(z, x, cnt, y, g, gfun, rng):
    from sklearn.linear_model import LassoCV
    from sklearn.model_selection import GroupKFold
    X = feats("lasso_pool", z, x, cnt, g, gfun)
    mu, sd = X.mean(0), X.std(0) + 1e-12
    Xs = (X - mu) / sd
    grp = g.cl if g.nc >= 5 else np.arange(g.n) % 20   # folds respect clusters (random groups if no clustering)
    las = LassoCV(cv=list(GroupKFold(5).split(Xs, y, grp)), alphas=30, max_iter=2000).fit(Xs, y)
    sel = np.flatnonzero(las.coef_ != 0)
    if 0 not in sel and 1 not in sel and len(sel) == 0: sel = np.array([0, 1])
    Xa = np.c_[np.ones(g.n), X[:, sel]]
    beta = np.linalg.lstsq(Xa, y, rcond=None)[0]
    (z1, x1, c1), (z0, x0, c0) = cf_state(g)
    F1 = feats("lasso_pool", z1, x1, c1, g, gfun)[:, sel]; F0 = feats("lasso_pool", z0, x0, c0, g, gfun)[:, sel]
    return float(((F1 - F0).mean(0)) @ beta[1:]), len(sel)

def gbm_fit(z, x, y, g, seed):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(max_iter=100, learning_rate=0.1, max_leaf_nodes=8, min_samples_leaf=20, random_state=seed)
    m.fit(np.c_[z, x, g.ld], y)
    xa = g.nz.astype(float)
    return float((m.predict(np.c_[np.ones(g.n), xa, g.ld]) - m.predict(np.c_[np.zeros(g.n), np.zeros(g.n), g.ld])).mean())

_BIN = {}
def hajek(z, cnt, y, g, design, mode, ess_min=10):
    """Hajek exposure estimator. mode 'full': exposed iff own & all neighbours share arm (unbiased for GATE under
    every mechanism here); 'thr': treated-exposed iff z=1 & x>=.75, control-exposed iff z=0 & x<=.25 (Bernoulli only).
    Returns (tau or nan, min ESS)."""
    p, kind = design["p"], design["kind"]
    if mode == "full":
        m = g.closed_cluster_count(design_clusters(g, design)) if design_clusters(g, design) is not None else 1 + g.deg
        pi1, pi0 = p ** m, (1 - p) ** m
        E1 = (z == 1) & (cnt == g.deg); E0 = (z == 0) & (cnt == 0)
    else:
        if kind not in ("bern", "complete"): return np.nan, np.nan
        d = g.deg.astype(int); x = cnt * g.inv
        t1 = np.ceil(0.75 * d - 1e-9).astype(int); t0 = np.floor(0.25 * d + 1e-9).astype(int)
        pi1 = p * binom.sf(t1 - 1, d, p); pi0 = (1 - p) * binom.cdf(t0, d, p)
        E1 = (z == 1) & (x >= 0.75 - 1e-9); E0 = (z == 0) & (x <= 0.25 + 1e-9)
    out, ess = [], []
    for E, pi in ((E1, pi1), (E0, pi0)):
        if E.sum() == 0: return np.nan, 0.0
        w = 1.0 / pi[E]; ess.append(w.sum() ** 2 / (w ** 2).sum())
        out.append((w * y[E]).sum() / w.sum())
    e = min(ess)
    return (out[0] - out[1] if e >= ess_min else np.nan), e

# ----------------------------------------------------------------------------- diagnostics
def support_stats(g, z, x):
    """Support gap of the counterfactual exposures w.r.t. the realised exposure range, within degree strata and own arm.
    share: fraction of units whose counterfactual exposure (1 if all-treated, 0 if all-control) lies outside the
    realised [1%,99%] exposure range of same-stratum same-arm units; dist: mean distance (exposure units) to that range.
    edge_shift: mean over units of g-free edge prediction inputs: x_hi,x_lo (1st/99th pct in stratum)."""
    out1 = np.zeros(g.n); out0 = np.zeros(g.n); d1 = np.zeros(g.n); d0 = np.zeros(g.n); xhi = np.zeros(g.n); xlo = np.zeros(g.n)
    xa = g.nz.astype(float)
    for s in range(g.strata.max() + 1):
        m = g.strata == s
        if not m.any(): continue
        xs = x[m]
        xhi[m], xlo[m] = np.quantile(xs, 0.99), np.quantile(xs, 0.01)
        for zz, o, dd, tgt in ((1, out1, d1, 1.0), (0, out0, d0, 0.0)):
            mm = m & (z == zz)
            if mm.sum() < 5: mm = m
            lo, hi = np.quantile(x[mm], [0.01, 0.99])
            t = xa[m] if zz == 1 else np.zeros(m.sum())
            dist = np.maximum(t - hi, 0) + np.maximum(lo - t, 0)
            dd[m] = dist; o[m] = dist > 0
    return 0.5 * (out1.mean() + out0.mean()), 0.5 * (d1.mean() + d0.mean()), xhi, xlo

def hc1_se(fit):
    XtXi = np.linalg.pinv(fit["XtX"], rcond=1e-10); X = fit["X"]; n, k = X.shape
    meat = (X * (fit["res"] ** 2)[:, None]).T @ X
    V = XtXi @ meat @ XtXi * n / (n - k)
    return float(np.sqrt(fit["D"] @ V @ fit["D"])), float(np.sqrt(fit["D"] @ XtXi @ fit["D"]))

def boot_se(fit, y, rng, B=100, cl=None):
    X, D, n = fit["X"], fit["D"], fit["X"].shape[0]
    if cl is None: W = rng.multinomial(n, np.ones(n) / n, size=B).astype(float)
    else:
        nc = cl.max() + 1; Wc = rng.multinomial(nc, np.ones(nc) / nc, size=B).astype(float); W = Wc[:, cl]
    taus = np.empty(B)
    for b in range(B):
        beta, _ = ols_fit(X, y, W[b]); taus[b] = D @ beta
    return float(taus.std(ddof=1))

# ----------------------------------------------------------------------------- one cell
LINEAR = ["ols_frac", "ols_cnt", "ols_deg", "ols_quad", "oracle"]

def proj_tau(g, design, gfun, gamma, rng, Rp=100):
    """Population-projection prediction of OLS(1,z,x) GATE: pooled noiseless fit over Rp independent assignments."""
    XtX = np.zeros((3, 3)); Xty = np.zeros(3)
    for _ in range(Rp):
        z = assign(g, design, rng); _, x = g.expo(z)
        y = z + gamma * gfun(x); X = np.c_[np.ones(g.n), z, x]
        XtX += X.T @ X; Xty += X.T @ y
    beta = _solve(XtX, Xty)
    return float(beta[1] + beta[2] * g.nz.mean())

def run_cell(spec, ests, G, R, seed, diag=True, intervals=True, proj=True, B=100):
    """spec: dict(graph=..., design=dict(kind,p), mech=(kind,k), gamma, noise=dict(sigma,a_iid,a_comm)).
    Returns list of row dicts (one per graph draw x replication)."""
    rng = np.random.default_rng(seed)
    gfun = make_g(spec["mech"]); gamma = spec["gamma"]; sigma = spec["noise"].get("sigma", 1.0)
    rows = []
    for gi in range(G):
        g = make_graph(spec["graph"], rng)
        tau0 = true_gate(g, gamma)
        a = baseline(g, spec["noise"], rng)
        pt = proj_tau(g, spec["design"], gfun, gamma, rng) if proj else np.nan
        for r in range(R):
            z = assign(g, spec["design"], rng)
            if z.sum() == 0 or z.sum() == g.n: continue   # degenerate assignment (few clusters): estimator undefined, rep dropped
            cnt, x = g.expo(z)
            y = a + z + gamma * gfun(x) + sigma * rng.standard_normal(g.n)
            row = dict(gi=gi, rep=r, truth=tau0, proj_tau=pt, n=g.n, dbar=g.deg.mean(), cut=g.cut, nc=g.nc,
                       share_treated=z.mean(), xsd=x.std())
            for e in ests:
                if e in LINEAR:
                    f = fit_linear(e, z, x, cnt, y, g, gfun); row[e] = f["tau"]
                    if e == "ols_frac":
                        row["cond"] = np.linalg.cond(f["X"])
                        if diag:
                            hc, mod = hc1_se(f); row["se_hc"] = hc; row["lev"] = mod  # lev = sqrt(D'(X'X)^-1 D)
                            row["se_model"] = mod * f["res"].std(ddof=3)
                            if intervals:
                                row["se_ub"] = boot_se(f, y, rng, B)
                                row["se_cb"] = boot_se(f, y, rng, B, g.cl) if g.nc >= 5 else np.nan
                            q = fit_linear("ols_quad", z, x, cnt, y, g, gfun)
                            row["delta_quad"] = q["tau"] - f["tau"]; row["se_quad"] = hc1_se(q)[0]
                            # t-stat of x^2 coefficient (HC1)
                            XtXi = np.linalg.pinv(q["XtX"], rcond=1e-10); Xq = q["X"]
                            V = XtXi @ ((Xq * (q["res"] ** 2)[:, None]).T @ Xq) @ XtXi * g.n / (g.n - 5)
                            row["curv_t"] = q["beta"][3] / np.sqrt(V[3, 3])
                            # extrapolation validation: fit on low-exposure half, predict high-exposure half
                            lowm = x <= np.median(x)
                            if lowm.sum() > 20 and (~lowm).sum() > 20:
                                bl = np.linalg.lstsq(f["X"][lowm], y[lowm], rcond=None)[0]
                                rr = y[~lowm] - f["X"][~lowm] @ bl
                                row["ev_shift"] = rr.mean(); row["ev_t"] = rr.mean() / (rr.std() / np.sqrt(len(rr)) + 1e-12)
                            sh, dist, xhi, xlo = support_stats(g, z, x)
                            row["gap_share"] = sh; row["gap_dist"] = dist
                            # edge-extrapolation prediction of a constant-extrapolating learner's bias (H4)
                            row["edge_pred_bias"] = gamma * float((gfun(xhi) - gfun(xlo))[g.nz].sum() / g.n) + 0.0 - gamma * g.nz.mean()
                elif e == "dim": row["dim"] = float(y[z == 1].mean() - y[z == 0].mean()) if 0 < z.sum() < g.n else np.nan
                elif e == "hajek_full": row["hajek_full"], row["ess_full"] = hajek(z, cnt, y, g, spec["design"], "full")
                elif e == "hajek_thr": row["hajek_thr"], row["ess_thr"] = hajek(z, cnt, y, g, spec["design"], "thr")
                elif e == "lasso": row["lasso"], row["lasso_k"] = lasso_post(z, x, cnt, y, g, gfun, rng)
                elif e == "gbm": row["gbm"] = gbm_fit(z, x, y, g, int(rng.integers(2 ** 31)))
                else: raise ValueError(e)
            rows.append(row)
    return rows

def cell_seed(name, base=0):
    return (zlib.crc32(name.encode()) + 7919 * base) % (2 ** 32)
