"""Design-aware runs (C4): Bernoulli, graph-cluster Bernoulli, cluster-level mixed-p, staggered rollout;
OLS feature maps, oracle benchmark, learners (CV on the experimental data only), Hajek exposure
estimator and assignment-respecting confidence intervals.

Designs (all with marginal Pr(T_i=1)=0.5 in the analysis period):
  bernoulli : T_i ~ Bern(p)
  cluster   : cluster c ~ Bern(p), T_i = T_c (graph-cluster randomisation, Ugander et al. 2013)
  mixedp    : cluster c draws p_c uniformly from {0.1,0.3,0.5,0.7,0.9}; T_i ~ Bern(p_c) within the cluster
  stag1     : staggered rollout, K=5 periods; unit is ever-treated w.p. 0.5 with rollout time uniform on
              1..K; each unit is observed once, in a uniformly random period (data size = n, as other designs)
  stagK     : same rollout, every unit observed in every period (pooled, n*K observations: K times the data)
"""
import numpy as np
import networkx as nx
import scipy.sparse as sp

from . import features as ft

K_PER = 5
MIXED_P = np.array([0.1, 0.3, 0.5, 0.7, 0.9])


def make_clusters(A, target, seed):
    """Louvain clusters; resolution chosen on a grid to get the cluster count closest to `target`."""
    G = nx.from_scipy_sparse_array(A)
    best = None
    for res in (0.5, 1, 2, 4, 8, 16, 32):
        comm = nx.algorithms.community.louvain_communities(G, resolution=res, seed=int(seed))
        k = len(comm)
        if best is None or abs(np.log(k / target)) < abs(np.log(best[0] / target)):
            best = (k, comm)
    lab = np.empty(A.shape[0], dtype=int)
    for i, c in enumerate(best[1]):
        lab[list(c)] = i
    return lab


def cluster_exposure_counts(A, lab):
    """ncl_i = number of distinct clusters among {i} and N(i) (for Hajek probabilities under cluster designs)."""
    k = lab.max() + 1
    H = sp.csr_matrix((np.ones(len(lab)), (np.arange(len(lab)), lab)), shape=(len(lab), k))
    M = (A @ H + H).tocsr()
    return np.diff(M.indptr)


def draw(design, n, R, p, rng, lab=None):
    """Return list of period assignments [T (n x R)] and, for stag1, the observation period index per (unit, rep)."""
    if design == "bernoulli":
        return [(rng.random((n, R)) < p).astype(float)], None
    if design == "cluster":
        k = lab.max() + 1
        return [(rng.random((k, R)) < p)[lab].astype(float)], None
    if design == "mixedp":
        k = lab.max() + 1
        pc = rng.choice(MIXED_P, size=(k, R))
        return [(rng.random((n, R)) < pc[lab]).astype(float)], None
    if design in ("stag1", "stagK"):
        ever = rng.random((n, R)) < 0.5
        rt = rng.integers(1, K_PER + 1, size=(n, R))
        Ts = [(ever & (rt <= k)).astype(float) for k in range(1, K_PER + 1)]
        obs = rng.integers(0, K_PER, size=(n, R)) if design == "stag1" else None
        return Ts, obs
    raise ValueError(design)


