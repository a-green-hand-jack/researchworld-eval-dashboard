"""GATE estimators. Every estimator sees (z, y, analyst graph, covariate x) and returns tau_hat
(plus HC / cluster-robust standard errors for OLS specs)."""
import numpy as np
from .outcomes import shape_fn, exposure, two_hop

# ---------- feature construction (on the analyst's graph) ----------

def feats(gh, z, x):
    frac = gh.W @ z
    cnt = gh.A @ z
    frac2 = two_hop(gh, z)
    ld = np.log(np.maximum(gh.deg, 1.0))
    dbar = gh.deg.mean()
    return dict(z=z, frac=frac, cnt=cnt / dbar, frac2=frac2, ld=ld, x=x, one=np.ones_like(z))

# term name -> function(feature dict) -> column
TERMS = {
    "one": lambda f: f["one"],
    "z": lambda f: f["z"],
    "frac": lambda f: f["frac"],
    "cnt": lambda f: f["cnt"],
    "frac2": lambda f: f["frac2"],
    "fracsq": lambda f: f["frac"] ** 2,
    "fraccu": lambda f: f["frac"] ** 3,
    "zfrac": lambda f: f["z"] * f["frac"],
    "zfracsq": lambda f: f["z"] * f["frac"] ** 2,
    "zfrac2": lambda f: f["z"] * f["frac2"],
    "ld": lambda f: f["ld"],
    "zld": lambda f: f["z"] * f["ld"],
    "fracld": lambda f: f["frac"] * f["ld"],
    "x": lambda f: f["x"],
    "sqrtfrac": lambda f: np.sqrt(f["frac"]),
    "cntsat": lambda f: 1 - np.exp(-0.5 * f["cnt"] * 1.0),  # placeholder, not used in main specs
}

SPECS = {
    "reg_frac": ["one", "z", "frac"],                                   # Chin (2019) style
    "reg_cnt": ["one", "z", "cnt"],
    "reg_int": ["one", "z", "frac", "zfrac"],
    "reg_quad": ["one", "z", "frac", "fracsq", "zfrac"],
    "reg_cubic": ["one", "z", "frac", "fracsq", "fraccu", "zfrac", "zfracsq"],
    "reg_2hop": ["one", "z", "frac", "frac2"],
    "reg_cov": ["one", "z", "frac", "x", "ld"],
    "reg_both": ["one", "z", "frac", "cnt"],
    "reg_deg": ["one", "z", "frac", "ld", "fracld", "zld"],
}
# greedy-selection library (forced: one, z, frac)
SEL_LIB = ["cnt", "frac2", "fracsq", "fraccu", "zfrac", "zfracsq", "ld", "zld", "fracld", "x", "sqrtfrac"]


def design_matrix(f, terms):
    return np.column_stack([TERMS[t](f) for t in terms])


def ols_gate(X, y, X1, X0, cl=None, want_se=True):
    n, p = X.shape
    XtX = X.T @ X
    try:
        beta = np.linalg.solve(XtX, X.T @ y)
        XtXi = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        XtXi = np.linalg.pinv(XtX)
    gvec = (X1 - X0).mean(0)
    tau = float(gvec @ beta)
    if not want_se:
        return tau, np.nan, np.nan
    e = y - X @ beta
    S = X * e[:, None]
    meat = S.T @ S * (n / max(n - p, 1))
    se_hc = float(np.sqrt(max(gvec @ XtXi @ meat @ XtXi @ gvec, 0)))
    se_cl = np.nan
    if cl is not None:
        k = cl.max() + 1
        G = np.zeros((k, p))
        np.add.at(G, cl, S)
        meat = G.T @ G * (k / max(k - 1, 1)) * ((n - 1) / max(n - p, 1))
        se_cl = float(np.sqrt(max(gvec @ XtXi @ meat @ XtXi @ gvec, 0)))
    return tau, se_hc, se_cl


def cv_mse_ols(X, y, folds):
    err = 0.0
    for f in range(folds.max() + 1):
        tr, te = folds != f, folds == f
        b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
        err += np.sum((y[te] - X[te] @ b) ** 2)
    return err / len(y)


