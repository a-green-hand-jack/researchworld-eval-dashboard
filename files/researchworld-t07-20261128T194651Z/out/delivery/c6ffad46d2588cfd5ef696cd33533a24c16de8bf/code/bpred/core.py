"""One experiment cell: (benchmark, source/test split, n) x D design draws -> estimates of all methods.

Notation. U = all N items. Test model t has fixed outcomes y_t in {0,1}^N, target theta_t = mean(y_t).
Randomness is the design only.  Per draw:
  S1  : n1 items, simple random sample (pilot, observed exactly, shared by all test models)
  S2u : n2 items, simple random sample of U\\S1.  Sn = S1 u S2u is a simple random sample of n items;
        every single-phase random-subset method (random mean, regression, plug-in, AIPW) uses Sn.
  S2s : n2 items from U\\S1 with pi ~ sqrt(v_i) (+floor), v_i = source cross-fit residual^2  (shared design)
  S2t : per test model, pi ~ sqrt(h(g_t,i)) with g_t the phase-1 predictor (adaptive design)
  S2o : per test model, pi ~ |y_i - g_t,i| (oracle, uses the test model's own residuals; upper bound)
Two-phase estimator: theta = (1/N)[sum_{S1} y + sum_{U\\S1} g + sum_{S2} (y-g)/pi]  (g fitted on S1 only).
"""
import time
import numpy as np
from sklearn.linear_model import RidgeCV, Ridge
from . import predict as P
from .design import inclusion_probs, systematic_pps, srs, hajek_var_total

FLOORS = (0.2, 0.5)
NQ = 5          # difficulty bins of the v diagnostic
B_BOOT = 200    # bootstrap replicates for the bootstrap intervals
EB_L = float(np.log(2 / 0.10))   # ln(2/delta), delta = 0.10 (90% two-sided)


def two_phase(y, g, S1, S2, pi2, N):
    """returns theta_hat, Hajek variance estimate (design-based) and the n2 terms T_k = (n2/N) e_k/pi_k for one
    test model, so that theta_hat = c + mean_k T_k with c the part fixed by S1 and g."""
    mask = np.ones(N, bool); mask[S1] = False
    e = y[S2] - g[S2]
    th = (y[S1].sum() + g[mask].sum() + (e / pi2).sum()) / N
    return th, hajek_var_total(e, pi2) / N ** 2, (len(S2) / N) * e / pi2


def interval_fields(terms, f, rng):
    """terms (T,k): the estimator is c + mean_k terms; f = sampling fraction (finite-population correction).
    Returns, per test model, the bootstrap 5%/95% offsets from theta_hat (rescaled bootstrap: resample the k terms with
    replacement, shrink deviations by sqrt(1-f)) and the half-width of an empirical-Bernstein 90% interval
    (Maurer-Pontil, variance term with the finite-population factor, range = empirical range of the terms)."""
    T, k = terms.shape
    mu = terms.mean(1)
    idx = rng.integers(0, k, size=(B_BOOT, k))
    dev = np.sqrt(max(1 - f, 0.0)) * (terms[:, idx].mean(2) - mu[:, None])          # (T,B)
    lo, hi = np.percentile(dev, [5, 95], axis=1)
    s2 = terms.var(1, ddof=1)
    rng_t = terms.max(1) - terms.min(1)
    eb = np.sqrt(2 * s2 * max(1 - f, 0.0) * EB_L / k) + 7 * rng_t * EB_L / (3 * (k - 1))
    return lo, hi, eb


def plugin(Y, G, S, N):
    """Y (T,N) outcomes, G (N,T) predictions; observed on S exactly, predicted elsewhere."""
    mask = np.ones(N, bool); mask[S] = False
    return (Y[:, S].sum(1) + G[mask].sum(0)) / N


def fit_g(pred, Y, S, Kfull=None):
    """hyper-parameters picked by source cross-fit mse; returns G (N,T) for the test models, cv dict, h index."""
    cv = pred.cv(S) if Kfull is None else pred.cv(S, Kfull)
    h = int(np.argmin(cv["mse"]))
    G = pred.fit(S, Y, h) if Kfull is None else pred.fit(S, Y, h, Kfull)
    return G, cv, h


