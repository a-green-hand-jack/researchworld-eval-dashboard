"""Replay of search-then-report on a cached item x configuration correctness matrix.

Y is a (P, K) 0/1 matrix over a pool of P items and K candidate configurations.
One replicate: draw a search set S (n items), optionally a reserve M (m items), the rest of the pool
T is the fresh-item truth.  A search procedure selects c_hat from the candidates using S only;
every reporting method returns an estimate and intervals for theta(c_hat) (accuracy on fresh items).
Truth for a replicate is the accuracy of c_hat over T (theta_T), whose own noise is accounted for in
`summarise` (see truth-variance handling there).
"""
import numpy as np
from scipy import stats
from scipy.special import ndtr, ndtri

Z975, Z95 = 1.959964, 1.644854


# ----------------------------------------------------------------------------- search procedures
def argmax_rand(x, rng):
    """argmax with uniformly random tie-breaking."""
    m = x.max()
    idx = np.flatnonzero(x >= m - 1e-12)
    return int(idx[0]) if len(idx) == 1 else int(rng.choice(idx))


def search_random(YS, rng):
    """Non-adaptive search: evaluate every candidate on all of S, take the best."""
    return argmax_rand(YS.mean(0), rng)


def search_sh(YS, rng, n_min=8):
    """Successive halving over candidates with nested item prefixes of S.

    Round r uses the first n_r items of S (n_r doubles each round, the last round uses all n);
    the better half survives.  Reported score of the winner is its accuracy on all of S."""
    n, K = YS.shape
    R = int(np.ceil(np.log2(K))) if K > 1 else 0
    alive = np.arange(K)
    for r in range(R):
        nr = max(min(n, n_min), int(round(n / 2 ** (R - 1 - r)))) if R - 1 - r >= 0 else n
        acc = YS[:nr][:, alive].mean(0) + 1e-9 * rng.random(len(alive))  # random tie-break
        keep = max(1, int(np.ceil(len(alive) / 2)))
        alive = alive[np.argsort(-acc)[:keep]]
        if len(alive) == 1:
            break
    if len(alive) > 1:
        alive = alive[[argmax_rand(YS[:, alive].mean(0), rng)]]
    return int(alive[0])


SEARCH = {"random": search_random, "sh": search_sh}


# ----------------------------------------------------------------------------- noise structure
def noise_scale(YS):
    """s: SD of the idiosyncratic (candidate-specific) noise of an accuracy; mean pairwise-difference SD / sqrt 2."""
    n, K = YS.shape
    if K < 2:
        return YS.std() / np.sqrt(n)
    dev = YS - YS.mean(1, keepdims=True)
    return np.sqrt(dev.var(0, ddof=1).mean() * K / (K - 1) / n)


_EMAX = {}


def emax_iid(k):
    """E[max of k iid N(0,1)] for real k >= 1 (interpolated table for non-integer k)."""
    if not _EMAX:
        ks = np.unique(np.round(np.geomspace(1, 2000, 120)).astype(int))
        z = np.random.default_rng(0).standard_normal((20000, ks.max()))
        cm = np.maximum.accumulate(z, axis=1)
        for k_ in ks:
            _EMAX[k_] = cm[:, k_ - 1].mean()
        _EMAX["ks"] = np.array([k_ for k_ in ks])
        _EMAX["v"] = np.array([_EMAX[k_] for k_ in ks])
        _EMAX["v"][0] = 0.0
    return np.interp(k, _EMAX["ks"], _EMAX["v"])


def keff_from_null(m0):
    """K_eff such that E[max of K_eff iid N(0,1)] = m0 (>=1; 1 means no selection from noise)."""
    emax_iid(1)
    return float(np.interp(m0, _EMAX["v"], _EMAX["ks"]))


def null_max(YS, B, rng):
    """Bootstrap null: E_b max_k (D*_bk)/s for D* = centred bootstrap deviation of candidate accuracies."""
    n, K = YS.shape
    s = noise_scale(YS)
    if K < 2 or s <= 0:
        return s, 0.0, np.zeros(B)
    cnt = rng.multinomial(n, np.full(n, 1.0 / n), size=B).astype(np.float32)  # (B, n)
    Xb = cnt @ YS.astype(np.float32) / n  # (B, K)
    X = YS.mean(0)
    D = (Xb - Xb.mean(1, keepdims=True)) - (X - X.mean())
    mx = D.max(1) / s
    return s, float(mx.mean()), mx