def greedy_select(f, y, folds, base=("one", "z", "frac"), max_add=5, tol=0.005):
    cur = list(base)
    cols = {t: TERMS[t](f) for t in set(cur) | set(SEL_LIB)}
    Xc = lambda ts: np.column_stack([cols[t] for t in ts])
    best = cv_mse_ols(Xc(cur), y, folds)
    for _ in range(max_add):
        cand = None
        for t in SEL_LIB:
            if t in cur:
                continue
            m = cv_mse_ols(Xc(cur + [t]), y, folds)
            if m < best * (1 - tol) and (cand is None or m < cand[1]):
                cand = (t, m)
        if cand is None:
            break
        cur.append(cand[0]); best = cand[1]
    return cur, best


# ---------- Horvitz-Thompson / Hajek on thresholded exposure ----------

class ExposureProb:
    """Monte-Carlo exposure probabilities under the design (on the analyst's graph)."""

    def __init__(self, gh, draw_fn, qs=(1.0, 0.75), M=1500, seed=123):
        rng = np.random.default_rng(seed)
        n = gh.n
        self.qs = qs
        self.p1 = {q: np.zeros(n) for q in qs}
        self.p0 = {q: np.zeros(n) for q in qs}
        for _ in range(M):
            z = draw_fn(rng)
            fr = gh.W @ z
            for q in qs:
                self.p1[q] += (z == 1) & (fr >= q - 1e-12)
                self.p0[q] += (z == 0) & (fr <= 1 - q + 1e-12)
        for q in qs:
            self.p1[q] /= M
            self.p0[q] /= M


def hajek_exposure(gh, z, y, ep: ExposureProb, q):
    fr = gh.W @ z
    e1 = (z == 1) & (fr >= q - 1e-12) & (ep.p1[q] > 0)
    e0 = (z == 0) & (fr <= 1 - q + 1e-12) & (ep.p0[q] > 0)
    if e1.sum() < 2 or e0.sum() < 2:
        return np.nan
    w1, w0 = 1.0 / ep.p1[q][e1], 1.0 / ep.p0[q][e0]
    return float((w1 * y[e1]).sum() / w1.sum() - (w0 * y[e0]).sum() / w0.sum())


# ---------- Chin (2019) Monte-Carlo variance for the two-arm regression ----------

def chin_gamma(gh, draw_fn, M=300, seed=321):
    """Gamma_w = E[(X_w' X_w)^-1], X_w = [1, frac] over units in arm w, over the randomisation distribution."""
    rng = np.random.default_rng(seed)
    G = [np.zeros((2, 2)), np.zeros((2, 2))]
    for _ in range(M):
        z = draw_fn(rng)
        fr = gh.W @ z
        for w in (0, 1):
            m = z == w
            X = np.column_stack([np.ones(m.sum()), fr[m]])
            try:
                G[w] += np.linalg.inv(X.T @ X) / M
            except np.linalg.LinAlgError:
                pass
    return G


def chin_se(gh, z, y, G):
    fr = gh.W @ z
    s2, df = 0.0, 0
    for w in (0, 1):
        m = z == w
        X = np.column_stack([np.ones(m.sum()), fr[m]])
        b = np.linalg.lstsq(X, y[m], rcond=None)[0]
        s2 += np.sum((y[m] - X @ b) ** 2); df += m.sum() - 2
    s2 /= max(df, 1)
    om0, om1 = np.array([1.0, 0.0]), np.array([1.0, 1.0])
    return float(np.sqrt(s2 * (om0 @ G[0] @ om0 + om1 @ G[1] @ om1)))


# ---------- oracle-form regression (true exposure shape known) ----------

