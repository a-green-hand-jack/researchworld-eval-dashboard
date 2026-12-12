"""C6 (DESIGN.md addendum C): the no-conformal logistic-normal predictive region and its conformalised version.

One replication re-draws exactly the data of `sim.run_rep` (same seed => same generator draw, training, scale-fit,
calibration and test sets; the random-number stream is consumed in the same order up to the test draws) and compares, on the
same test points,
  nominal_ellipsoid   HPD region of the fitted predictive logistic-normal law: centre ilr(yhat(x)), covariance S = pooled
                      residual covariance of ilr(y) - ilr(yhat) on the training set, cut-off chi2_{K-1}(1-alpha). No calibration set.
  conf_mahalanobis    the same score sqrt((w - w_hat)' S^-1 (w - w_hat)) split-calibrated on the calibration set (the density score
                      of the fitted law; ties have probability 0)
  conf_lam0_raw       the main run's lambda = 0 raw score (validation: equals the main run's coverage).
Zeros: values below `floor` are raised to `floor` and renormalised before the log-ratio (as the lambda = 0 score).
Sizes are the analytic m_0 volumes (Lebesgue measure in z_0 = ilr/K coordinates) of the full ellipsoid, not truncated to the
simplex: the same measure for all three methods, a descriptive size, not an efficiency."""
import numpy as np
from scipy import stats, special
from .geometry import helmert, zmap
from .generators import make_generator, feature_sampler
from .predictor import FracLogit
from .conformal import Calib
from .sim import slab_ids, dist


def _ilr(P, floor):
    Q = np.maximum(np.asarray(P, float), floor)
    Q = Q / Q.sum(-1, keepdims=True)
    return np.log(Q) @ helmert(Q.shape[-1]).T


def _log_ball(m):
    return 0.5 * m * np.log(np.pi) - special.gammaln(0.5 * m + 1)


def run_rep_nocf(regime, n_cal, seed, alpha=0.1, n_train=500, n_cx=2000, m_y=5, floor=1e-3):
    rng = np.random.default_rng(seed)
    K, d = regime["K"], regime["d"]
    gen = make_generator(regime["kind"], regime["theta"], K, d, seed, gamma=regime.get("gamma", 0.8))
    b_real = float((gen.sample(feature_sampler(d, rng, 5000), rng).min(1) < 0.01).mean())
    sample = lambda n: (lambda X: (X, gen.sample(X, rng)))(feature_sampler(d, rng, n))
    Xtr, Ytr = sample(n_train)
    pred = FracLogit().fit(Xtr, Ytr)
    Xs, Ys = sample(n_cal)      # drawn to keep the stream aligned with run_rep (scale-fit set, unused here)
    Xc, Yc = sample(n_cal)
    Xt = feature_sampler(d, rng, n_cx)
    Xte = np.repeat(Xt, m_y, axis=0)
    Yte = gen.sample(Xte, rng)
    Yh_c, Yh_t = pred.predict(Xc), pred.predict(Xt)
    Yh_te = np.repeat(Yh_t, m_y, axis=0)
    slabs = slab_ids(Yh_t)

    # fitted law: pooled residual covariance of ilr on the training set
    Rtr = _ilr(Ytr, floor) - _ilr(pred.predict(Xtr), floor)
    S = np.cov(Rtr.T) if K > 2 else np.var(Rtr, ddof=1)[None, None]
    Sinv = np.linalg.inv(S)
    logdetS = np.linalg.slogdet(S)[1]
    maha = lambda Y, Yh: np.sqrt(np.einsum("ni,ij,nj->n", _ilr(Y, floor) - _ilr(Yh, floor), Sinv,
                                           _ilr(Y, floor) - _ilr(Yh, floor)))
    r_nom = np.sqrt(stats.chi2.ppf(1 - alpha, K - 1))
    q_conf = Calib(maha(Yc, Yh_c), rng.random(n_cal), alpha, False).qs
    q_0 = Calib(dist(Yc, Yh_c, 0.0, floor), rng.random(n_cal), alpha, False).qs
    s_te, d_te = maha(Yte, Yh_te), dist(Yte, Yh_te, 0.0, floor)
    # log m_0 volume in z_0 = ilr / K coordinates: log V_{K-1} + (K-1) log r + 1/2 log det Sigma_w - (K-1) log K
    m = K - 1
    vol = lambda r, logdet: _log_ball(m) + m * np.log(r) + 0.5 * logdet - m * np.log(K)
    meths = {"nominal_ellipsoid": (s_te <= r_nom, vol(r_nom, logdetS), r_nom),
             "conf_mahalanobis": (s_te <= q_conf, vol(q_conf, logdetS), q_conf),
             "conf_lam0_raw": (d_te <= q_0, vol(q_0, m * np.log(K ** 2)), q_0)}   # ball of z_0-radius q_0: Sigma_w = K^2 I
    rows = []
    for name, (hit, lv, rad) in meths.items():
        hit = hit.reshape(n_cx, m_y)
        cx = hit.mean(1)
        row = dict(method=name, cov=float(hit.mean()), cov_se=float(cx.std() / np.sqrt(n_cx)), log_vol_m0_untrunc=float(lv),
                   radius=float(rad))
        ids, nb = slabs["ent"]
        for b in range(nb):
            row[f"cov_ent{b}"] = float(cx[ids == b].mean()) if (ids == b).any() else np.nan
            row[f"n_ent{b}"] = int((ids == b).sum())
        rows.append(row)
    for row in rows:
        row.update(kind=regime["kind"], theta=regime["theta"], b=regime["b"], gamma=regime.get("gamma", 0.8), K=K, n_cal=n_cal,
                   seed=seed, regime=regime["name"], b_real=b_real, alpha=alpha, n_train=n_train, floor=floor,
                   logdet_sigma_w=float(logdetS))
    return rows