def log_predictor(YS, B=200, rng=None):
    """Predict the winner's curse of argmax search from the log of S alone.

    Returns dict: s, tau (estimated SD of true accuracies among candidates), m0 (E max of the null
    standardised deviations), keff (operational), G_pred = s * m0 * s/sqrt(s^2+tau^2)."""
    rng = rng or np.random.default_rng()
    n, K = YS.shape
    X = YS.mean(0)
    s, m0, _ = null_max(YS, B, rng)
    tau2 = max(X.var(ddof=1) - s * s, 0.0) if K > 1 else 0.0
    shrink = s / np.sqrt(s * s + tau2) if s > 0 else 0.0
    # alternative effective number of candidates: participation ratio of the candidate correlation spectrum
    pr = float(K)
    if K > 1:
        ev = np.linalg.eigvalsh(np.cov(YS.T.astype(np.float64)))
        ev = np.clip(ev, 0, None)
        pr = float(ev.sum() ** 2 / max((ev ** 2).sum(), 1e-12)) if ev.sum() > 0 else 1.0
    emk = float(emax_iid(max(K, 1)))
    return dict(s=s, tau=np.sqrt(tau2), m0=m0, keff=keff_from_null(m0), shrink=shrink, G_pred=s * m0 * shrink,
                keff_pr=pr, G_pred_pr=s * float(emax_iid(max(pr, 1.0))) * shrink,
                # C1 trivial comparators (review 5): the measured paired-noise SD times the expected maximum of K iid
                # standard normals, K = number of candidates evaluated; plain, and with the same shrinkage as G_pred
                G_triv=s * emk, G_triv_shr=s * emk * shrink)


# ----------------------------------------------------------------------------- interval helpers
def wilson(k, n, z=Z975):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c, np.clip(c - h, 0, 1), np.clip(c + h, 0, 1)


def cp_lower(k, n, alpha):
    return 0.0 if k == 0 else float(stats.beta.ppf(alpha, k, n - k + 1))


def se_acc(p, n):
    return np.sqrt(max(p * (1 - p), 1e-4) / n)  # floor avoids a zero SE at p in {0,1}


def interval(est, se, lo_z=Z975, lb_z=Z95):
    return (est - lo_z * se, est + lo_z * se, est - lb_z * se)


# ----------------------------------------------------------------------------- R3 selection bootstrap
def optimism_boot(YS, search, B, rng, m_out=None):
    """Tibshirani & Tibshirani: mean over bootstrap samples of [acc of the bootstrap winner on the
    bootstrap sample - its accuracy on the original S].  m_out < n gives the m-out-of-n variant,
    rescaled by sqrt(m/n)."""
    n, K = YS.shape
    m = n if m_out is None else m_out
    opt = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, m)
        Yb = YS[idx]
        c = search(Yb, rng)
        opt[b] = Yb[:, c].mean() - YS[:, c].mean()
    o = opt.mean()
    return o * np.sqrt(m / n) if m < n else o


# ----------------------------------------------------------------------------- R4 max-t
def maxt_quantiles(YS, B, rng, qs):
    """Multiplier-bootstrap quantiles of max_k t_k and max_k |t_k| (Chernozhukov-Chetverikov-Kato)."""
    n, K = YS.shape
    Yc = YS - YS.mean(0)
    sd = np.sqrt((Yc ** 2).mean(0)) + 1e-9
    e = rng.standard_normal((B, n)).astype(np.float32)
    T = (e @ (Yc / sd).astype(np.float32)) / np.sqrt(n)
    return np.quantile(T.max(1), qs), np.quantile(np.abs(T).max(1), qs)


# ----------------------------------------------------------------------------- R5 empirical Bayes
def eb_estimate(X, n, c):
    v = X * (1 - X) / n + 1e-6
    mu = X.mean()
    tau2 = max(X.var(ddof=1) - v.mean(), 0.0)
    w = tau2 / (tau2 + v[c])
    post = mu + w * (X[c] - mu)
    sd = np.sqrt(tau2 * v[c] / (tau2 + v[c]))
    return post, sd