def oracle_design(world, gtrue, z):
    frac, cnt, frac2 = exposure(gtrue, z)
    o = world.o
    S = None if o.shape == "dyn" else shape_fn(o, gtrue, frac, cnt, frac2)
    if o.shape == "dyn":
        cols = [np.ones_like(z), z]
        h = z
        for _ in range(1, o.T):
            h = gtrue.W @ h
            cols.append(h)
        if o.cov_sd > 0:
            cols.append(world.x)
        return np.column_stack(cols)
    cols = [np.ones_like(z), z, S]
    if o.delta != 0:
        cols.append(z * S)
    # observed covariates are part of the oracle model if the baseline uses them
    if o.cov_sd > 0:
        cols.append(world.x)
    return np.column_stack(cols)


def gbm_gate(f1, f0, f, y, seed, max_iter=150):
    from sklearn.ensemble import HistGradientBoostingRegressor
    names = ["z", "frac", "cnt", "frac2", "ld", "x"]
    M = lambda ff: np.column_stack([ff[k] for k in names])
    m = HistGradientBoostingRegressor(max_iter=max_iter, learning_rate=0.1, random_state=seed,
                                      early_stopping=False)
    m.fit(M(f), y)
    return float(np.mean(m.predict(M(f1)) - m.predict(M(f0))))


def ridge_rich_gate(f1, f0, f, y):
    from sklearn.linear_model import RidgeCV
    terms = ["z", "frac", "cnt", "frac2", "fracsq", "fraccu", "zfrac", "zfracsq", "ld", "zld", "fracld", "x"]
    X = design_matrix(f, terms)
    mu, sd = X.mean(0), X.std(0) + 1e-12
    m = RidgeCV(alphas=np.logspace(-3, 3, 13)).fit((X - mu) / sd, y)
    p = lambda ff: m.predict((design_matrix(ff, terms) - mu) / sd)
    return float(np.mean(p(f1) - p(f0)))


# ---------- ReFeX-LASSO-lite (after Han & Ugander 2023) ----------

def refex_features(gh, z, ld, rounds=2):
    """Recursive neighbourhood aggregation (mean and degree-scaled sum) of base features {z, log deg}.
    Returns (names, matrix); same construction for any z so counterfactual features are comparable."""
    dbar = gh.deg.mean()
    feats_ = {"z": z, "ld": ld}
    frontier = dict(feats_)
    for r in range(rounds):
        new = {}
        for k, v in frontier.items():
            new["m(" + k + ")"] = gh.W @ v
            new["s(" + k + ")"] = (gh.A @ v) / dbar
        feats_.update(new)
        frontier = new
    names = list(feats_)
    return names, np.column_stack([feats_[k] for k in names])


def refex_lasso_gate(gh, z, y, ones, zeros, prune=0.95, seed=0):
    from sklearn.linear_model import LassoCV
    ld = np.log(np.maximum(gh.deg, 1.0))
    names, F = refex_features(gh, z, ld)
    _, F1 = refex_features(gh, ones, ld)
    _, F0 = refex_features(gh, zeros, ld)
    # ReFeX-style pruning of near-duplicate columns (keeps earlier, simpler features); z is always kept
    keep = []
    C = np.corrcoef(F.T + 0.0) if F.shape[1] > 1 else np.ones((1, 1))
    C = np.nan_to_num(C)
    for j in range(F.shape[1]):
        if F[:, j].std() < 1e-10 and names[j] != "z":
            continue
        if all(abs(C[j, k]) < prune for k in keep if names[k] != "z" or names[j] != "z"):
            keep.append(j)
    zi = names.index("z")
    if zi not in keep:
        keep.append(zi)
    mu, sd = F[:, keep].mean(0), F[:, keep].std(0) + 1e-12
    Xs = (F[:, keep] - mu) / sd
    oth = [k for k in range(len(keep)) if keep[k] != zi]
    zt = z - z.mean()
    Xo = Xs[:, oth]
    # Frisch-Waugh: the treatment column is left unpenalised by partialling it out of y and the other features
    yr = y - y.mean(); yr = yr - zt * (zt @ yr) / (zt @ zt)
    Xr = Xo - Xo.mean(0); Xr = Xr - np.outer(zt, zt @ Xr) / (zt @ zt)
    m = LassoCV(cv=5, alphas=30, random_state=seed, max_iter=5000).fit(Xr, yr)
    sel = [oth[k] for k in np.nonzero(m.coef_)[0]]
    cols = [np.ones(len(y)), z] + [Xs[:, k] for k in sel]
    cols1 = [np.ones(len(y)), ones] + [((F1[:, keep] - mu) / sd)[:, k] for k in sel]
    cols0 = [np.ones(len(y)), zeros] + [((F0[:, keep] - mu) / sd)[:, k] for k in sel]
    # selected features are used in an OLS regression adjustment (post-selection refit), as in Han & Ugander (2023)
    tau, _, _ = ols_gate(np.column_stack(cols), y, np.column_stack(cols1), np.column_stack(cols0), want_se=False)
    return tau, len(sel)