def stratified_s1(d_src, n1, rng):
    """one random item from each of n1 strata of equal size along source difficulty (random tie-breaking)."""
    order = np.argsort(d_src + 1e-9 * rng.random(len(d_src)))
    return np.sort(np.array([rng.choice(c) for c in np.array_split(order, n1)]))


def crossfit_est(pred, Y, Sn, h, G_full, K, rng, N):
    """single-phase cross-fitted AIPW on the uniform sample Sn: mean_U g_full + mean_S (y - g^{(-k)}).
    returns theta (T,), variance estimate (T,) with finite-population correction."""
    n = len(Sn); T = Y.shape[0]
    folds = np.array_split(rng.permutation(n), min(K, n))
    res = np.zeros((T, n))
    for f in folds:
        keep = np.setdiff1d(np.arange(n), f)
        Gk = pred.fit(Sn[keep], Y, h)
        res[:, f] = Y[:, Sn[f]] - Gk[Sn[f]].T
    th = G_full.mean(0) + res.mean(1)
    var = (1 - n / N) * res.var(1, ddof=1) / n
    return th, var, res


def run_cell(A, Y, n, D, seed, pred="ridge", n1_frac=0.5, s1_arm="uniform", floors=FLOORS, nfold=10,
             baselines=True, K_cf=5, log=None):
    """A: (Ms,N) source matrix; Y: (T,N) test matrix. Returns dict name -> (D,T) arrays."""
    Ms, N = A.shape; T = Y.shape[0]
    theta = Y.mean(1)
    n1 = max(2, int(round(n * n1_frac))); n2 = n - n1
    out = {}
    cv_rng = np.random.default_rng([seed, 999])
    folds = P.make_folds(Ms, nfold, cv_rng)
    predictor = {"ridge": P.RidgePred, "lr": P.LowRankLogit, "auto": P.AutoPred}[pred](A, folds)
    d_src = A.mean(0)

    def put(name, d, vals):
        if name not in out:
            out[name] = np.full((D, T), np.nan, np.float32)
        out[name][d] = vals

    t0 = time.time()
    S1_fixed = P.dopt_items(A, n1) if s1_arm == "dopt" else None
    def put_int(name, d, th, terms, f):
        lo, hi, eb = interval_fields(terms, f, rng_bs)
        put(name + "_bslo", d, lo); put(name + "_bshi", d, hi); put(name + "_eb", d, eb)
    for d in range(D):
        rng = np.random.default_rng([seed, d])
        rng_bs = np.random.default_rng([seed, d, 1])
        perm = rng.permutation(N)
        Sn = np.sort(perm[:n])
        S1u = np.sort(perm[:n1]); S2u_raw = perm[n1:n]
        if s1_arm == "uniform":
            S1 = S1u
        elif s1_arm == "strat":
            S1 = stratified_s1(d_src, n1, rng)
        else:
            S1 = S1_fixed
        pool = np.setdiff1d(np.arange(N), S1); Np = len(pool)
        S2u = np.sort(S2u_raw) if s1_arm == "uniform" else np.sort(rng.choice(pool, n2, replace=False))
        # ---- single-phase methods on the uniform n items ----
        if baselines:
            put("rand_mean", d, Y[:, Sn].mean(1))
            put_int("rand_mean", d, None, Y[:, Sn], n / N)
            put("rand_mean_var", d, (1 - n / N) * Y[:, Sn].var(1, ddof=1) / n)
            put("model_only", d, np.full(T, A.mean()))
            rg = RidgeCV().fit(A[:, Sn], A.mean(1)); put("reg_learn", d, rg.predict(Y[:, Sn]))
            rest = np.setdiff1d(np.arange(N), Sn)             # published AIPW (benchpred/aipw.py)
            xtr, xte = A[:, Sn].T, A[:, rest].T
            r = Ridge(alpha=10).fit(xtr, Y[:, Sn].T)
            ptr, pte = r.predict(xtr), r.predict(xte)
            put("aipw_bp", d, (Y[:, Sn].T - ptr).mean(0) / (1 + n / len(rest)) + pte.mean(0))
        Gn, cvn, hn = fit_g(predictor, Y, Sn)
        put("plugin_n", d, plugin(Y, Gn, Sn, N))
        th, var, res = crossfit_est(predictor, Y, Sn, hn, Gn, K_cf, rng, N)
        put("crossfit_n", d, th); put("crossfit_n_var", d, var); put_int("crossfit_n", d, th, res, n / N)
        # ---- phase 1: predictor from S1 ----
        G, cv, h = fit_g(predictor, Y, S1)
        put("hyper_idx", d, np.full(T, h + 100 * cv.get("cls", 0)))
        put("plugin_n1", d, plugin(Y, G, S1, N))
        v = cv["sq"][h][pool]
        hc = P.calib_curve(cv["cal_sum"][h], cv["cal_cnt"][h])
        pi_u = np.full(n2, n2 / Np); f2 = n2 / Np
        th = np.empty(T); var = np.empty(T); tm = np.empty((T, n2))
        for t in range(T):
            th[t], var[t], tm[t] = two_phase(Y[t], G[:, t], S1, S2u, pi_u, N)
        put("tp_uniform", d, th); put("tp_uniform_var", d, var); put_int("tp_uniform", d, th, tm, f2)
        w_s = np.sqrt(v)
        for fa in floors:
            pi_p = inclusion_probs(w_s, n2, fa)
            S2s = pool[systematic_pps(pi_p, rng)]
            pi_s = pi_p[np.searchsorted(pool, S2s)]
            for t in range(T):
                th[t], var[t], tm[t] = two_phase(Y[t], G[:, t], S1, S2s, pi_s, N)
            put(f"tp_shared_a{fa}", d, th); put(f"tp_shared_a{fa}_var", d, var); put_int(f"tp_shared_a{fa}", d, th, tm, f2)
        for fa in floors:
            tha = np.empty(T); vara = np.empty(T); tho = np.empty(T); varo = np.empty(T); tma = np.empty((T, n2))
            for t in range(T):
                g = G[pool, t]
                b = np.minimum((g * P.NB).astype(int), P.NB - 1)
                pi_p = inclusion_probs(np.sqrt(hc[b]), n2, fa)
                S2 = pool[systematic_pps(pi_p, rng)]
                tha[t], vara[t], tma[t] = two_phase(Y[t], G[:, t], S1, S2, pi_p[np.searchsorted(pool, S2)], N)
                r = np.abs(Y[t, pool] - g)
                pi_o = inclusion_probs(r, n2, fa)
                S2 = pool[systematic_pps(pi_o, rng)]
                tho[t], varo[t], _ = two_phase(Y[t], G[:, t], S1, S2, pi_o[np.searchsorted(pool, S2)], N)
            put(f"tp_adapt_a{fa}", d, tha); put(f"tp_adapt_a{fa}_var", d, vara); put_int(f"tp_adapt_a{fa}", d, tha, tma, f2)
            put(f"tp_oracle_a{fa}", d, tho); put(f"tp_oracle_a{fa}_var", d, varo)
        headroom_and_diag(put, d, Y, G, pool, v, w_s, n2, Np, d_src, floors)
        if log and d % 20 == 0:
            print(f"  draw {d}/{D} {time.time()-t0:.0f}s", file=log, flush=True)
    out["theta"] = theta.astype(np.float32)
    return out