def eb_paired(YS, c):
    """R5p (post-freeze supplement): empirical Bayes that respects that the configurations are scored on the same items.
    Works on deviations from the cross-configuration mean score; the sampling variance of a deviation is estimated from the
    item-level paired residuals (not the independent binomial variance of R5), tau2 from the spread of the deviations, and the
    uncertainty of the grand mean (shared item noise) is added.  Returns posterior mean and sd of the accuracy of configuration c."""
    n, K = YS.shape
    ybar = YS.mean(1)
    mu = ybar.mean()
    d = YS.mean(0) - mu
    r = YS - ybar[:, None]
    v = r.var(0, ddof=1) / n + 1e-9
    tau2 = max((d ** 2).sum() / max(K - 1, 1) - v.mean(), 0.0)
    w = tau2 / (tau2 + v[c])
    var_mu = ybar.var(ddof=1) / n
    return mu + w * d[c], float(np.sqrt(tau2 * v[c] / (tau2 + v[c]) + var_mu))


# ----------------------------------------------------------------------------- R6 conditional inference
def cond_region(YS, c):
    """Truncation region [L, U] of X_c given that c is the argmax, X = accuracies, using the
    estimated covariance of X (Andrews, Kitagawa & McCloskey, conditioning on the part of X
    orthogonal to X_c).  Returns X_c, sigma_c, L, U."""
    n, K = YS.shape
    X = YS.mean(0)
    Yc = YS - X
    cov = (Yc.T @ Yc) / (n - 1) / n
    sig2 = cov[c, c] + 1e-8
    b = cov[:, c] / sig2
    W = X - b * X[c]
    d = 1 - b
    mask = np.ones(K, bool)
    mask[c] = False
    pos = mask & (d > 1e-9)
    neg = mask & (d < -1e-9)
    L = np.max(W[pos] / d[pos]) if pos.any() else -np.inf
    U = np.min(W[neg] / d[neg]) if neg.any() else np.inf
    L = min(L, X[c])
    U = max(U, X[c])
    return X[c], np.sqrt(sig2), L, U


def _tn_cdf(x, theta, sig, L, U):
    a, b = (L - theta) / sig, (U - theta) / sig
    return stats.truncnorm.cdf((x - theta) / sig, a, b)


def _bisect_theta(f, lo, hi, target, iters=45):
    """Solve f(theta)=target for decreasing f, vectorised over arrays lo/hi."""
    lo = lo.copy(); hi = hi.copy()
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        up = f(mid) > target  # f decreasing in theta: f(mid) > target -> theta too small
        lo = np.where(up, mid, lo)
        hi = np.where(up, hi, mid)
    return 0.5 * (lo + hi)


def cond_inference_batch(x, sig, L, U, alpha=0.05, hybrid_c=None, beta=0.005):
    """Median-unbiased estimate and equal-tailed (1-alpha) CI for theta given truncated-normal data.

    If hybrid_c (array, critical value c_beta of the max |t|) is given, also the hybrid interval of
    AKM: truncate additionally to |X - theta| <= c_beta sigma, tail levels (alpha-beta)/(2(1-beta)),
    intersected with the projection interval x +- c_beta sigma.
    Returns dict of arrays: med, lo, hi, lb (one-sided conditional lower bound), hlo, hhi."""
    x, sig, L, U = map(np.asarray, (x, sig, L, U))
    wide = 10.0 * sig
    f = lambda th: _tn_cdf(x, th, sig, L, U)
    lo0, hi0 = x - 12 * sig, x + 12 * sig
    out = dict(
        med=_bisect_theta(f, lo0, hi0, 0.5),
        lo=_bisect_theta(f, lo0, hi0, 1 - alpha / 2),
        hi=_bisect_theta(f, lo0, hi0, alpha / 2),
        lb=_bisect_theta(f, lo0, hi0, 1 - alpha),
    )
    if hybrid_c is not None:
        c = hybrid_c * sig
        def fh(th):
            Lh = np.maximum(L, th - c); Uh = np.minimum(U, th + c)
            Lh = np.minimum(Lh, x); Uh = np.maximum(Uh, x)  # keep x inside (numerical)
            return _tn_cdf(x, th, sig, Lh, Uh)
        a2 = (alpha - beta) / (2 * (1 - beta))
        hl = _bisect_theta(fh, lo0, hi0, 1 - a2)
        hh = _bisect_theta(fh, lo0, hi0, a2)
        out["hlo"] = np.maximum(hl, x - c)
        out["hhi"] = np.minimum(hh, x + c)
    return out


