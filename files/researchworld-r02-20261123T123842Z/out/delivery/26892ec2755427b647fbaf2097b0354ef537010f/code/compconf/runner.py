"""One replicate of a synthetic cell: draw train/diag/cal/test, fit predictor and scores, evaluate all methods."""
import numpy as np
from scipy.stats import chi2
from scipy.special import gammaln
from . import gen, predictor, scores as S, evalx

BETA_CFG = dict(eps=1e-3, nbins=20, pmax=0.2, clip=(0.1, 1.0))   # frozen after development cells (results/dev_beta.md)
SIZES = dict(ntrain=2000, ndiag=2000, ncal=1000, m=4000)


def ilr_gauss_cover(yd, phd, y, ph, alpha, delta=S.DELTA):
    R = S.T(yd, 0, delta) - S.T(phd, 0, delta)
    Sg = np.cov(R.T)
    K = Sg.shape[0]
    P = np.linalg.pinv(Sg, rcond=1e-8)
    r = S.T(y, 0, delta) - S.T(ph, 0, delta)
    m2 = np.einsum("ni,ij,nj->n", r, P, r)
    return m2 <= chi2.ppf(1 - alpha, K - 1)


def dir_hpd_cover(c, y, ph, alpha, rng, nmc=300, delta=1e-6):
    """Plug-in Dirichlet(c p-hat) HPD region: covered iff log-density >= alpha-quantile of log-density under the model."""
    yy = S._rep(y, delta)
    ly = S.dir_logpdf(yy, c * ph)
    out = np.empty(len(y), bool)
    for i0 in range(0, len(y), 500):
        sl = slice(i0, i0 + 500)
        a = c * ph[sl]
        g = rng.gamma(np.maximum(a, 1e-300)[:, None, :], size=(a.shape[0], nmc, a.shape[1]))
        d = g / g.sum(2, keepdims=True)
        ld = S.dir_logpdf(S._rep(d, delta), a[:, None, :])
        t = np.quantile(ld, alpha, axis=1)
        out[sl] = ly[sl] >= t
    return out


