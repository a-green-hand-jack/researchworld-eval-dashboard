"""Outcome models, assignment designs, estimators, one simulation cell."""
import numpy as np
import scipy.sparse as sp
from scipy.stats import binom
from nets import seed_for

BETA = 1.0
# baseline heterogeneity (a_i): community effect, log-degree effect, idiosyncratic
SIG_COMM, SIG_DEG, SIG_IDIO = 0.5, 0.3, 0.8

MECHS = ["linear", "count", "convex", "saturating", "threshold", "twohop", "interact", "hetero"]


# ---------------------------------------------------------------- outcome model
def _g(mech, F):
    if mech in ("linear", "twohop", "interact", "hetero"):
        return F
    if mech == "convex":
        return F * F
    if mech == "saturating":
        return (1 - np.exp(-4 * F)) / (1 - np.exp(-4))
    if mech == "threshold":
        s = lambda x: 1 / (1 + np.exp(-12 * (x - 0.5)))
        return (s(F) - s(0.0)) / (s(1.0) - s(0.0))
    raise ValueError(mech)


class Pop:
    """Fixed population: graph + baseline + mechanism parameters. Exact potential outcomes."""

    def __init__(self, net, mech, gamma, inst, sigma=1.0, w2=0.5, delta=1.0, sig_comm=SIG_COMM, sig_deg=SIG_DEG, key="pop"):
        self.net, self.mech, self.gamma, self.sigma = net, mech, gamma, sigma
        self.w2, self.delta = w2, delta
        rng = np.random.default_rng(seed_for("base", net.name, inst, key))
        u = rng.standard_normal(net.comm.max() + 1)
        self.a = sig_comm * u[net.comm] + sig_deg * net.ld + SIG_IDIO * rng.standard_normal(net.n)
        if mech == "hetero":
            self.b = BETA * (1 + 0.5 * net.ld); self.gm = gamma * (1 + 0.5 * net.ld)
        else:
            self.b = np.full(net.n, BETA); self.gm = np.full(net.n, gamma)

    def mean_y(self, Z, C, F, F2):
        m, net = self.mech, self.net
        b, gm = self.b[:, None], self.gm[:, None]
        if m == "count":
            s = C / net.dbar
        elif m == "twohop":
            s = (1 - self.w2) * F + self.w2 * F2
        elif m == "interact":
            s = F * (1 + self.delta * Z) / (1 + self.delta)
        else:
            s = _g(m, F)
        return self.a[:, None] + b * Z + gm * s

    def tau(self):
        n, net = self.net.n, self.net
        one = np.ones((n, 1)); zero = np.zeros((n, 1))
        y1 = self.mean_y(one, net.deg[:, None], one, one)
        y0 = self.mean_y(zero, zero, zero, zero)
        return float((y1 - y0).mean()), float(y1.mean()), float(y0.mean())


def exposures(net, Z):
    C = net.A @ Z
    F = C / net.deg[:, None]
    F2 = net.An @ F
    return C, F, F2


# ---------------------------------------------------------------- designs
def draw_assign(net, design, R, rng):
    """design: ('bern', p) | ('cluster', p) | ('partial', p, rho) | ('graded',)  ->  Z (n x R) float."""
    n, kind = net.n, design[0]
    K = net.comm.max() + 1
    if kind == "bern":
        return (rng.random((n, R)) < design[1]).astype(np.float64)
    if kind == "cluster":
        zc = (rng.random((K, R)) < design[1]).astype(np.float64)
        return zc[net.comm]
    if kind == "partial":
        p, rho = design[1], design[2]
        zc = (rng.random((K, R)) < p).astype(np.float64)[net.comm]
        zi = (rng.random((n, R)) < p).astype(np.float64)
        w = rng.random((n, R)) < rho
        return np.where(w, zc, zi)
    if kind == "graded":   # cluster-level probability p_c ~ U(0,1); unit Bernoulli(p_c)
        pc = rng.random((K, R))[net.comm]
        return (rng.random((n, R)) < pc).astype(np.float64)
    raise ValueError(design)