# ----------------------------------------------------------------------------- R7 Thresholdout / Ladder
def thresholdout_select(YS, YH, rng, T=None, sigma=None):
    """Thresholdout (Dwork et al. 2015) answers for candidate accuracies; returns (c, reported score).
    Default T = 2 SE of the train-holdout difference at the average accuracy, sigma = T/4 (the 0.04/0.01
    ratio of the original paper)."""
    tr, ho = YS.mean(0), YH.mean(0)
    p = float(np.clip(tr.mean(), 0.05, 0.95))
    if T is None:
        T = 2 * np.sqrt(p * (1 - p) * (1 / len(YS) + 1 / len(YH)))
    if sigma is None:
        sigma = T / 4
    noisy_gap = np.abs(tr - ho) - T + rng.laplace(0, 2 * sigma, tr.shape)
    ans = np.where(noisy_gap > 0, ho + rng.laplace(0, sigma, tr.shape), tr)
    c = argmax_rand(ans, rng)
    return c, float(ans[c])


def ladder_select(YS, rng, order=None):
    """Ladder (Blum & Hardt 2015): candidates are 'submitted' in a random order; the reported best
    score only moves if a submission beats it by more than eta = n^-1/2 and is rounded to a multiple of eta."""
    n, K = YS.shape
    eta = 1.0 / np.sqrt(n)
    acc = YS.mean(0)
    order = rng.permutation(K) if order is None else order
    best, c = None, int(order[0])
    for k in order:
        if best is None:
            best, c = np.round(acc[k] / eta) * eta, int(k)
        elif acc[k] > best + eta:
            best, c = np.round(acc[k] / eta) * eta, int(k)
    return c, float(best)


# ----------------------------------------------------------------------------- one replicate
METHODS = ["R0", "R1", "R2", "R2c", "R3", "R3m", "R4cck", "R4cf", "R4cp", "R5", "R6c", "R6h", "R7th", "R7lad", "Hyb", "HybCF"]


def replicate(Y, n, m, search, rng, **kw):
    """One replicate on pool matrix Y (P,K): draw S (n items), reserve M (m items), truth items T = rest."""
    P, K = Y.shape
    perm = rng.permutation(P)
    S, M, T = perm[:n], perm[n:n + m], perm[n + m:]
    YT = Y[T]
    nT = len(T)
    def theta_fn(c):
        t = YT[:, c].mean()
        return float(t), float(t * (1 - t) / nT)
    return analyse(Y[S], Y[M], search, rng, theta_fn, **kw)