def evaluate(yd, phd, yc, phc, yt, pht, rng, alpha=0.1, beta_cfg=None, grid=False, mondrian=False, volume=True,
             foils=True, xc=None, xt=None, nvol=30, nboot=0, meta=None, delta=None):
    """All methods on one (diagnostic, calibration, test) triple. Returns list of per-method dict rows."""
    bc = dict(BETA_CFG)
    bc.update(beta_cfg or {})
    n_cal = len(yc)
    bh, ci, drop = S.beta_hat(yd, phd, eps=bc["eps"], nbins=bc["nbins"], pmax=bc["pmax"], nboot=30, rng=rng)
    gam = S.gamma_from_beta(bh, *bc["clip"])
    gam_lo = S.gamma_from_beta(ci[1], *bc["clip"]); gam_hi = S.gamma_from_beta(ci[0], *bc["clip"])
    d_clr = S.DELTA if delta is None else delta
    d_dir = 1e-6 if delta is None else delta
    cdir = S.fit_conc(yd, phd, d_dir)
    meth = {
        "euc": S.power_score(1.0),
        "hel": S.power_score(0.5),
        "ait": S.power_score(0, d_clr),
        "ilrM": S.maha_score(0, yd, phd, d_clr),
        "loc": S.local_score(yd, phd),
        "dirnll": S.dirnll_score(cdir, d_dir),
        "pw": S.power_score(gam),
        "pwM": S.maha_score(gam, yd, phd),
    }
    if grid:
        for g in (0.1, 0.25, 0.75):
            meth[f"g{g}"] = S.power_score(g)
        # estimator / clip sensitivity of the adaptive score (reported, not selected on)
        bh1, _, _ = S.beta_hat(yd, phd, eps=bc["eps"], nbins=bc["nbins"], pmax=1.0)
        meth["pw_pm1"] = S.power_score(S.gamma_from_beta(bh1, *bc["clip"]))
        meth["pw_c05"] = S.power_score(S.gamma_from_beta(bh, 0.05, 1.0))
        meth["pw_c25"] = S.power_score(S.gamma_from_beta(bh, 0.25, 1.0))
    sc_cal = {k: f(yc, phc) for k, f in meth.items()}
    sc_te = {k: f(yt, pht) for k, f in meth.items()}
    qs = {k: S.conf_threshold(sc_cal[k], alpha) for k in meth}
    cover = {k: sc_te[k] <= qs[k] for k in meth}
    if mondrian:
        nb = np.linalg.norm(phc, axis=1)
        e = np.quantile(nb, [1 / 3, 2 / 3])
        bc_ = np.searchsorted(e, nb); bt_ = np.searchsorted(e, np.linalg.norm(pht, axis=1))
        for k in ("euc", "pw"):
            q = np.array([S.conf_threshold(sc_cal[k][bc_ == b], alpha) for b in range(3)])
            cover[k + "_mond"] = sc_te[k] <= q[bt_]
    if foils:
        cover["hpd"] = dir_hpd_cover(cdir, yt, pht, alpha, rng, delta=d_dir)
        cover["ilrG"] = ilr_gauss_cover(yd, phd, yt, pht, alpha, d_clr)

    M, fam = evalx.slice_matrix(phc, pht, xc, xt)
    nul = evalx.null_gaps(M, fam, n_cal, alpha, 100, rng)
    W = rng.multinomial(len(yt), np.full(len(yt), 1.0 / len(yt)), size=nboot) if nboot else None
    rows = []
    for k, cv in cover.items():
        g = evalx.gaps(cv, M, fam, alpha)
        r = dict(method=k, n_cal=n_cal, m=len(yt), cov=cv.mean(), ws=evalx.worst_slice_heldout(cv, M, alpha, rng=rng),
                 beta_hat=bh, beta_lo=ci[0], beta_hi=ci[1], gamma_hat=gam, gamma_lo=gam_lo, gamma_hi=gam_hi, drop=drop,
                 zero_frac=(yt == 0).mean())
        r.update(meta or {})
        for f_ in list(np.unique(fam)) + ["all"]:
            r[f"gap_{f_}"] = g[f_]
            r[f"exc_{f_}"] = g[f_] - nul[f_]
        if nboot:
            gb = [evalx.gaps_weighted(cv, M, fam, w, alpha) for w in W]
            for f_ in ("all", "min"):
                r[f"gapboot_sd_{f_}"] = float(np.std([q[f_] for q in gb]))
        rows.append(r)
    if volume:
        names = list(meth)
        idx = rng.choice(len(pht), min(nvol, len(pht)), replace=False)
        L, E = evalx.log_volume([meth[k] for k in names], [qs[k] for k in names], pht[idx], rng)
        for j, k in enumerate(names):
            ok = E[j] >= 50
            for r in rows:
                if r["method"] == k:
                    r["logvol"] = float(L[j][ok].mean()) if ok.any() else np.nan
                    r["vol_ok"] = float(ok.mean())
                    r["vol_all"] = float(np.where(np.isfinite(L[j]), L[j], -50).mean())
    return rows


def run_rep(family, K, tv, seed, n_cal=None, alpha=0.1, sizes=None, beta_cfg=None, grid=False, mondrian=False,
            volume=True, foils=True, pop_seed=0, nvol=30, par=None, loss=None, oracle=False, delta=None, zi_tau=None):
    if zi_tau is not None:
        gen.ZI_TAU = zi_tau
    sz = dict(SIZES)
    sz.update(sizes or {})
    if n_cal:
        sz["ncal"] = n_cal
    rng = np.random.default_rng(seed)
    pop = gen.Population(K, pop_seed)
    if par is None:
        par = gen.tune(family, K, tv, pop)
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"]
    x, p, y = gen.draw(pop, family, par, ntot, rng)
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]; i3 = i2 + sz["ncal"]
    sl_tr, sl_d, sl_c, sl_t = slice(0, i1), slice(i1, i2), slice(i2, i3), slice(i3, ntot)
    ltype = loss or ("clr" if family in gen.LOGISTIC_FAMILIES else "ce")
    pr = predictor.SoftmaxReg(3, ltype).fit(x[sl_tr], y[sl_tr])
    ph = p.copy() if oracle else pr.predict(x)
    ph = np.maximum(ph, 1e-12); ph /= ph.sum(1, keepdims=True)
    meta = dict(family=family, K=K, tv=tv, seed=seed)
    return evaluate(y[sl_d], ph[sl_d], y[sl_c], ph[sl_c], y[sl_t], ph[sl_t], rng, alpha, beta_cfg, grid, mondrian, volume,
                    foils, x[sl_c], x[sl_t], nvol, 0, meta, delta)