def headroom_and_diag(put, d, Y, G, pool, v, w_s, n2, Np, d_src, floors):
    """Analytic Poisson-form design variances (N^2 Var = sum_{pool} r^2 (1/pi - 1)) at the SAME predictor g for uniform,
    source-derived and oracle pi, the gate ratios, and the v_i diagnostic by source-difficulty quintile."""
    R2 = (Y[:, pool] - G[pool].T) ** 2
    pu = n2 / Np
    put("hr_var_uniform", d, (R2 * (1 / pu - 1)).sum(1))
    for fa in floors:
        pi_p = inclusion_probs(w_s, n2, fa)
        put(f"hr_var_shared_a{fa}", d, (R2 * (1 / pi_p - 1)).sum(1))
    put("hr_ratio_src", d, np.full(len(Y), v.mean() / (np.sqrt(v).mean() ** 2)))
    ra = np.sqrt(R2)
    put("hr_ratio_oracle", d, R2.mean(1) / np.maximum(ra.mean(1) ** 2, 1e-12))
    for fa in floors:
        pi_o = np.stack([inclusion_probs(ra[t], n2, fa) for t in range(len(Y))])
        put(f"hr_var_oracle_a{fa}", d, (R2 * (1 / pi_o - 1)).sum(1))
    rank = np.argsort(np.argsort(d_src[pool], kind="stable"), kind="stable")
    dq = rank * NQ // len(pool)
    for q in range(NQ):
        put(f"dg_v_src_q{q}", d, np.full(len(Y), v[dq == q].mean()))
        put(f"dg_r2_test_q{q}", d, R2[:, dq == q].mean(1))