def analyse(YS, YM, search, rng, theta_fn, B=200, methods=None, k_folds=5):
    """Search on YS (n items), reserve YM (m items), report with every method.

    theta_fn(c) -> (truth accuracy of configuration c, variance of that truth estimate) (variance 0 when
    the truth is exact).  Returns dict method -> (est, lo, hi, lb, truth-config index) and meta."""
    n, K = YS.shape
    m = len(YM)
    out = {}
    meth = METHODS if methods is None else methods
    X = YS.mean(0)
    c = SEARCH[search](YS, rng) if search in SEARCH else search(YS, rng)
    Shat = float(X[c])
    se0 = se_acc(Shat, n)
    thT, vT = theta_fn(c)
    meta = dict(c=c, Shat=Shat, theta_T=thT, vT=vT, se0=se0)
    # adaptive (path-dependent) search, post-freeze: the search callable lists the configurations it evaluated (`last_visited`,
    # in evaluation order); the log available to the reporting methods that use the candidate set is then the visited columns only
    # (R3/R3m/R2 re-run the search on the full matrix).  For the frozen searches `vis` is None and nothing changes.
    vis = getattr(search, "last_visited", None) if callable(search) else None
    if vis is not None:
        vis = np.array(vis, int)
        cL = int(np.where(vis == c)[0][0])
        meta["nvis"] = len(vis)
        YL, XL, KL = YS[:, vis], X[vis], len(vis)
    else:
        cL, YL, XL, KL = c, YS, X, K

    def add(name, est, lo, hi, lb, cidx=None, truth=None):
        ci = c if cidx is None else cidx
        th, v = truth if truth is not None else ((thT, vT) if ci == c else theta_fn(ci))
        out[name] = (float(est), float(lo), float(hi), float(lb), ci, th, v)

    if "R0" in meth:
        lo, hi, lb = interval(Shat, se0)
        add("R0", Shat, lo, hi, lb)
    if "R3" in meth or "Hyb" in meth:
        o = optimism_boot(YS, SEARCH[search] if search in SEARCH else search, B, rng)
        est = Shat - o
        lo, hi, lb = interval(est, se0)
        add("R3", est, lo, hi, lb)
        meta["optimism"] = o
    if "R3m" in meth:
        mo = max(10, int(np.ceil(n ** (2 / 3))))
        o = optimism_boot(YS, SEARCH[search] if search in SEARCH else search, B, rng, m_out=mo)
        est = Shat - o
        lo, hi, lb = interval(est, se0)
        add("R3m", est, lo, hi, lb)
    # operational log predictor and closed form
    lp = log_predictor(YL, B, rng)
    meta.update(s=lp["s"], tau=lp["tau"], keff=lp["keff"], G_pred=lp["G_pred"], m0=lp["m0"])
    if "R4cf" in meth or "HybCF" in meth:
        est = Shat - lp["G_pred"]
        lo, hi, lb = interval(est, se0)
        add("R4cf", est, lo, hi, lb)
    if "R4cck" in meth:
        q, qa = maxt_quantiles(YL, 2000, rng, [0.95, 0.95])
        lb = Shat - q[0] * se0
        # two-sided simultaneous interval (max |t| at 95%)
        add("R4cck", Shat, Shat - qa[1] * se0, Shat + qa[1] * se0, lb)
    if "R4cp" in meth:
        k = int(round(Shat * n))
        lb = cp_lower(k, n, 0.05 / KL)
        lo = cp_lower(k, n, 0.025 / KL)
        hi = 1 - cp_lower(n - k, n, 0.025 / KL)
        add("R4cp", Shat, lo, hi, lb)
    if "R5" in meth:
        post, sd = eb_estimate(XL, n, cL)
        lo, hi, lb = interval(post, sd)
        add("R5", post, lo, hi, lb)
    if "R5p" in meth:
        post, sd = eb_paired(YL, cL)
        lo, hi, lb = interval(post, sd)
        add("R5p", post, lo, hi, lb)
    if "R6c" in meth or "R6h" in meth:
        xc, sg, L, U = cond_region(YL, cL)
        meta["cond"] = (xc, sg, L, U)
        _, qa = maxt_quantiles(YL, 4000, rng, [0.995, 0.995])
        meta["cb"] = qa[0]
    if "R2" in meth and n >= 2 * k_folds:
        idx = rng.permutation(n)
        folds = np.array_split(idx, k_folds)
        accs, ths, vs = [], [], []
        for f in folds:
            tr = np.setdiff1d(idx, f)
            cf = SEARCH[search](YS[tr], rng) if search in SEARCH else search(YS[tr], rng)
            accs.append(YS[f][:, cf])
            t_, v_ = theta_fn(cf)
            ths.append(t_); vs.append(v_)
        a = np.concatenate(accs)
        est = a.mean()
        lo, hi, lb = interval(est, se_acc(est, n))
        # R2 targets the mean accuracy of the fold winners (its own estimand); R2c scores the same
        # numbers against theta(c_hat) of the full-S winner.
        add("R2", est, lo, hi, lb, truth=(float(np.mean(ths)), float(np.mean(vs)) / k_folds))
        add("R2c", est, lo, hi, lb)
    if m > 0 and ("R1" in meth or "Hyb" in meth or "HybCF" in meth or "R7th" in meth):
        kM = YM[:, c].sum()
        pM, lo, hi = wilson(kM, m)
        lbm = cp_lower(int(kM), m, 0.05)
        if "R1" in meth:
            add("R1", kM / m, lo, hi, lbm)
        for name, base in (("Hyb", "R3"), ("HybCF", "R4cf")):
            if name in meth and base in out:
                w = n / (n + m)
                est = w * out[base][0] + (1 - w) * (kM / m)
                se = se_acc(est, n + m)
                a, b_, l_ = interval(est, se)
                add(name, est, a, b_, l_)
    if m > 0 and "R7th" in meth:
        cth, rep = thresholdout_select(YS, YM, rng)
        se = se_acc(rep, n)
        a, b_, l_ = interval(rep, se)
        add("R7th", rep, a, b_, l_, cidx=cth)
    if "R7lad" in meth:
        if vis is None:
            cl, rep = ladder_select(YS, rng)
        else:
            cl, rep = ladder_select(YL, rng, order=np.arange(KL))
            cl = int(vis[cl])
        se = se_acc(rep, n)
        a, b_, l_ = interval(rep, se)
        add("R7lad", rep, a, b_, l_, cidx=cl)
    return out, meta


