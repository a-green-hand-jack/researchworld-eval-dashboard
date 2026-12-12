"""Split-conformal regions on real compositions (observed vote proportions with known N): one random split.

Cases: CIFAR-10H (K=10, N_i ~ 50) with a fitted predictor, ChaosNLI SNLI / MNLI-matched (K=3, N=100) with fixed NLI predictors.
Regions are scored on identical splits: lambda-power scores, Hellinger sphere, Messoudi ellipsoid, per-coordinate Bonferroni boxes,
the no-conformal multinomial region, and (coverage of the majority label only) LAC / APS / RAPS label sets.
The size of a region is its number of lattice points {k / N_i} (counting measure): exact by enumeration at K=3, by importance sampling
over the lattice (Dirichlet-multinomial mixture proposals) at K=10, with the ESS / relative-SE rule of the synthetic study.
"""
import numpy as np
from scipy.special import gammaln, logsumexp
from scipy.stats import beta as beta_dist
from .geometry import zmap, helmert
from .conformal import Calib
from .predictor import FracLogit
from .sim import dist, rel_entropy, ENT_CUTS, PROX, _fit_scale, _scale

LAMS = (0.0, 0.25, 0.5, 0.75, 1.0)
GEOMS_R = LAMS + ("hell", "ell")
VARIANTS_R = ("raw", "raw2x", "norm", "mond")
KAPPAS = (3.0, 10.0, 40.0, 160.0)


# ---------------------------------------------------------------- lattice helpers
def lattice(N, K):
    """All count vectors in {0..N}^K with sum N, shape (m, K)."""
    if K == 1:
        return np.array([[N]])
    out = []
    for k0 in range(N + 1):
        sub = lattice(N - k0, K - 1)
        out.append(np.hstack([np.full((len(sub), 1), k0), sub]))
    return np.vstack(out)


def log_multinom(counts, N, p):
    return gammaln(N + 1) - gammaln(counts + 1).sum(-1) + (counts * np.log(np.maximum(p, 1e-300))).sum(-1)


def log_dm(counts, N, a):
    A = a.sum(-1)
    return (gammaln(N + 1) - gammaln(counts + 1).sum(-1) + gammaln(A) - gammaln(N + A)
            + (gammaln(counts + a) - gammaln(a)).sum(-1))