def observations(expo, cell, design, R, rng, p, lab):
    """Build pooled observations (T, F, Z, F2, y, dobs, ldobs) with m rows per rep."""
    n = expo.n
    Ts, obs = draw(design, n, R, p, rng, lab)
    need_f2 = cell.mech.shape == "twohop"
    parts = []
    for T in Ts:
        F, Z, F2 = expo.exposures(T, need_f2)
        parts.append((T, F, Z, F2))
    if design == "stag1":
        sel = lambda idx: np.take_along_axis(np.stack([q[idx] for q in parts]), obs[None], axis=0)[0]
        T, F, Z = sel(0), sel(1), sel(2)
        F2 = sel(3) if need_f2 else None
        d, ld = expo.d, expo.ld
    elif design == "stagK":
        T, F, Z = (np.vstack([q[i] for q in parts]) for i in range(3))
        F2 = np.vstack([q[3] for q in parts]) if need_f2 else None
        d, ld = np.tile(expo.d, len(Ts)), np.tile(expo.ld, (len(Ts), 1))
    else:
        T, F, Z, F2 = parts[0]
        d, ld = expo.d, expo.ld
    m = T.shape[0]
    a = np.tile(cell.a, m // n)[:, None]
    y = cell.mech.signal(a, T, F, Z, F2, d[:, None], expo.dbar)
    if cell.sigma > 0:
        y = y + cell.sigma * rng.standard_normal(y.shape)
    return T, F, Z, F2, y, d, ld


def oracle_cols(mech, T, F, Z, F2, d, dbar):
    """Correctly specified regressors: [T, shape(exposure)]; for 'interact' [T, F, T*F]."""
    s = mech.shape
    g = mech.gamma
    if s == "interact":
        return [T, F, T * F]
    one = np.ones_like(F)
    h = mech.h(F, Z, F2, T, d, dbar) / g
    return [T, h]


def oracle_contrast(mech, expo):
    d = expo.d[:, None]
    n = expo.n
    one, zero = np.ones((n, 1)), np.zeros((n, 1))
    c1 = oracle_cols(mech, one, one, d, one, d, expo.dbar)
    c0 = oracle_cols(mech, zero, zero, 0 * d, zero, d, expo.dbar)
    return np.array([np.mean(a - b) for a, b in zip(c1, c0)])



def learner_models(name, rng_seed):
    """sklearn learners on features [T, F]; hyper-parameters chosen by 3-fold CV on the experimental data only."""
    from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import Ridge
    from sklearn.model_selection import GridSearchCV
    from sklearn.neighbors import KNeighborsRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import SplineTransformer, StandardScaler
    from sklearn.compose import ColumnTransformer

    if name == "spline_lin":     # cubic B-spline in F with LINEAR extrapolation, T linear
        pre = ColumnTransformer([("s", SplineTransformer(degree=3, knots="quantile", extrapolation="linear"), [1]), ("t", "passthrough", [0])])
        return GridSearchCV(make_pipeline(pre, Ridge()), {"columntransformer__s__n_knots": [4, 6], "ridge__alpha": [1.0, 100.0]}, cv=3)
    if name == "gbm":
        return GridSearchCV(HistGradientBoostingRegressor(max_iter=100, random_state=rng_seed), {"max_depth": [2, 4]}, cv=3)
    if name == "rf":
        return GridSearchCV(RandomForestRegressor(n_estimators=40, random_state=rng_seed, n_jobs=1),
                            {"min_samples_leaf": [10, 50]}, cv=3)
    if name == "knn":
        return GridSearchCV(make_pipeline(StandardScaler(), KNeighborsRegressor()), {"kneighborsregressor__n_neighbors": [20, 100]}, cv=3)
    raise ValueError(name)


LEARNERS = ("spline_lin", "gbm", "rf", "knn")


def run_design_cell(cell, design, R, seed, p=0.5, fmaps=("frac", "frac_quad", "count_dm", "frac_deg"),
                    learners=LEARNERS, lab=None, ci=True, B=60, expo_extra=None):
    """Return dict est -> array (R,) of GATE estimates, plus 'ci' dict est -> (se_naive, se_hc, se_boot) arrays and
    Hajek NaN counts."""
    e = cell.expo
    n = e.n
    rng = np.random.default_rng(seed)
    out = {}
    se = {}
    T, F, Z, F2, y, d, ld = observations(e, cell, design, R, rng, p, lab)
    m = T.shape[0]
    cs = {k: ft.contrast(k, e.d, p, e.dbar, e.ld) for k in fmaps}
    # DM
    t1 = T.sum(0)
    out["dm"] = (T * y).sum(0) / t1 - ((1 - T) * y).sum(0) / (m - t1)
    # OLS feature maps, with naive and HC0 standard errors
    for k in fmaps:
        cols = ft.design_matrix(k, T, F, Z, F2, d, p, e.dbar, ld)
        B_ = ft.ols_batch(cols, y)
        out[k] = B_[:, 1:] @ cs[k]
        if ci and k in ("frac", "frac_quad"):
            X = np.stack([np.ones_like(y)] + [np.broadcast_to(c, y.shape) for c in cols], axis=2)  # m x R x k
            fit = np.einsum("mrk,rk->mr", X, B_)
            res = y - fit
            XtX = np.einsum("mrk,mrl->rkl", X, X)
            XtXi = np.linalg.inv(XtX)
            cc = np.concatenate([[0.0], cs[k]])
            s2 = (res ** 2).sum(0) / (m - X.shape[2])
            se_naive = np.sqrt(s2 * np.einsum("k,rkl,l->r", cc, XtXi, cc))
            if design == "stagK":   # K pooled periods per unit: unit-clustered meat (rows are period-major, unit = row mod n)
                U = (X * res[:, :, None]).reshape(m // n, n, R, X.shape[2]).sum(0)
                meat = np.einsum("nrk,nrl->rkl", U, U)
            else:
                meat = np.einsum("mrk,mrl,mr->rkl", X, X, res ** 2)
            se_hc = np.sqrt(np.einsum("k,rkl,rlj,rjq,q->r", cc, XtXi, meat, XtXi, cc))
            se[k] = dict(naive=se_naive, hc=se_hc)
            if design in ("bernoulli", "cluster", "mixedp"):   # assignment bootstrap with resampled residuals (Chin 2019 style)
                se_b = np.empty(R)
                brng = np.random.default_rng(seed + 1)
                for r in range(R):
                    Tb, _ = draw(design, n, B, p, brng, lab)
                    Tb = Tb[0]
                    Fb, Zb, F2b = e.exposures(Tb, False)
                    colsb = ft.design_matrix(k, Tb, Fb, Zb, F2b, e.d, p, e.dbar, e.ld)
                    Xb = np.stack([np.ones_like(Tb)] + [np.broadcast_to(c, Tb.shape) for c in colsb], axis=2)
                    yb = np.einsum("nbk,k->nb", Xb, B_[r]) + brng.choice(res[:, r], size=Tb.shape)
                    Bb = ft.ols_batch(colsb, yb)
                    se_b[r] = (Bb[:, 1:] @ cs[k]).std(ddof=1)
                se[k]["boot"] = se_b
    # oracle benchmark (correctly specified exposure-response)
    oc = oracle_cols(cell.mech, T, F, Z, F2, d[:, None], e.dbar)
    Bo = ft.ols_batch(oc, y)
    out["oracle"] = Bo[:, 1:] @ oracle_contrast(cell.mech, e)
    # Hajek, full-exposure neighbourhoods, static designs with known exposure probabilities
    if design in ("bernoulli", "cluster"):
        ncl = (e.d + 1) if design == "bernoulli" else cluster_exposure_counts(e.A, lab)
        pi1 = (p ** ncl)[:, None]
        pi0 = ((1 - p) ** ncl)[:, None]
        I1 = (T == 1) & (F == 1)
        I0 = (T == 0) & (F == 0)
        w1, w0 = I1 / pi1, I0 / pi0
        with np.errstate(invalid="ignore", divide="ignore"):
            out["hajek"] = (w1 * y).sum(0) / w1.sum(0) - (w0 * y).sum(0) / w0.sum(0)
    # learners on [T, F] (one fit per rep)
    for L in learners:
        est = np.empty(R)
        for r in range(R):
            X = np.column_stack([T[:, r], F[:, r]])
            mod = learner_models(L, seed + r)
            mod.fit(X, y[:, r])
            pr = mod.predict(np.array([[1.0, 1.0], [0.0, 0.0]]))
            est[r] = pr[0] - pr[1]
        out[L] = est
    return out, se
