"""Conformal evaluation protocol: slices, null-calibrated conditional gap, held-out worst slice, log-volume."""
import numpy as np
from scipy.special import gammaln
from scipy.stats import chi2
from . import scores as S
from .scores import conf_threshold

ALPHA = 0.1


def entropy(p):
    return -(p * np.log(p + 1e-300)).sum(1)


def slice_matrix(ph_cal, ph_test, x_cal=None, x_test=None, grid=False):
    """Boolean (S, m) membership; slice definitions (quantile edges) come from the calibration set. Returns M, families."""
    rows, fam = [], []

    def qbins(vcal, vtest, nb, name):
        e = np.quantile(vcal, np.linspace(0, 1, nb + 1)[1:-1])
        b = np.searchsorted(e, vtest)
        for j in range(nb):
            rows.append(b == j)
            fam.append(name)

    qbins(np.log(ph_cal.min(1)), np.log(ph_test.min(1)), 5, "min")
    qbins(entropy(ph_cal), entropy(ph_test), 3, "ent")
    am = ph_test.argmax(1)
    for k in range(ph_test.shape[1]):
        rows.append(am == k)
        fam.append("cls")
    if x_cal is not None:
        qbins(x_cal[:, 0], x_test[:, 0], 4, "x")
        qbins(x_cal[:, 1], x_test[:, 1], 4, "x")
        if grid:
            qbins(x_cal[:, 2], x_test[:, 2], 4, "x3")   # true x3 (the coordinate pe's predictor never sees)
            # 4x4 grid over (x1, x2) quantile bins: resolves structure that single-coordinate bins average out (rev. 4)
            e1 = np.quantile(x_cal[:, 0], [.25, .5, .75]); e2 = np.quantile(x_cal[:, 1], [.25, .5, .75])
            b1, b2 = np.searchsorted(e1, x_test[:, 0]), np.searchsorted(e2, x_test[:, 1])
            for i in range(4):
                for j in range(4):
                    rows.append((b1 == i) & (b2 == j))
                    fam.append("xg")
    return np.array(rows), np.array(fam)


def gaps(cover, M, fam, alpha=ALPHA, minsize=30, allfams=None):
    """Per-family and overall max |slice coverage - (1-alpha)|; 'all' is over the families in allfams (default: all rows)."""
    cnt = M.sum(1)
    ok = cnt >= minsize
    cov = (M @ cover.astype(float)) / np.maximum(cnt, 1)
    d = np.abs(cov - (1 - alpha))
    d[~ok] = 0
    out = {f: d[fam == f].max() for f in np.unique(fam)}
    out["all"] = d.max() if allfams is None else d[np.isin(fam, allfams)].max()
    return out


def q_stat(cover, M, fam, n_cal, alpha=ALPHA, minsize=30):
    """Q per slice family: size-weighted mean over slices of (cov_s - (1-alpha))^2 minus its exact-null expectation
    E[c(1-c)]/n_s + E[(c-(1-alpha))^2], c ~ Beta(k, n_cal+1-k) the calibration-conditional coverage (Brief R3)."""
    k = int(np.ceil((n_cal + 1) * (1 - alpha)))
    a, b = k, n_cal + 1 - k
    Ec = a / (a + b)
    Vc = a * b / ((a + b) ** 2 * (a + b + 1))
    Ecc = Ec - (Vc + Ec ** 2)
    Ed2 = Vc + (Ec - (1 - alpha)) ** 2
    cnt = M.sum(1)
    cov = (M @ cover.astype(float)) / np.maximum(cnt, 1)
    z = (cov - (1 - alpha)) ** 2 - (Ecc / np.maximum(cnt, 1) + Ed2)
    ok = cnt >= minsize
    out = {}
    for f in np.unique(fam):
        sel = (fam == f) & ok
        out[f] = float((cnt[sel] * z[sel]).sum() / cnt[sel].sum()) if sel.any() else np.nan
    return out


def gaps_weighted(cover, M, fam, w, alpha=ALPHA, minsize=30):
    cnt = M @ w
    cov = (M @ (w * cover)) / np.maximum(cnt, 1)
    d = np.abs(cov - (1 - alpha)); d[cnt < minsize] = 0
    out = {f: d[fam == f].max() for f in np.unique(fam)}
    out["all"] = d.max()
    return out


def null_gaps(M, fam, n, alpha, B, rng, minsize=30, allfams=None):
    """Null of the max-slice gap: coverage independent of x, realised coverage c ~ Beta(k, n+1-k)."""
    k = int(np.ceil((n + 1) * (1 - alpha)))
    m = M.shape[1]
    c = rng.beta(k, n + 1 - k, size=B)
    U = (rng.random((m, B)) < c[None, :]).astype(float)
    cnt = M.sum(1)
    cov = (M @ U) / np.maximum(cnt, 1)[:, None]
    d = np.abs(cov - (1 - alpha))
    d[cnt < minsize] = 0
    out = {f: np.median(d[fam == f].max(0)) for f in np.unique(fam)}
    out["all"] = np.median(d.max(0)) if allfams is None else np.median(d[np.isin(fam, allfams)].max(0))
    return out


