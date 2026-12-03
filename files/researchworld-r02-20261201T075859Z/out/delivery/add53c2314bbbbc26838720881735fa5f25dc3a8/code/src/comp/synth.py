"""Synthetic oracle study: coverage, conditional coverage, oracle-relative efficiency."""
import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import betabinom
from . import geometry as G
from .dgp import DGP, Cell
from .scores import Context, ALL, family
from .conformal import conf_quantile, mondrian_quantiles, gcc_thresholds

ALPHA = 0.1


def method_thresholds(ctx, name, s_cal, yhat_te):
    """per-test-row threshold q for method `name` from calibration scores."""
    if name.endswith("_m"):
        g = ctx.groups(ctx._yh_cal)
        qs = mondrian_quantiles(s_cal, g, ALPHA, 3)
        return qs[ctx.groups(yhat_te)]
    if name.endswith("_gcc"):
        return gcc_thresholds(s_cal, ctx.gcc_features(ctx._yh_cal), ctx.gcc_features(yhat_te), ALPHA)
    return np.full(len(yhat_te), conf_quantile(s_cal, ALPHA))


def oracle_logvols(dgp, x1, M, rng, levels):
    """oracle region volumes at coverage `levels` (array, one per measure and level) for one x.
    threshold from first half of samples, volume from second half (no re-use)."""
    Y = dgp.sample_y_many(x1, M, rng)
    xx = np.repeat(x1[None], M, 0)
    lA = dgp.logf_A(xx, Y)
    lL = lA - G.log_jac_dy_dz(Y)
    h = M // 2
    out = {}
    for meas, lf in (("L", lL), ("A", lA)):
        t = np.sort(lf[:h])
        res = []
        for c in levels:
            k = int(np.clip(np.floor((1 - c) * h), 0, h - 1))
            thr = t[k]
            inn = lf[h:] >= thr
            res.append(logsumexp(-lf[h:][inn]) - np.log(h) if inn.any() else -np.inf)
        out[meas] = np.array(res)
    return out


def run_rep(cell: Cell, n_train=1500, n_cal=500, n_pool=20000, n_vx=60, m_cov=1500, m_orc=16000,
            names=ALL, seed=0, eps=0.0, do_vol=True, ntest_strata=True, mc_seed=None):
    dgp = DGP(cell)
    rng = np.random.default_rng(seed)
    D = cell.D
    X = dgp.sample_x(n_train, rng)
    Y = dgp.sample_y(X, rng)
    ctx = Context(D, eps=eps, seed=seed).fit(X, Y)
    Xc = dgp.sample_x(n_cal, rng)
    Yc = dgp.sample_y(Xc, rng)
    yh_c = ctx.predict(Xc)
    ctx._yh_cal = yh_c
    Xp = dgp.sample_x(n_pool, rng)
    Yp = dgp.sample_y(Xp, rng)
    yh_p = ctx.predict(Xp)
    if mc_seed is not None:  # same fit and pool, fresh Monte-Carlo draws for volumes/oracle (MC-error check)
        rng = np.random.default_rng([seed, mc_seed])
    # strata of the pool (observable)
    ent = G.entropy(yh_p)
    strata = {
        "minyhat": np.searchsorted(np.quantile(yh_p.min(1), [1 / 3, 2 / 3]), yh_p.min(1)),
        "entropy": np.searchsorted(np.quantile(ent, [1 / 3, 2 / 3]), ent),
        "x1": np.searchsorted(np.quantile(Xp[:, 0], [1 / 3, 2 / 3]), Xp[:, 0]),
        "class": yh_p.argmax(1) % 3 if D == 3 else np.minimum(yh_p.argmax(1), 2),
    }
    # volume subset
    vx = Xp[:n_vx]
    yh_v = yh_p[:n_vx]
    rows = []
    # oracle samples shared by all methods
    if do_vol:
        orc_samples = [dgp.sample_y_many(vx[i], m_cov, rng) for i in range(n_vx)]
        Yv = np.concatenate(orc_samples)
        Xv_rep = np.repeat(vx, m_cov, 0)
        yh_v_rep = np.repeat(yh_v, m_cov, 0)
    for name in names:
        s_cal = ctx.score(name, Xc, yh_c, Yc)
        q_p = method_thresholds(ctx, name, s_cal, yh_p)
        s_p = ctx.score(name, Xp, yh_p, Yp)
        cov = (s_p <= q_p)
        row = dict(method=name, family=family(name), cov=cov.mean(), q=np.median(q_p[np.isfinite(q_p)]) if np.isfinite(q_p).any() else np.inf)
        gaps = {}
        for k, st in strata.items():
            cs = np.array([cov[st == j].mean() for j in np.unique(st)])
            row[f"mincov_{k}"] = cs.min()
            row[f"gap_{k}"] = (1 - ALPHA) - cs.min()
        row["worst_gap"] = max(row[f"gap_{k}"] for k in strata)
        if do_vol:
            q_v = q_p[:n_vx]
            lv = ctx.logvol(name, vx, yh_v, q_v, rng)
            # true conditional coverage by MC
            s_v = ctx.score(name, Xv_rep, yh_v_rep, Yv)
            cx = (s_v <= np.repeat(q_v, m_cov)).reshape(n_vx, m_cov).mean(1)
            row["condcov_mean"], row["condcov_min"] = cx.mean(), cx.min()
            row["condcov_sd"] = cx.std()
            row["logvolL"] = np.median(lv["L"])
            row["logvolA"] = np.median(lv["A"][np.isfinite(lv["A"])]) if np.isfinite(lv["A"]).any() else np.inf
            row["frac_infA"] = np.mean(~np.isfinite(lv["A"]))
            row["logvolAd"] = np.median(lv["Ad"])  # Aitchison measure truncated to min(y) >= 1e-2
            row["ess"] = np.median(lv["ess"]) if "ess" in lv else np.nan
            row["condcov_q10"] = np.quantile(cx, 0.1)
            row["clip"] = np.mean(lv.get("clip", [np.nan]))
            row["_lvL"] = lv["L"]
            row["_lvA"] = lv["A"]
            row["_cx"] = cx
        rows.append(row)
    # oracle regret
    if do_vol and dgp.has_density():
        orc = []
        for i in range(n_vx):
            levels = np.array([1 - ALPHA] + [r["_cx"][i] for r in rows])
            orc.append(oracle_logvols(dgp, vx[i], m_orc, rng, levels))
        oL = np.array([o["L"] for o in orc])  # (n_vx, 1+nm)
        oA = np.array([o["A"] for o in orc])
        for j, r in enumerate(rows):
            for meas, o, lv in (("L", oL, r["_lvL"]), ("A", oA, r["_lvA"])):
                reg_nom = lv - o[:, 0]
                reg_match = lv - o[:, 1 + j]
                fin = np.isfinite(reg_nom)
                r[f"regret_{meas}"] = np.median(reg_nom) if fin.mean() > 0.5 else np.inf
                r[f"regret_{meas}_mean_finite"] = reg_nom[fin].mean() if fin.any() else np.nan
                # matched-coverage regret only where the oracle level is estimable (0.5 <= c_x <= 0.995)
                ok = (r["_cx"] >= 0.5) & (r["_cx"] <= 0.995)
                r["frac_matched_ok"] = ok.mean()
                fm = ok & np.isfinite(reg_match)
                r[f"regretM_{meas}"] = (np.median(reg_match[ok]) if (fm.sum() >= 5 and np.isfinite(reg_match[ok]).mean() > 0.5) else (np.inf if ok.sum() >= 5 and fm.sum() < 5 else np.nan))
                r[f"oracle_logvol_{meas}"] = np.median(o[:, 0])
    for r in rows:
        for k in ("_lvL", "_lvA", "_cx"):
            r.pop(k, None)
    df = pd.DataFrame(rows)
    df["family_noise"], df["D"], df["regime"], df["het"], df["n_cal"], df["seed"] = cell.family, D, cell.regime, cell.het, n_cal, seed
    return df


