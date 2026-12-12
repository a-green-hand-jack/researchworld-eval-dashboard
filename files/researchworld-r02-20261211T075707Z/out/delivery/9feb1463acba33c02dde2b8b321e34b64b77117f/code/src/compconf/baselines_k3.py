"""Region baselines on the K = 3 continuous generators (DESIGN.md addendum D, part 2).

The data of a replication are drawn exactly as in `sim.run_rep` (same seed => same generator, training, scale-fit, calibration and test
sets, same test responses); only the volume / oracle draws that follow are new (an independent generator stream `default_rng([seed, 7])`).
Methods, all split-conformal on the calibration set at level alpha, no randomisation (continuous scores):
  lam0, lam05, lam1   raw power-lambda ball (the main grid's `raw` variant)
  ell                 Messoudi-type ellipsoid: Mahalanobis norm of z_1(y) - z_1(yhat) under the residual covariance of the scale-fit set
  box_bonf            per-coordinate absolute-residual intervals, conformal level alpha/K per coordinate (Bonferroni), region = box intersect simplex
  cqr_bonf            per-coordinate conformalised quantile regression (Romano et al. 2019) at level alpha/K per coordinate (base quantiles alpha/(2K),
                      1 - alpha/(2K); gradient-boosted quantile regression, 100 trees, depth 2, trained on the training set), region = box intersect simplex
Efficiency = log vol_m(region) - log vol_m(oracle HPD region of the mass the region really has at x) (mass-matched), and against the
nominal oracle of mass 1 - alpha; m in {0, 1/2, 1}; the oracle and the importance sampler are those of `sim.run_rep`."""
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from .geometry import zmap, log_measure
from .generators import make_generator, feature_sampler
from .predictor import FracLogit
from .conformal import Calib
from .volume import SimplexIS, M0_FLOOR
from .sim import dist, MEAS

METHODS = ("lam0", "lam05", "lam1", "ell", "box_bonf", "cqr_bonf")
LAM = {"lam0": 0.0, "lam05": 0.5, "lam1": 1.0}


class Ell:
    """Same definition as real.Ell (kept here to avoid importing the real-data module)."""

    def __init__(self, Y, Yh):
        R = zmap(Y, 1.0) - zmap(Yh, 1.0)
        S = np.cov(R.T) + 1e-8 * np.eye(R.shape[1]) * max(np.trace(np.cov(R.T)), 1e-12)
        self.L = np.linalg.cholesky(S)

    def dist(self, Y, Yh):
        R = zmap(Y, 1.0) - zmap(Yh, 1.0)
        return np.linalg.norm(np.linalg.solve(self.L, R.T).T, axis=1)


