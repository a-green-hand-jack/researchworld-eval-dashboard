"""One replication of the continuous-target simulation: all scores/scales/calibration schemes on identical data."""
import numpy as np
from .geometry import zmap, hell_dist, log_measure, ball_volume
from .generators import make_generator, feature_sampler
from .predictor import FracLogit
from .conformal import Calib
from .volume import SimplexIS, M0_FLOOR

LAMS = (0.0, 0.25, 0.5, 0.75, 1.0)
GEOMS = LAMS + ("hell",)
MEAS = (0.0, 0.5, 1.0)
VARIANTS = ("raw", "raw2x", "norm", "onorm", "mond")
ENT_CUTS = (0.5, 0.8)
PROX = 0.05


def dist(Y, Yhat, g, floor):
    if g == "hell":
        return hell_dist(Y, Yhat)
    return np.linalg.norm(zmap(Y, g, floor) - zmap(Yhat, g, floor), axis=-1)


def rel_entropy(P):
    K = P.shape[1]
    return -(P * np.log(np.maximum(P, 1e-300))).sum(1) / np.log(K)


def slab_ids(Yhat):
    K = Yhat.shape[1]
    H = rel_entropy(Yhat)
    ent = np.digitize(H, ENT_CUTS)  # 0,1,2
    prox = (Yhat.min(1) >= PROX).astype(int)  # 0 near boundary, 1 interior
    arg = Yhat.argmax(1)
    return {"ent": (ent, 3), "prox": (prox, 2), "arg": (arg, K)}


def _fit_scale(X, r):
    Z = np.hstack([np.ones((len(X), 1)), X])
    beta, *_ = np.linalg.lstsq(Z, np.log(np.maximum(r, 1e-12)), rcond=None)
    return beta


def _scale(beta, X):
    return np.exp(np.hstack([np.ones((len(X), 1)), X]) @ beta)