# ---------- driver ----------

def run_estimators(names, *, gh, z, y, x, world, gtrue, cl, folds, ep, seed, want_se=True, want_cv=False, chin=None):
    """Return dict of results for one replicate."""
    n = len(z)
    ones, zeros = np.ones(n), np.zeros(n)
    f = feats(gh, z, x)
    f1, f0 = feats(gh, ones, x), feats(gh, zeros, x)
    out = {}
    for nm in names:
        if nm == "dm":
            out[nm] = float(y[z == 1].mean() - y[z == 0].mean()) if 0 < z.sum() < n else np.nan
        elif nm in SPECS:
            terms = SPECS[nm]
            X, X1, X0 = design_matrix(f, terms), design_matrix(f1, terms), design_matrix(f0, terms)
            t, shc, scl = ols_gate(X, y, X1, X0, cl, want_se)
            out[nm] = t
            if want_se:
                out[nm + "_hc"], out[nm + "_cl"] = shc, scl
            if want_cv:
                out[nm + "_cv"] = cv_mse_ols(X, y, folds)
            if nm == "reg_int" and chin is not None:
                out[nm + "_chin"] = chin_se(gh, z, y, chin)
        elif nm == "reg_sel":
            terms, cvm = greedy_select(f, y, folds)
            X, X1, X0 = design_matrix(f, terms), design_matrix(f1, terms), design_matrix(f0, terms)
            t, shc, scl = ols_gate(X, y, X1, X0, cl, want_se)
            out[nm] = t
            if want_se:
                out[nm + "_hc"], out[nm + "_cl"] = shc, scl
            out[nm + "_cv"] = cvm
            out[nm + "_nterms"] = len(terms)
        elif nm == "oracle":
            X = oracle_design(world, gtrue, z)
            X1, X0 = oracle_design(world, gtrue, ones), oracle_design(world, gtrue, zeros)
            t, shc, scl = ols_gate(X, y, X1, X0, cl, want_se)
            out[nm] = t
            if want_se:
                out[nm + "_hc"], out[nm + "_cl"] = shc, scl
        elif nm == "gbm":
            out[nm] = gbm_gate(f1, f0, f, y, seed)
            if want_cv:
                from sklearn.ensemble import HistGradientBoostingRegressor
                names_ = ["z", "frac", "cnt", "frac2", "ld", "x"]
                M = np.column_stack([f[k] for k in names_])
                err = 0.0
                for k in range(folds.max() + 1):
                    tr, te = folds != k, folds == k
                    m = HistGradientBoostingRegressor(max_iter=150, early_stopping=False, random_state=seed).fit(M[tr], y[tr])
                    err += np.sum((y[te] - m.predict(M[te])) ** 2)
                out[nm + "_cv"] = err / n
        elif nm == "refex":
            out[nm], out[nm + "_nsel"] = refex_lasso_gate(gh, z, y, ones, zeros, seed=seed)
        elif nm == "ridge":
            out[nm] = ridge_rich_gate(f1, f0, f, y)
        elif nm.startswith("ht"):
            q = float(nm[2:])
            out[nm] = hajek_exposure(gh, z, y, ep, q)
        else:
            raise ValueError(nm)
    return out