def batch_R6(metas, outs, which=("R6c", "R6h")):
    """Fill in R6 methods for all replicates of a cell at once (vectorised root finding)."""
    ok = [i for i, mt in enumerate(metas) if "cond" in mt]
    if not ok:
        return
    x, sg, L, U = (np.array([metas[i]["cond"][j] for i in ok]) for j in range(4))
    cb = np.array([metas[i]["cb"] for i in ok])
    r = cond_inference_batch(x, sg, L, U, hybrid_c=cb)
    for j, i in enumerate(ok):
        c = metas[i]["c"]
        th, v = metas[i]["theta_T"], metas[i]["vT"]
        outs[i]["R6c"] = (float(r["med"][j]), float(r["lo"][j]), float(r["hi"][j]), float(r["lb"][j]), c, th, v)
        outs[i]["R6h"] = (float(r["med"][j]), float(r["hlo"][j]), float(r["hhi"][j]), float(r["lb"][j]), c, th, v)


# ----------------------------------------------------------------------------- cell summary
def _wilson_ci(k, n):
    c, lo, hi = wilson(k, n)
    return lo, hi


def summarise(outs, metas, method):
    """Cell summary of one method over replicates (truth noise handled both ways).

    cover: interval contains theta_T; cover_ntv: same after removing the variance of theta_T (Gaussian
    deconvolution of the report-minus-truth residual, see paper Sec. 4); lbcover: lower bound <= truth.
    Returns dict with value and (lo, hi) Monte-Carlo CIs."""
    rows = [o[method] for o in outs if method in o]
    if not rows:
        return None
    a = np.array(rows)
    est, lo, hi, lb, th, vT = a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 5], a[:, 6]
    R = len(a)
    r = est - th
    mr = r.mean()
    var_r = r.var(ddof=1) if R > 1 else 0.0
    kappa = np.sqrt(max(var_r - vT.mean(), 0.0) / var_r) if var_r > 0 else 1.0
    th_adj = est - (mr + kappa * (r - mr))
    d = dict(R=R)
    z = Z975
    d["bias"], d["bias_se"] = float(mr), float(r.std(ddof=1) / np.sqrt(R))
    d["bias_med"] = float(np.median(r))
    d["rmse"] = float(np.sqrt((r ** 2).mean()))
    d["rmse_ntv"] = float(np.sqrt(max((r ** 2).mean() - vT.mean(), 0.0)))
    d["width"] = float((hi - lo).mean())
    d["width_se"] = float((hi - lo).std(ddof=1) / np.sqrt(R))
    for name, ok in (("cover", (lo <= th) & (th <= hi)), ("cover_ntv", (lo <= th_adj) & (th_adj <= hi)),
                     ("lbcover", lb <= th), ("lbcover_ntv", lb <= th_adj)):
        k = int(ok.sum())
        d[name] = k / R
        d[name + "_lo"], d[name + "_hi"] = _wilson_ci(k, R)
    d["bias_ntv"] = float(mr)  # truth noise has mean zero: bias is unaffected
    d["est_mean"] = float(est.mean())
    d["theta_mean"] = float(th.mean())
    d["theta_se"] = float(th.std(ddof=1) / np.sqrt(R)) if R > 1 else 0.0
    return d