def run_rep_baselines(regime, n_cal, seed, alpha=0.1, n_train=500, n_cx=2000, m_y=5, n_vol=50, M=20000, n_or=10000, floor=1e-3):
    rng = np.random.default_rng(seed)
    K, d = regime["K"], regime["d"]
    gen = make_generator(regime["kind"], regime["theta"], K, d, seed)
    b_real = float((gen.sample(feature_sampler(d, rng, 5000), rng).min(1) < 0.01).mean())
    sample = lambda n: (lambda X: (X, gen.sample(X, rng)))(feature_sampler(d, rng, n))
    Xtr, Ytr = sample(n_train)
    pred = FracLogit().fit(Xtr, Ytr)
    Xs, Ys = sample(n_cal)
    Xc, Yc = sample(n_cal)
    Xt = feature_sampler(d, rng, n_cx)
    Xte = np.repeat(Xt, m_y, axis=0)
    Yte = gen.sample(Xte, rng)
    # ---- from here on a separate stream (the draws of sim.run_rep that follow are not reproduced)
    rng = np.random.default_rng([seed, 7])
    Yh_s, Yh_c, Yh_t = pred.predict(Xs), pred.predict(Xc), pred.predict(Xt)
    Yh_te = np.repeat(Yh_t, m_y, axis=0)
    ell = Ell(Ys, Yh_s)
    ix_te = np.repeat(np.arange(n_cx), m_y)

    # per-coordinate quantile regressions (CQR): base quantiles alpha/(2K) and 1 - alpha/(2K)
    aj = alpha / K
    qlo_t, qhi_t = np.empty((n_cx, K)), np.empty((n_cx, K))
    qlo_c, qhi_c = np.empty((n_cal, K)), np.empty((n_cal, K))
    for j in range(K):
        for a, (dt, dc) in ((aj / 2, (qlo_t, qlo_c)), (1 - aj / 2, (qhi_t, qhi_c))):
            m = GradientBoostingRegressor(loss="quantile", alpha=a, n_estimators=100, max_depth=2, learning_rate=0.1, random_state=seed % 2 ** 31)
            m.fit(Xtr, Ytr[:, j])
            dt[:, j], dc[:, j] = m.predict(Xt), m.predict(Xc)

    # calibration of every method; region membership member[m](Y, ix) with ix the index of the test x (Y: (n, K), ix: (n,))
    member = {}
    for name, lam in LAM.items():
        q = Calib(dist(Yc, Yh_c, lam, floor), rng.random(n_cal), alpha, False).qs
        member[name] = (lambda q, lam: lambda Y, ix: dist(Y, Yh_t[ix], lam, floor) <= q)(q, lam)
    q = Calib(ell.dist(Yc, Yh_c), rng.random(n_cal), alpha, False).qs
    member["ell"] = lambda Y, ix: ell.dist(Y, Yh_t[ix]) <= q
    qb = np.array([Calib(np.abs(Yc[:, j] - Yh_c[:, j]), rng.random(n_cal), aj, False).qs for j in range(K)])
    member["box_bonf"] = lambda Y, ix: (np.abs(Y - Yh_t[ix]) <= qb).all(1)
    Ec = np.maximum(qlo_c - Yc, Yc - qhi_c)
    qc = np.array([Calib(Ec[:, j], rng.random(n_cal), aj, False).qs for j in range(K)])
    member["cqr_bonf"] = lambda Y, ix: ((Y >= qlo_t[ix] - qc) & (Y <= qhi_t[ix] + qc)).all(1)

    out = []
    for name in METHODS:
        hit = member[name](Yte, ix_te).reshape(n_cx, m_y)
        out.append({"method": name, "cov": float(hit.mean()), "cov_se": float(hit.mean(1).std() / np.sqrt(n_cx)),
                    "cov_xmin": float(hit.mean(1).min())})

    acc = {(k, m): [] for k in METHODS for m in MEAS}
    eff = {(k, m): [] for k in METHODS for m in MEAS}
    effn = {(k, m): [] for k in METHODS for m in MEAS}
    fail = {(k, m): [] for k in METHODS for m in MEAS}
    covx = {k: [] for k in METHODS}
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
            if m == 0:
                vd = np.where(Yf.min(1) >= M0_FLOOR, vd, -np.inf)
            vi = logf - log_measure(IS.P, m)
            w = np.exp(IS.logw(m)) * (IS.interior if m == 0 else 1.0)
            o = np.argsort(vi)
            orc[m] = (np.sort(vd), vi[o], np.cumsum(w[o][::-1])[::-1] / M)

        def orac_logvol(m, c):
            vds, vis, suf = orc[m]
            kk = int(np.ceil(min(c, 1 - 1.0 / n_or) * n_or))
            if kk < 1 or kk > np.isfinite(vds).sum():
                return np.nan
            t = vds[n_or - kk]
            idx = np.searchsorted(vis, t, side="left")
            return np.log(suf[idx]) if idx < M and suf[idx] > 0 else np.nan

        o_nom = {m: orac_logvol(m, 1 - alpha) for m in MEAS}
        ii_is, ii_dr = np.full(M, i), np.full(n_or, i)
        for k in METHODS:
            ind = member[k](IS.P, ii_is)
            cx = float(member[k](Yf, ii_dr).mean())
            covx[k].append(cx)
            for m in MEAS:
                vol, ess, rse = IS.volume(ind, m)
                lv = np.log(vol) if vol > 0 else np.nan
                acc[(k, m)].append(lv)
                eff[(k, m)].append(lv - orac_logvol(m, cx))
                effn[(k, m)].append(lv - o_nom[m])
                fail[(k, m)].append(float(ess < 100 or rse > 0.05))
    for row in out:
        k = row["method"]
        for m in MEAS:
            row[f"logvol_m{m}"] = np.nanmean(acc[(k, m)])
            row[f"logeff_m{m}"] = np.nanmean(eff[(k, m)])
            row[f"logeff_nom_m{m}"] = np.nanmean(effn[(k, m)])
            row[f"n_eff_m{m}"] = int(np.isfinite(eff[(k, m)]).sum())
            row[f"vol_fail_m{m}"] = float(np.mean(fail[(k, m)]))
        row["cov_vol_x"] = float(np.mean(covx[k]))
        row.update(dict(kind=regime["kind"], theta=regime["theta"], b=regime["b"], K=K, n_cal=n_cal, seed=seed, regime=regime["name"],
                        b_real=b_real, alpha=alpha, n_train=n_train, floor=floor))
    return out