class LatticeIS:
    """Mixture of Dirichlet-multinomial proposals centred at yhat (kappa*yhat + 0.5) plus a uniform DM(1,..,1), M lattice points."""

    def __init__(self, yhat, N, M, rng, kappas=KAPPAS, b=0.5):
        K = len(yhat)
        comps = [kap * np.maximum(yhat, 1e-9) + b for kap in kappas] + [np.ones(K)]
        nc = len(comps)
        cnt = np.full(nc, M // nc)
        cnt[0] += M - cnt.sum()
        pts = []
        for a, c in zip(comps, cnt):
            g = rng.gamma(a, size=(c, K))
            p = g / g.sum(1, keepdims=True)
            pts.append(np.array([rng.multinomial(N, pi) for pi in p]) if c < 50 else _multinom_rows(rng, N, p))
        self.C = np.vstack(pts)
        self.N, self.M = N, M
        self.logq = logsumexp(np.stack([log_dm(self.C, N, a) for a in comps]), axis=0) - np.log(nc)
        self.P = self.C / N

    def count(self, w_ind):
        """Estimate of the number of lattice points with weight indicator w_ind in [0,1] (M,), its ESS and relative SE."""
        w = np.exp(-self.logq) * w_ind
        v = w.sum() / self.M
        if v <= 0:
            return 0.0, np.inf, np.inf
        ess = w.sum() ** 2 / max((w ** 2).sum(), 1e-300)
        rse = w.std() / np.sqrt(self.M) / v
        return v, ess, rse


def _multinom_rows(rng, N, P):
    """Vectorised multinomial draws, one per row of P (sequential binomials)."""
    n, K = P.shape
    out = np.zeros((n, K), dtype=np.int64)
    rem = np.full(n, N)
    tail = np.ones(n)
    for j in range(K - 1):
        pj = np.clip(P[:, j] / np.maximum(tail, 1e-300), 0, 1)
        out[:, j] = rng.binomial(rem, pj)
        rem = rem - out[:, j]
        tail = tail - P[:, j]
    out[:, K - 1] = rem
    return out


# ---------------------------------------------------------------- scores
class Ell:
    """Messoudi-type ellipsoid score: Mahalanobis norm of z_1(y) - z_1(yhat) under the residual covariance of the scale-fit set."""

    def __init__(self, Y, Yh):
        R = zmap(Y, 1.0) - zmap(Yh, 1.0)
        S = np.cov(R.T) + 1e-8 * np.eye(R.shape[1]) * max(np.trace(np.cov(R.T)), 1e-12)
        self.L = np.linalg.cholesky(S)

    def dist(self, Y, Yh):
        R = zmap(Y, 1.0) - zmap(Yh, 1.0)
        return np.linalg.norm(np.linalg.solve(self.L, R.T).T, axis=1)


def score(g, ell, Y, Yh, floor):
    if g == "ell":
        return ell.dist(Y, Yh)
    return dist(Y, Yh, g, floor)


def label_sets(Yh, ylab, alpha, n_cal, ycal_lab, Yh_c, rng, kreg=2, lam_reg=0.01):
    """Coverage of the majority label and set size for LAC, APS (randomised), RAPS: calibration on (Yh_c, ycal_lab), test (Yh, ylab)."""
    res = {}
    for name in ("lac", "aps", "raps"):
        def sc(P, lab, U):
            if name == "lac":
                return 1 - P[np.arange(len(P)), lab]
            order = np.argsort(-P, axis=1)
            Ps = np.take_along_axis(P, order, 1)
            cum = np.cumsum(Ps, 1) - Ps  # mass strictly above
            rank = np.empty_like(order)
            np.put_along_axis(rank, order, np.arange(P.shape[1])[None, :].repeat(len(P), 0), 1)
            full = np.empty_like(P)
            np.put_along_axis(full, order, cum + U[:, None] * Ps, 1)
            if name == "raps":
                full = full + lam_reg * np.maximum(rank + 1 - kreg, 0)
            return full[np.arange(len(P)), lab]

        def allsc(P, U):
            if name == "lac":
                return 1 - P
            order = np.argsort(-P, axis=1)
            Ps = np.take_along_axis(P, order, 1)
            cum = np.cumsum(Ps, 1) - Ps
            rank = np.empty_like(order)
            np.put_along_axis(rank, order, np.arange(P.shape[1])[None, :].repeat(len(P), 0), 1)
            full = np.empty_like(P)
            np.put_along_axis(full, order, cum + U[:, None] * Ps, 1)
            if name == "raps":
                full = full + lam_reg * np.maximum(rank + 1 - kreg, 0)
            return full

        sc_c = sc(Yh_c, ycal_lab, rng.random(len(Yh_c)))
        cal = Calib(sc_c, rng.random(len(sc_c)), alpha, True)
        S = allsc(Yh, rng.random(len(Yh)))
        inc = S <= cal.qs
        res[name] = (inc[np.arange(len(Yh)), ylab].astype(float), inc.sum(1).astype(float))
    return res


def nocf_region(yh, N, alpha, rng, K, lat=None, M=20000):
    """The smallest superlevel set of the predicted multinomial(N, yhat) pmf with mass >= 1-alpha:
    returns (log pmf threshold, count, ess). Exact on the lattice at K=3, Monte Carlo (own-law importance weights) otherwise."""
    yh = np.maximum(yh, 1e-9)
    yh = yh / yh.sum()
    if lat is not None:
        lp = log_multinom(lat, N, yh)
        o = np.argsort(-lp)
        cs = np.cumsum(np.exp(lp[o]))
        j = int(np.searchsorted(cs, 1 - alpha - 1e-12))
        return lp[o][min(j, len(o) - 1)], float(j + 1), np.inf
    C = rng.multinomial(N, yh, size=M)
    lp = log_multinom(C, N, yh)
    t = np.quantile(lp, alpha)
    w = np.exp(-lp) * (lp >= t)
    v = w.sum() / M
    ess = w.sum() ** 2 / max((w ** 2).sum(), 1e-300)
    return t, v, ess


# ---------------------------------------------------------------- one split
def run_split(Y, N, Yh_fn, idx_train, idx_sig, idx_cal, idx_test, seed, alpha=0.1, floor=0.01, n_cnt=50,
              M=20000, geoms=GEOMS_R, K_exact_max=3, labels=None):
    """Y (n, K) observed proportions, N (n,) vote counts, Yh_fn(idx_train) -> function mapping item indices to predictions.

    Returns (rows, item_cov, item_lc) where item_cov[method] = (test indices, coverage per test item), item_lc[method] = (counted indices, log counts)."""
    rng = np.random.default_rng(seed)
    K = Y.shape[1]
    predict = Yh_fn(idx_train)
    Yh = {name: predict(ix) for name, ix in (("s", idx_sig), ("c", idx_cal), ("t", idx_test))}
    Ys, Yc, Yt = Y[idx_sig], Y[idx_cal], Y[idx_test]
    n_cal, n_t = len(idx_cal), len(idx_test)
    cnts = np.rint(Y * N[:, None]).astype(int)
    # slabs on test items
    Hc, Ht = rel_entropy(Yh["c"]), rel_entropy(Yh["t"])
    cuts = np.quantile(Hc, [1 / 3, 2 / 3])
    bin_c, bin_t = np.digitize(Hc, cuts), np.digitize(Ht, cuts)
    slabs = {"ent": (np.digitize(Ht, ENT_CUTS), 3), "prox": ((Yh["t"].min(1) >= PROX).astype(int), 2), "arg": (Yh["t"].argmax(1), K)}
    sf = lambda P: np.column_stack([rel_entropy(P), P.max(1)])
    ell = Ell(Ys, Yh["s"])
    exact = K <= K_exact_max
    cnt_pos = np.arange(min(n_cnt if not exact else 300, n_t))   # positions in the test set whose region sizes are counted
    # lattice objects per counted item
    lat_cache = {}
    objs = []
    for i in cnt_pos:
        Ni = int(N[idx_test[i]])
        yh = Yh["t"][i]
        if exact:
            if Ni not in lat_cache:
                C = lattice(Ni, K); lat_cache[Ni] = (C, C / Ni)
            C, P = lat_cache[Ni]
            objs.append((P, None, C, Ni))
        else:
            ls = LatticeIS(yh, Ni, M, rng)
            objs.append((ls.P, ls, ls.C, Ni))
    # no-conformal region
    nocf_cov, nocf_lc, nocf_fail = np.zeros(n_t), [], 0
    for i in range(n_t):
        Ni = int(N[idx_test[i]])
        yh = Yh["t"][i]
        if exact:
            C, P = lat_cache.get(Ni, (None, None)) if Ni in lat_cache else (None, None)
            if C is None:
                C = lattice(Ni, K); lat_cache[Ni] = (C, C / Ni)
            t, cnt, _ = nocf_region(yh, Ni, alpha, rng, K, lat=C)
        else:
            t, cnt, ess = nocf_region(yh, Ni, alpha, rng, K, M=2000)
        yy = np.maximum(yh, 1e-9); yy = yy / yy.sum()
        nocf_cov[i] = float(log_multinom(cnts[idx_test[i]], Ni, yy) >= t - 1e-9)
        if i < len(cnt_pos):
            nocf_lc.append(np.log(max(cnt, 1e-300)))
    nocf_lc = np.array(nocf_lc)
    rows, item_cov, item_lc = [], {}, {}

    def record(method, geom, variant, cov_i, lc=None, fail=None, size_label=None):
        row = {"method": method, "geom": str(geom), "variant": variant, "cov": float(cov_i.mean()), "n_test": n_t}
        for name, (ids, nb) in slabs.items():
            for b in range(nb):
                sel = ids == b
                row[f"cov_{name}{b}"] = float(cov_i[sel].mean()) if sel.any() else np.nan
                row[f"n_{name}{b}"] = int(sel.sum())
        if lc is not None:
            row["logcount"] = float(np.mean(lc))
            row["logcount_vs_nocf"] = float(np.mean(lc - nocf_lc))
            row["n_counted"] = len(lc)
            row["count_fail"] = float(np.mean(fail)) if fail is not None else 0.0
        if size_label is not None:
            row["label_set_size"] = float(size_label.mean())
        rows.append(row)
        item_cov[method] = cov_i
        if lc is not None:
            item_lc[method] = (lc, fail if fail is not None else np.zeros(len(lc), bool))

    record("nocf", "nocf", "nocf", nocf_cov, nocf_lc)

    for g in geoms:
        r_s, r_c = score(g, ell, Ys, Yh["s"], floor), score(g, ell, Yc, Yh["c"], floor)
        r_t = score(g, ell, Yt, Yh["t"], floor)
        beta = _fit_scale(sf(Yh["s"]), r_s)
        sg_c, sg_t = _scale(beta, sf(Yh["c"])), _scale(beta, sf(Yh["t"]))
        # lattice scores of the counted items
        Dlat = [score(g, ell, P, np.broadcast_to(Yh["t"][i], P.shape), floor) for i, (P, _, _, _) in zip(cnt_pos, objs)]
        for v in VARIANTS_R:
            if g == "ell" and v != "raw":
                continue
            u = lambda n: rng.random(n)
            if v == "raw":
                cal = Calib(r_c, u(n_cal), alpha, True); calx = lambda i: cal; sc_t = lambda i: 1.0
            elif v == "raw2x":
                cal = Calib(np.concatenate([r_s, r_c]), u(2 * n_cal), alpha, True); calx = lambda i: cal; sc_t = lambda i: 1.0
            elif v == "norm":
                cal = Calib(r_c / sg_c, u(n_cal), alpha, True); calx = lambda i: cal; sc_t = lambda i: sg_t[i]
            else:
                cals = [Calib(r_c[bin_c == b], u(int((bin_c == b).sum())), alpha, True) for b in range(3)]
                calx = lambda i: cals[bin_t[i]]; sc_t = lambda i: 1.0
            if v == "norm":
                cov_i = np.array([calx(i).include_prob(np.array([r_t[i] / sg_t[i]]))[0] for i in range(n_t)])
            else:
                cov_i = np.array([calx(i).include_prob(np.array([r_t[i]]))[0] for i in range(n_t)])
            lc, fail = [], []
            for j, i in enumerate(cnt_pos):
                P, ls, C, Ni = objs[j]
                incl = calx(i).include_prob(Dlat[j] / sc_t(i))
                if exact:
                    c, e, rs = float(incl.sum()), np.inf, 0.0
                else:
                    c, e, rs = ls.count(incl)
                lc.append(np.log(max(c, 1e-300)) if c > 0 else np.nan)
                fail.append((e < 100) or (rs > 0.05) or c <= 0)
            record(f"{v}|{g}", g, v, cov_i, np.array(lc), np.array(fail))
    # per-coordinate Bonferroni boxes
    qj = []
    for j in range(K):
        cal = Calib(np.abs(Yc[:, j] - Yh["c"][:, j]), rng.random(n_cal), alpha / K, True)
        qj.append(cal)
    cov_box = (np.abs(Yt - Yh["t"]) <= np.array([c.qs for c in qj])).all(1).astype(float)
    lc, fail = [], []
    for j, i in enumerate(cnt_pos):
        P, ls, C, Ni = objs[j]
        incl = (np.abs(P - Yh["t"][i]) <= np.array([c.qs for c in qj])).all(1).astype(float)
        c, e, rs = (float(incl.sum()), np.inf, 0.0) if exact else ls.count(incl)
        lc.append(np.log(c) if c > 0 else np.nan); fail.append((e < 100) or (rs > 0.05) or c <= 0)
    record("box|bonf", "box", "bonf", cov_box, np.array(lc), np.array(fail))
    # label sets (majority label, ties -> lowest index)
    if labels is not None:
        ylab = labels[idx_test]; ylab_c = labels[idx_cal]
        for name, (cv, sz) in label_sets(Yh["t"], ylab, alpha, n_cal, ylab_c, Yh["c"], rng).items():
            record(name, name, "label", cv, None, None, sz)
    for r in rows:
        r.update({"n_cal": n_cal, "seed": seed, "alpha": alpha})
    return rows, item_cov, item_lc