def worst_slice_heldout(cover, M, alpha=ALPHA, minsize=30, rng=None):
    """Select the worst slice on one random half of the test set, evaluate |cov-(1-alpha)| on the other (both ways)."""
    rng = rng or np.random.default_rng(0)
    m = len(cover)
    perm = rng.permutation(m)
    A, Bi = perm[: m // 2], perm[m // 2:]
    res = []
    for a, b in ((A, Bi), (Bi, A)):
        cnt_a = M[:, a].sum(1)
        cov_a = (M[:, a] @ cover[a].astype(float)) / np.maximum(cnt_a, 1)
        d = np.abs(cov_a - (1 - alpha))
        d[cnt_a < minsize] = -1
        s = int(np.argmax(d))
        cb = M[s, b].sum()
        res.append(abs(cover[b][M[s, b]].mean() - (1 - alpha)) if cb >= minsize else np.nan)
    return float(np.nanmean(res))


# ---------------------------------------------------------------- volume by importance sampling
def _ln_logpdf(y, mu, tau):
    """Density (wrt Lebesgue on the first K-1 coordinates) of softmax(mu + tau*eps), eps ~ N(0, I_K)."""
    K = y.shape[1]
    ly = np.log(np.maximum(y, 1e-300))
    z = ly[:, :-1] - ly[:, [-1]]
    m = mu[:-1] - mu[-1]
    d = z - m
    # alr covariance tau^2 (I + 11^T): inverse = (I - 11^T/K)/tau^2, det = K tau^(2(K-1))
    q = ((d ** 2).sum(1) - d.sum(1) ** 2 / K) / tau ** 2
    lp = -0.5 * q - 0.5 * np.log(K) - (K - 1) * np.log(tau) - 0.5 * (K - 1) * np.log(2 * np.pi)
    return lp - ly.sum(1)


def _dir_logpdf(y, a):
    ly = np.log(np.maximum(y, 1e-300))
    return gammaln(a.sum()) - gammaln(a).sum() + ((a - 1) * ly).sum(1)


CONCS = (2.0, 8.0, 32.0, 128.0, 512.0, 2048.0)
TAUS = (0.1, 0.3, 0.8, 2.0)


def log_volume(score_fns, qs, ph_pts, rng, ndraw=1200, floor=0.3):
    """log of (region volume / simplex volume) per score and point by importance sampling from an equal-weight mixture of
    Dirichlet(c p-hat + floor), Dirichlet(1) and logistic-normal(log p-hat, tau) proposals. Returns (logvol, ESS)."""
    npts, K = ph_pts.shape
    L = np.full((len(score_fns), npts), -np.inf)
    E = np.zeros((len(score_fns), npts))
    for i in range(npts):
        ph = ph_pts[i]
        a_list = [np.ones(K)] + [c * ph + floor for c in CONCS]
        ys = []
        for a in a_list:
            g = rng.gamma(a, size=(ndraw, K))
            ys.append(g / g.sum(1, keepdims=True))
        mu = np.log(ph)
        for t in TAUS:
            e = mu + t * rng.normal(size=(ndraw, K))
            e = e - e.max(1, keepdims=True)
            w = np.exp(e)
            ys.append(w / w.sum(1, keepdims=True))
        y = np.concatenate(ys, 0)
        lp = np.stack([_dir_logpdf(y, a) for a in a_list] + [_ln_logpdf(y, mu, t) for t in TAUS], 0)
        mx = lp.max(0)
        lg = mx + np.log(np.exp(lp - mx).mean(0))
        lu = gammaln(K)
        for j, (f, q) in enumerate(zip(score_fns, qs)):
            inside = f(y, ph[None, :]) <= q
            if inside.sum() == 0:
                continue
            lw = (lu - lg)[inside]
            m_ = lw.max()
            w = np.exp(lw - m_)
            L[j, i] = m_ + np.log(w.sum() / len(y))
            E[j, i] = w.sum() ** 2 / (w ** 2).sum()
    return L, E


def log_volume_multi(norm_fns, gidx, radii, ph_pts, rng, ndraw=1200, floor=0.3, with_index=False):
    """As log_volume, for regions {y: norm_fns[gidx[j]](y, p-hat_i) <= radii[j, i]} (scaled and Mondrian scores are balls of
    point-specific radius in their geometry's norm). One proposal sample per point is shared by all methods."""
    nm, npts = radii.shape
    K = ph_pts.shape[1]
    L = np.full((nm, npts), -np.inf)
    E = np.zeros((nm, npts))
    for i in range(npts):
        ph = ph_pts[i]
        a_list = [np.ones(K)] + [c * ph + floor for c in CONCS]
        ys = []
        for a in a_list:
            g = rng.gamma(a, size=(ndraw, K))
            ys.append(g / g.sum(1, keepdims=True))
        mu = np.log(ph)
        for t in TAUS:
            e = mu + t * rng.normal(size=(ndraw, K))
            e = e - e.max(1, keepdims=True)
            w = np.exp(e)
            ys.append(w / w.sum(1, keepdims=True))
        y = np.concatenate(ys, 0)
        lp = np.stack([_dir_logpdf(y, a) for a in a_list] + [_ln_logpdf(y, mu, t) for t in TAUS], 0)
        mx = lp.max(0)
        lg = mx + np.log(np.exp(lp - mx).mean(0))
        lu = gammaln(K)
        nr = [(f(y, ph[None, :], i) if with_index else f(y, ph[None, :])) for f in norm_fns]    # with_index: norm functions that depend on the point (local ellipsoids)
        for j in range(nm):
            inside = nr[gidx[j]] <= radii[j, i]
            if inside.sum() == 0:
                continue
            lw = (lu - lg)[inside]
            m_ = lw.max()
            w = np.exp(lw - m_)
            L[j, i] = m_ + np.log(w.sum() / len(y))
            E[j, i] = w.sum() ** 2 / (w ** 2).sum()
    return L, E