def run_rep(regime, n_cal, seed, alpha=0.1, n_train=500, n_cx=2000, m_y=5, n_vol=50, M=20000, n_or=10000,
            m_sig=200, floor=1e-3, geoms=GEOMS):
    rng = np.random.default_rng(seed)
    K, d = regime["K"], regime["d"]
    gen_seed = seed if regime.get("gen_seed", "rep") == "rep" else regime["gen_seed"]
    gen = make_generator(regime["kind"], regime["theta"], K, d, gen_seed)
    b_real = float((gen.sample(feature_sampler(d, rng, 5000), rng).min(1) < 0.01).mean())
    sample = lambda n: (lambda X: (X, gen.sample(X, rng)))(feature_sampler(d, rng, n))
    Xtr, Ytr = sample(n_train)
    pred = FracLogit().fit(Xtr, Ytr)
    Xs, Ys = sample(n_cal)       # scale-fit set (also extra calibration data for raw2x)
    Xc, Yc = sample(n_cal)       # calibration set
    Xt = feature_sampler(d, rng, n_cx)
    Xte = np.repeat(Xt, m_y, axis=0)
    Yte = gen.sample(Xte, rng)
    Yh_s, Yh_c, Yh_t = pred.predict(Xs), pred.predict(Xc), pred.predict(Xt)
    Yh_te = np.repeat(Yh_t, m_y, axis=0)
    slabs = slab_ids(Yh_t)
    # Mondrian bins on predicted relative entropy (3 bins by calibration terciles)
    Hc = rel_entropy(Yh_c)
    cuts = np.quantile(Hc, [1 / 3, 2 / 3])
    bin_c, bin_t = np.digitize(Hc, cuts), np.digitize(rel_entropy(Yh_t), cuts)

    # oracle scale sigma_or(x): sqrt of E d^2 | x, by common-draw Monte Carlo (m_sig draws per x)
    Yr_c = gen.sample(np.repeat(Xc, m_sig, axis=0), rng)   # common draws for all geometries
    Yr_t = gen.sample(np.repeat(Xt, m_sig, axis=0), rng)

    def oracle_scale(Yr, Yh, g):
        dd = dist(Yr, np.repeat(Yh, m_sig, axis=0), g, floor).reshape(len(Yh), m_sig)
        return np.sqrt((dd ** 2).mean(1))

    out = []
    R_all, rc_info = {}, {}
    vol_ids = np.arange(n_vol)
    for g in geoms:
        r_s, r_c = dist(Ys, Yh_s, g, floor), dist(Yc, Yh_c, g, floor)
        beta = _fit_scale(Xs, r_s)
        sig_c, sig_t = _scale(beta, Xc), _scale(beta, Xt)
        osig_c, osig_t = oracle_scale(Yr_c, Yh_c, g), oracle_scale(Yr_t, Yh_t, g)
        R = {}
        qs = {}
        cal = Calib(r_c, rng.random(n_cal), alpha, False); qs["raw"] = cal.qs; R["raw"] = np.full(n_cx, cal.qs)
        cal = Calib(np.concatenate([r_s, r_c]), rng.random(2 * n_cal), alpha, False); R["raw2x"] = np.full(n_cx, cal.qs)
        cal = Calib(r_c / sig_c, rng.random(n_cal), alpha, False); R["norm"] = cal.qs * sig_t
        cal = Calib(r_c / osig_c, rng.random(n_cal), alpha, False); R["onorm"] = cal.qs * osig_t
        Rm = np.empty(n_cx)
        for b in range(3):
            cal = Calib(r_c[bin_c == b], rng.random((bin_c == b).sum()), alpha, False)
            Rm[bin_t == b] = cal.qs
        R["mond"] = Rm
        d_te = dist(Yte, Yh_te, g, floor)
        for v in VARIANTS:
            hit = (d_te.reshape(n_cx, m_y) <= R[v][:, None])
            cx = hit.mean(1)
            row = {"geom": str(g), "variant": v, "cov": hit.mean(), "cov_se": float(cx.std() / np.sqrt(n_cx))}
            for name, (ids, nb) in slabs.items():
                for b in range(nb):
                    sel = ids == b
                    row[f"cov_{name}{b}"] = cx[sel].mean() if sel.any() else np.nan
                    row[f"n_{name}{b}"] = int(sel.sum())
            row["cov_xmin"] = cx.min()
            row["R_mean"] = float(np.mean(R[v][np.isfinite(R[v])])) if np.isfinite(R[v]).any() else np.nan
            out.append(row)
        R_all[g] = R

    # volumes (importance sampling) for the first n_vol test x's; oracle = HPD region of mass equal to the method's own
    # true conditional coverage at x (like for like), and of nominal mass 1-alpha
    keys = [(str(g), v) for g in geoms for v in VARIANTS]
    acc = {(k, m): [] for k in keys for m in MEAS}
    eff = {(k, m): [] for k in keys for m in MEAS}
    effn = {(k, m): [] for k in keys for m in MEAS}
    fail = {(k, m): [] for k in keys for m in MEAS}
    covx = {k: [] for k in keys}
    leak = {k: [] for k in keys}
    ess_log = {"is": [], "or": []}
    nan_or = {m: 0 for m in MEAS}
    for i in range(n_vol):
        IS = SimplexIS(Yh_t[i], M, rng)
        Xi = np.repeat(Xt[i:i + 1], M, axis=0)
        logf = gen.logpdf(IS.P, Xi)
        Xd = np.repeat(Xt[i:i + 1], n_or, axis=0)
        Yf = gen.sample(Xd, rng)
        logf_draw = gen.logpdf(Yf, Xd)
        orc = {}
        for m in MEAS:
            vd = logf_draw - log_measure(Yf, m)
            if m == 0:  # m_0 truncated to {min p >= M0_FLOOR}; draws outside lie in no region
                vd = np.where(Yf.min(1) >= M0_FLOOR, vd, -np.inf)
            vi = logf - log_measure(IS.P, m)
            w = np.exp(IS.logw(m)) * (IS.interior if m == 0 else 1.0)
            o = np.argsort(vi)
            orc[m] = (np.sort(vd), vi[o], np.cumsum(w[o][::-1])[::-1] / M)

        def orac_logvol(m, c):
            vds, vis, suf = orc[m]
            kk = int(np.ceil(min(c, 1 - 1.0 / n_or) * n_or))
            if kk < 1 or kk > np.isfinite(vds).sum():  # kk < 1: the region has (estimated) true mass 0, no oracle of equal mass
                return np.nan
            t = vds[n_or - kk]
            idx = np.searchsorted(vis, t, side="left")
            return np.log(suf[idx]) if idx < M and suf[idx] > 0 else np.nan

        o_nom = {m: orac_logvol(m, 1 - alpha) for m in MEAS}
        for m in MEAS:
            nan_or[m] += int(np.isnan(o_nom[m]))
        for g in geoms:
            dd_is = dist(IS.P, np.broadcast_to(Yh_t[i], IS.P.shape), g, floor)
            dd_dr = dist(Yf, np.broadcast_to(Yh_t[i], Yf.shape), g, floor)
            for v in VARIANTS:
                Rv = R_all[g][v][i]
                k = (str(g), v)
                ind = dd_is <= Rv
                cx = float((dd_dr <= Rv).mean())
                covx[k].append(cx)
                for m in MEAS:
                    vol, ess, rse = IS.volume(ind, m)
                    lv = np.log(vol) if vol > 0 else np.nan
                    acc[(k, m)].append(lv)
                    eff[(k, m)].append(lv - orac_logvol(m, cx))
                    effn[(k, m)].append(lv - o_nom[m])
                    fail[(k, m)].append(float(ess < 100 or rse > 0.05))
                    if vol > 0:
                        ess_log["is"].append(ess)
                if g != "hell" and g in (0.5, 1.0) and np.isfinite(Rv):
                    vol_own, _, _ = IS.volume(ind, g)
                    leak[k].append(1.0 - vol_own / ball_volume(Rv, K - 1))
        ess_log["or"].append(IS.volume(np.ones(M, bool), 0.5)[1])
    for row in out:
        k = (row["geom"], row["variant"])
        for m in MEAS:
            row[f"logvol_m{m}"] = np.nanmean(acc[(k, m)])
            row[f"logeff_m{m}"] = np.nanmean(eff[(k, m)])
            row[f"logeff_nom_m{m}"] = np.nanmean(effn[(k, m)])
            row[f"logeff_sd_m{m}"] = np.nanstd(eff[(k, m)])
            row[f"n_eff_m{m}"] = int(np.isfinite(eff[(k, m)]).sum())
            row[f"vol_fail_m{m}"] = float(np.mean(fail[(k, m)]))
        row["cov_vol_x"] = float(np.mean(covx[k]))
        lk = leak.get(k, [])
        row["leak"] = float(np.mean(lk)) if lk else np.nan
    for row in out:
        row.update(dict(kind=regime["kind"], theta=regime["theta"], b=regime["b"], K=K, n_cal=n_cal, seed=seed,
                        regime=regime["name"], b_real=b_real, ess_is_q05=np.quantile(ess_log["is"], 0.05), ess_is_med=np.median(ess_log["is"]),
                        n_or_nan_m0=nan_or[0.0], n_or_nan_m05=nan_or[0.5], n_or_nan_m1=nan_or[1.0], alpha=alpha,
                        n_train=n_train, floor=floor))
    return out