def run_cell_src(A, Y, n, D, seed, floors=FLOORS, log=None):
    """n1 = 0 arm: g_i = mean of the source models' outcomes on item i (no test-model data used to fit), S1 empty.
    v_i = leave-one-model-out squared residual of that g, estimated on the source models.
    Estimators: difference estimator with uniform pi, shared pi ~ sqrt(v) (+floor), oracle pi ~ |y - g|."""
    Ms, N = A.shape; T = Y.shape[0]
    theta = Y.mean(1)
    cs = A.sum(0)
    g_item = (cs / Ms).astype(np.float64)
    loo = (cs[None] - A) / (Ms - 1)
    v_all = ((A - loo) ** 2).mean(0)
    G = np.repeat(g_item[:, None], T, axis=1).astype(np.float32)
    d_src = A.mean(0)
    out = {}
    def put(name, d, vals):
        if name not in out:
            out[name] = np.full((D, T), np.nan, np.float32)
        out[name][d] = vals
    S1 = np.array([], dtype=int); pool = np.arange(N); w_s = np.sqrt(v_all)
    for d in range(D):
        rng = np.random.default_rng([seed, d]); rng_bs = np.random.default_rng([seed, d, 1])
        th = np.empty(T); var = np.empty(T); tm = np.empty((T, n))
        S2 = np.sort(rng.permutation(N)[:n]); pi_u = np.full(n, n / N)
        for t in range(T):
            th[t], var[t], tm[t] = two_phase(Y[t], G[:, t], S1, S2, pi_u, N)
        put("tp_uniform", d, th); put("tp_uniform_var", d, var)
        lo, hi, eb = interval_fields(tm, n / N, rng_bs); put("tp_uniform_bslo", d, lo); put("tp_uniform_bshi", d, hi); put("tp_uniform_eb", d, eb)
        for fa in floors:
            pi_p = inclusion_probs(w_s, n, fa)
            S2 = systematic_pps(pi_p, rng)
            for t in range(T):
                th[t], var[t], tm[t] = two_phase(Y[t], G[:, t], S1, S2, pi_p[S2], N)
            put(f"tp_shared_a{fa}", d, th); put(f"tp_shared_a{fa}_var", d, var)
            lo, hi, eb = interval_fields(tm, n / N, rng_bs)
            put(f"tp_shared_a{fa}_bslo", d, lo); put(f"tp_shared_a{fa}_bshi", d, hi); put(f"tp_shared_a{fa}_eb", d, eb)
            tho = np.empty(T); varo = np.empty(T)
            for t in range(T):
                pi_o = inclusion_probs(np.abs(Y[t] - G[:, t]), n, fa)
                S2o = systematic_pps(pi_o, rng)
                tho[t], varo[t], _ = two_phase(Y[t], G[:, t], S1, S2o, pi_o[S2o], N)
            put(f"tp_oracle_a{fa}", d, tho); put(f"tp_oracle_a{fa}_var", d, varo)
        headroom_and_diag(put, d, Y, G, pool, v_all, w_s, n, N, d_src, floors)
    out["theta"] = theta.astype(np.float32)
    return out
