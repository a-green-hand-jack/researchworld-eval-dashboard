"""Replication for the atomic target (Dirichlet-multinomial, K=3): exact coverage and counting-measure efficiency
by enumerating the lattice {k/N}."""
import numpy as np
from scipy.special import logsumexp
from .generators import make_generator, feature_sampler, DirMult
from .predictor import FracLogit
from .conformal import Calib
from .sim import dist, rel_entropy, slab_ids, _fit_scale, _scale, GEOMS

VARIANTS_D = ("raw", "raw2x", "norm", "onorm", "mond")


def onehot_sampler(G, rng, n):
    return np.eye(G)[rng.integers(0, G, n)]


def hpd_count(pmf, alpha, mass=None):
    """Smallest (randomised) number of lattice points whose pmf mass is `mass` (default 1-alpha; scalar or per row), per row of pmf (n, m)."""
    mass = (1 - alpha) if mass is None else np.minimum(mass, 1 - 1e-12)
    o = -np.sort(-pmf, axis=1)
    cs = np.cumsum(o, axis=1)
    k = (cs < np.reshape(mass, (-1, 1))).sum(1) if np.ndim(mass) else (cs < mass).sum(1)  # points fully included
    prev = np.where(k > 0, cs[np.arange(len(k)), np.maximum(k - 1, 0)], 0.0)
    nxt = o[np.arange(len(k)), np.minimum(k, o.shape[1] - 1)]
    return k + (mass - prev) / np.maximum(nxt, 1e-300)


def run_rep_discrete(regime, n_cal, seed, alpha=0.1, n_train=500, n_cx=300, floor=None, geoms=GEOMS,
                     randomise_flags=(True, False)):
    rng = np.random.default_rng(seed)
    K, d, N = 3, regime["d"], regime["N"]
    cat = regime.get("categorical", False)
    gen_seed = seed if regime.get("gen_seed", "rep") == "rep" else regime["gen_seed"]
    gen = make_generator("DM", regime["theta"], K, d, gen_seed, N)
    fs = (lambda n: onehot_sampler(d, rng, n)) if cat else (lambda n: feature_sampler(d, rng, n))
    if floor is None:
        floor = 0.5 / N
    sample = lambda n: (lambda X: (X, gen.sample(X, rng)))(fs(n))
    Xtr, Ytr = sample(n_train)
    pred = FracLogit().fit(Xtr, Ytr)
    Xs, Ys = sample(n_cal)
    Xc, Yc = sample(n_cal)
    Xt = fs(n_cx)
    Yh_s, Yh_c, Yh_t = pred.predict(Xs), pred.predict(Xc), pred.predict(Xt)
    C = gen.lattice()
    Lat = C / N
    pmf = np.exp(gen.logpmf(C, Xt))  # (n_cx, m)
    pmf /= pmf.sum(1, keepdims=True)
    cnt_or = hpd_count(pmf, alpha)
    slabs = slab_ids(Yh_t)
    Hc = rel_entropy(Yh_c)
    cuts = np.quantile(Hc, [1 / 3, 2 / 3])
    bin_c, bin_t = np.digitize(Hc, cuts), np.digitize(rel_entropy(Yh_t), cuts)
    out = []
    for g in geoms:
        r_s, r_c = dist(Ys, Yh_s, g, floor), dist(Yc, Yh_c, g, floor)
        beta = _fit_scale(Xs, r_s)
        sig_c, sig_t = _scale(beta, Xc), _scale(beta, Xt)
        # oracle scale: exact sqrt(E d^2 | x) under the DM law, on cal and test x
        def oscale(X, Yh):
            p = np.exp(gen.logpmf(C, X)); p /= p.sum(1, keepdims=True)
            D = np.stack([dist(Lat, np.broadcast_to(yh, Lat.shape), g, floor) for yh in Yh])
            return np.sqrt((p * D ** 2).sum(1))
        osig_c, osig_t = oscale(Xc, Yh_c), oscale(Xt, Yh_t)
        # lattice scores per test x
        D_t = np.stack([dist(Lat, np.broadcast_to(yh, Lat.shape), g, floor) for yh in Yh_t])  # (n_cx, m)
        for rnd in randomise_flags:
            for v in VARIANTS_D:
                u = lambda n: rng.random(n)
                if v == "raw":
                    cal = Calib(r_c, u(n_cal), alpha, rnd); S = D_t; calx = [cal] * n_cx
                elif v == "raw2x":
                    cal = Calib(np.concatenate([r_s, r_c]), u(2 * n_cal), alpha, rnd); S = D_t; calx = [cal] * n_cx
                elif v == "norm":
                    cal = Calib(r_c / sig_c, u(n_cal), alpha, rnd); S = D_t / sig_t[:, None]; calx = [cal] * n_cx
                elif v == "onorm":
                    cal = Calib(r_c / osig_c, u(n_cal), alpha, rnd); S = D_t / osig_t[:, None]; calx = [cal] * n_cx
                else:
                    cals = [Calib(r_c[bin_c == b], u((bin_c == b).sum()), alpha, rnd) for b in range(3)]
                    S = D_t; calx = [cals[b] for b in bin_t]
                incl = np.stack([c.include_prob(S[i]) for i, c in enumerate(calx)])  # (n_cx, m)
                cov_x = (incl * pmf).sum(1)
                size = incl.sum(1)
                row = {"geom": str(g), "variant": v, "randomise": rnd, "cov": cov_x.mean(),
                       "logeff_count": float(np.mean(np.log(size) - np.log(hpd_count(pmf, alpha, cov_x)))),
                       "logeff_count_nom": float(np.mean(np.log(size) - np.log(cnt_or))), "cov_se": float(cov_x.std() / np.sqrt(n_cx)),
                       "logsize": float(np.mean(np.log(size))), "n_support_oracle": float(cnt_or.mean()),
                       "k": calx[0].k, "n_eff": calx[0].n if v != "mond" else n_cal}
                for name, (ids, nb) in slabs.items():
                    for b in range(nb):
                        sel = ids == b
                        row[f"cov_{name}{b}"] = cov_x[sel].mean() if sel.any() else np.nan
                        row[f"n_{name}{b}"] = int(sel.sum())
                if v in ("raw", "raw2x", "norm", "onorm"):  # tie mass at the quantile (diagnostic)
                    cal0 = calx[0]
                    sc = (r_c if v != "norm" else r_c / sig_c) if v != "onorm" else r_c / osig_c
                    row["tie_frac_cal"] = float((sc == cal0.qs).mean())
                out.append(row)
    for row in out:
        row.update(dict(kind="DM", theta=regime["theta"], b=regime["b"], K=K, N=N, n_cal=n_cal, seed=seed,
                        regime=regime["name"], alpha=alpha, n_train=n_train, categorical=cat))
    return out