def exposure_probs(net, design):
    """Exact P(z_i=1, all nbrs 1) and P(z_i=0, all nbrs 0) for designs where it is tractable, else None."""
    if design[0] == "bern":
        p = design[1]
        return p ** (net.deg + 1), (1 - p) ** (net.deg + 1)
    if design[0] == "cluster":
        p = design[1]
        if not hasattr(net, "_kclu"):
            B = (net.A + sp.eye(net.n)).tocoo()
            key = B.row.astype(np.int64) * (net.comm.max() + 1) + net.comm[B.col]
            uk = np.unique(key)
            net._kclu = np.bincount(uk // (net.comm.max() + 1), minlength=net.n)
        return p ** net._kclu, (1 - p) ** net._kclu
    return None


# ---------------------------------------------------------------- feature sets
def feat(name, z, f, c, f2, net, mech=None):
    """Columns (without intercept) of the regression design matrix. Works for observed and counterfactual rows."""
    db, ld = net.dbar, net.ld
    if name == "linf":   return [z, f]
    if name == "linc":   return [z, c / db]
    if name == "quad":   return [z, f, f * f]
    if name == "twohop": return [z, f, f2]
    if name == "rich":   return [z, f, z * f, f * f, c / db, ld, z * ld, f * ld]
    if name == "truefd":    # correct exposure form + log-degree main effect
        return feat("truef", z, f, c, f2, net, mech) + [ld]
    if name == "truef":
        if mech == "count":      return [z, c / db]
        if mech == "twohop":     return [z, f, f2]
        if mech == "interact":   return [z, f, z * f]
        if mech == "hetero":     return [z, f, ld, z * ld, f * ld]
        if mech in ("convex", "saturating", "threshold"):
            return [z, _g(mech, f)]
        return [z, f]
    raise ValueError(name)


def design_matrix(cols, n):
    return np.column_stack([np.ones(n)] + [np.broadcast_to(c, (n,)) for c in cols])


def ols_gate(X, y, dX, comm, K=None):
    """OLS fit, GATE prediction dX'beta, leverage Lambda, residual sd, three SEs. Returns dict.
    SE_hc: iid HC0; SE_cl: cluster-robust by comm; SE_dep: dependency-graph kernel (if K given)."""
    n, p = X.shape
    s = np.abs(X).max(0); s[s == 0] = 1
    Xs = X / s; dXs = dX / s
    M = Xs.T @ Xs
    w, V = np.linalg.eigh(M)
    keep = w > w.max() * 1e-12
    Minv = (V[:, keep] / w[keep]) @ V[:, keep].T
    beta = Minv @ (Xs.T @ y)
    r = y - Xs @ beta
    h = Xs @ (Minv @ dXs)
    tau = float(dXs @ beta)
    lam = float(n * (dXs @ Minv @ dXs))
    sres = float(np.sqrt(r @ r / max(n - keep.sum(), 1)))
    u = h * r
    se_hc = float(np.sqrt((u * u).sum()))
    g = np.bincount(comm, weights=u)
    se_cl = float(np.sqrt((g * g).sum()))
    return tau, lam, sres, se_hc, se_cl, u, int(keep.sum())


# ---------------------------------------------------------------- one simulation cell
OLS_SETS = ["linf", "linc", "quad", "twohop", "rich", "truef", "truefd"]


def run_cell(pop, design, R, rng, est_net=None, ols_sets=OLS_SETS, extra=("dm", "hajek", "thr"),
             gbm=False, dep=0, dep_sets=("linf", "quad", "rich", "truefd"), tag=""):
    """Simulate R experiments in population `pop` under `design`. est_net: graph used by the analyst
    (default: true graph). Returns long DataFrame rows as dict of arrays."""
    import pandas as pd
    net = pop.net
    en = est_net or net
    n = net.n
    tau, my1, my0 = pop.tau()
    Z = draw_assign(net, design, R, rng)
    C, F, F2 = exposures(net, Z)
    Y = pop.mean_y(Z, C, F, F2) + pop.sigma * rng.standard_normal((n, R))
    if en is not net:
        Ce, Fe, F2e = exposures(en, Z)
    else:
        Ce, Fe, F2e = C, F, F2
    one, zero = np.ones(n), np.zeros(n)
    rows = {}   # est -> dict of arrays length R
    def put(name, **kw):
        rows[name] = kw
    # ---- design-free / design-based
    if "dm" in extra:
        t = np.array([Y[Z[:, r] == 1, r].mean() - Y[Z[:, r] == 0, r].mean() if 0 < Z[:, r].sum() < n else np.nan
                      for r in range(R)])
        put("dm", tau=t)
    ep = exposure_probs(net, design)
    if "hajek" in extra and ep is not None:
        p1, p0 = ep
        T = (Z == 1) & (F >= 1 - 1e-12); Cn = (Z == 0) & (F <= 1e-12)
        w1 = np.where(T, 1.0 / np.maximum(p1, 1e-300)[:, None], 0.0); w0 = np.where(Cn, 1.0 / np.maximum(p0, 1e-300)[:, None], 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            t = (w1 * Y).sum(0) / w1.sum(0) - (w0 * Y).sum(0) / w0.sum(0)
        put("hajek", tau=t, nexp=np.minimum(T.sum(0), Cn.sum(0)).astype(float))
    if "thr" in extra and design[0] == "bern":
        p = design[1]
        dg = net.deg.astype(int)
        k1 = np.ceil(0.75 * dg - 1e-9)             # treated-exposed: >= 75% of neighbours treated
        k0 = np.floor(0.25 * dg + 1e-9)            # control-exposed: <= 25% treated
        q1 = p * binom.sf(k1 - 1, dg, p)
        q0 = (1 - p) * binom.cdf(k0, dg, p)
        T = (Z == 1) & (C >= k1[:, None]); Cn = (Z == 0) & (C <= k0[:, None])
        w1 = np.where(T, 1.0 / np.maximum(q1, 1e-300)[:, None], 0.0); w0 = np.where(Cn, 1.0 / np.maximum(q0, 1e-300)[:, None], 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            t = (w1 * Y).sum(0) / w1.sum(0) - (w0 * Y).sum(0) / w0.sum(0)
        put("thr", tau=t)
    # ---- regressions
    dep_u = {}
    for nm in ols_sets:
        X1 = design_matrix(feat(nm, one, one, en.deg, one, en, pop.mech), n)
        X0 = design_matrix(feat(nm, zero, zero, zero, zero, en, pop.mech), n)
        dX = (X1 - X0).mean(0)
        out = np.zeros((R, 6)); us = []
        use_dep = bool(dep) and nm in dep_sets
        for r in range(R):
            Xo = design_matrix(feat(nm, Z[:, r], Fe[:, r], Ce[:, r], F2e[:, r], en, pop.mech), n)
            t, lam, sres, se_hc, se_cl, u, rk = ols_gate(Xo, Y[:, r], dX, net.comm)
            out[r] = (t, lam, sres, se_hc, se_cl, rk)
            if use_dep and r < dep: us.append(u)
        put(nm, tau=out[:, 0], lam=out[:, 1], sres=out[:, 2], se_hc=out[:, 3], se_cl=out[:, 4], rank=out[:, 5])
        if use_dep:   # dependency-graph variance on the first `dep` repetitions only (cost ~ nnz(K) * dep)
            U = np.column_stack(us).astype(np.float32)
            q = np.einsum("ij,ij->j", U, net.K @ U)
            se = np.full(R, np.nan); neg = np.full(R, np.nan)
            se[:len(q)] = np.sqrt(np.maximum(q, 0)); neg[:len(q)] = (q < 0)
            rows[nm]["se_dep"] = se; rows[nm]["dep_neg"] = neg
    if gbm:
        from sklearn.ensemble import HistGradientBoostingRegressor
        ld = en.ld
        d1 = np.column_stack([one, one, en.deg, one, ld]); d0 = np.column_stack([zero, zero, zero, zero, ld])
        t = np.zeros(R)
        for r in range(R):
            Xo = np.column_stack([Z[:, r], Fe[:, r], Ce[:, r], F2e[:, r], ld])
            m = HistGradientBoostingRegressor(max_iter=100, max_depth=4, learning_rate=0.1, early_stopping=False,
                                              random_state=int(rng.integers(2**31))).fit(Xo, Y[:, r])
            t[r] = (m.predict(d1) - m.predict(d0)).mean()
        put("gbm", tau=t)
    # ---- long frame
    frames = []
    for nm, d in rows.items():
        df = pd.DataFrame(d); df.insert(0, "est", nm); df.insert(0, "rep", np.arange(R)); frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df["tau_true"] = tau
    df["ymean1"], df["ymean0"] = my1, my0
    df["design"] = "_".join(str(x) for x in design)
    return df


# ---------------------------------------------------------------- multi-level (dose-varying) designs
def run_levels(pop, levels, R, rng, ols_sets=("linf", "linc", "quad", "rich", "truef", "truefd"), tag=""):
    """T = len(levels) periods; in period t every unit is treated independently with prob levels[t]
    (fresh randomisation and fresh noise each period, no carry-over). Pooled OLS on the n*T rows;
    SE_cl clusters on unit (a_i is shared across periods). Returns long frame like run_cell."""
    import pandas as pd
    net = pop.net; n = net.n; T = len(levels)
    tau, my1, my0 = pop.tau()
    Zs, Cs, Fs, F2s, Ys = [], [], [], [], []
    for lv in levels:
        Z = (rng.random((n, R)) < lv).astype(np.float64)
        C, F, F2 = exposures(net, Z)
        Ys.append(pop.mean_y(Z, C, F, F2) + pop.sigma * rng.standard_normal((n, R)))
        Zs.append(Z); Cs.append(C); Fs.append(F); F2s.append(F2)
    one, zero = np.ones(n), np.zeros(n)
    unit = np.tile(np.arange(n), T)
    frames = []
    for nm in ols_sets:
        X1 = design_matrix(feat(nm, one, one, net.deg, one, net, pop.mech), n)
        X0 = design_matrix(feat(nm, zero, zero, zero, zero, net, pop.mech), n)
        dX = (X1 - X0).mean(0)
        out = np.zeros((R, 6))
        for r in range(R):
            Xo = np.vstack([design_matrix(feat(nm, Zs[t][:, r], Fs[t][:, r], Cs[t][:, r], F2s[t][:, r], net, pop.mech), n)
                            for t in range(T)])
            y = np.concatenate([Ys[t][:, r] for t in range(T)])
            tt, lam, sres, se_hc, se_cl, u, rk = ols_gate(Xo, y, dX, unit)
            out[r] = (tt, lam / T, sres, se_hc, se_cl, rk)   # lam per unit-period: pooled Lambda/(nT) = Var/sres^2
        df = pd.DataFrame(out, columns=["tau", "lam", "sres", "se_hc", "se_cl", "rank"])
        df.insert(0, "est", nm); df.insert(0, "rep", np.arange(R)); frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df["tau_true"], df["ymean1"], df["ymean0"] = tau, my1, my0
    df["design"] = "levels_" + "-".join(str(l) for l in levels)
    return df