def coverage_band(cell: Cell, n_train=1500, n_cal=500, n_pool=200000, K=400, names=ALL, seed=0, eps=0.0):
    """C0 / P4: coverage over K calibration redraws with a fixed fitted predictor, against the exact null law.
    Given the calibration set, coverage ~ Beta(n+1-l, l), l = floor((n+1) alpha); the coverage observed on a
    finite pool of n_pool test points is Beta-binomial(n_pool, n+1-l, l).  Returns one row per method."""
    from scipy.stats import kstest
    dgp = DGP(cell)
    rng = np.random.default_rng(seed)
    X = dgp.sample_x(n_train, rng)
    Y = dgp.sample_y(X, rng)
    ctx = Context(cell.D, eps=eps, seed=seed).fit(X, Y)
    Xp = dgp.sample_x(n_pool, rng)
    Yp = dgp.sample_y(Xp, rng)
    yh_p = ctx.predict(Xp)
    Xc = dgp.sample_x(K * n_cal, rng)
    Yc = dgp.sample_y(Xc, rng)
    yh_c = ctx.predict(Xc)
    l = int(np.floor((n_cal + 1) * ALPHA))
    a_, b_ = n_cal + 1 - l, l
    gp = ctx.groups(yh_p)
    gc = ctx.groups(yh_c)
    rows = []
    for name in names:
        s_c = ctx.score(name, Xc, yh_c, Yc).reshape(K, n_cal)
        s_p = ctx.score(name, Xp, yh_p, Yp)
        mond = name.endswith("_m")
        covs = np.empty(K)
        for k in range(K):
            if mond:
                qs = mondrian_quantiles(s_c[k], gc[k * n_cal:(k + 1) * n_cal], ALPHA, 3)
                covs[k] = (s_p <= qs[gp]).mean()
            else:
                covs[k] = (s_p <= conf_quantile(s_c[k], ALPHA)).mean()
        row = dict(method=name, family=family(name), cov_mean=covs.mean(), cov_sd=covs.std(ddof=1),
                   n_cal=n_cal, K=K)
        if not mond:
            cnt = np.round(covs * n_pool).astype(int)
            u = betabinom.cdf(cnt - 1, n_pool, a_, b_) + 0.5 * betabinom.pmf(cnt, n_pool, a_, b_)
            row["ks_p"] = kstest(u, "uniform").pvalue
            row["frac_outside99"] = np.mean((u < 0.005) | (u > 0.995))
            row["theory_mean"] = a_ / (a_ + b_)
            row["theory_sd"] = np.sqrt(a_ * b_ / ((a_ + b_) ** 2 * (a_ + b_ + 1)) + 0.0)
        rows.append(row)
    df = pd.DataFrame(rows)
    df["family_noise"], df["D"], df["regime"], df["het"], df["seed"] = cell.family, cell.D, cell.regime, cell.het, seed
    return df
