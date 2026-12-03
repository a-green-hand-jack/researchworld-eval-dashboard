"""H16 (Brief rev. 5): grouping versus rescaling on the same sigma-hat, fitted predictor, one replicate of a synthetic cell.

sigma-hat models, both fitted on the diagnostic split to the SQUARED residual norm (RMS target; sigma-hat = sqrt(max(f, floor)),
floor = 1% of the mean squared residual norm of the diagnostic split):
  poly  ridge (lambda 1e-3 n, standardised, unpenalised intercept) on degree-3 polynomial features of the covariates the predictor sees,
  gb    (raw covariates) sklearn HistGradientBoostingRegressor(max_iter=100, learning_rate=0.1, max_depth=3, min_samples_leaf=40, early_stopping=False, random_state=0).
Euclidean methods (residual r = ||y - p-hat||):
  none; rs_poly / rs_gb (score r / sigma-hat); mq_poly / mq_gb (Mondrian on QUINTILES of sigma-hat from the calibration set, score r); mt_* (terciles, sensitivity);
  orc (rescaled by the oracle RMS sigma(x) = sqrt E[r^2 | x], Monte Carlo over the generator noise at the true centre), mo (Mondrian on oracle-sigma quintiles);
  xa2_old / mxa_old (rev. 4 pre-specified: ridge on log r, degree 2; rescaled / Mondrian on terciles); mpn (Mondrian on ||p-hat|| terciles, the E13 `mp`).
Hellinger (H16b): hel.none; hel.mq_* (same Euclid sigma-hat quintile bins, Hellinger score); hel.mqo_* (sigma-hat fitted in the Hellinger geometry, RMS target).
Outcome (H16a/b): exc_unseen = max(exc_cls, exc_min, exc_ent), computed from the per-family excess gaps."""
import numpy as np
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor
from . import gen, predictor, scores as S, evalx
from .runner import BETA_CFG, SIZES
from .factorial import _tfun, _ridge_fit, _r2

MC_D = 100
FAMS = ("min", "ent", "cls", "x")


def rms_models(Fd, rd2, Fe_list, Xd, Xe_list):
    """fit poly (on the degree-3 features Fd) and gb (on the raw covariates Xd) sigma-hat to the squared residual norm rd2; returns dict name -> list of sigma-hat arrays at each of Fe_list / Xe_list."""
    fl = 0.01 * rd2.mean()
    f = _ridge_fit(Fd, rd2)
    out = {"poly": [np.sqrt(np.maximum(f(F), fl)) for F in Fe_list]}
    gb = HistGradientBoostingRegressor(max_iter=100, learning_rate=0.1, max_depth=3, min_samples_leaf=40, early_stopping=False,
                                       random_state=0).fit(Xd, rd2)
    out["gb"] = [np.sqrt(np.maximum(gb.predict(X), fl)) for X in Xe_list]
    return out


def oracle_rms(family, par, x, p, ph, rng):
    n = len(x)
    pr, xr = np.repeat(p, MC_D, 0), np.repeat(x, MC_D, 0)
    y = gen.sample_noise(family, pr, xr, par, rng)
    r2 = ((y - np.repeat(ph, MC_D, 0)) ** 2).sum(1).reshape(n, MC_D)
    return np.sqrt(r2.mean(1))


def bins(sc_c, sc_t, nb):
    e = np.quantile(sc_c, np.linspace(0, 1, nb + 1)[1:-1])
    return np.searchsorted(e, sc_c), np.searchsorted(e, sc_t), nb


def rho_hat(Fd, Xd, rd, rng):
    """H18 observable diagnostic: split the diagnostic split in halves A, B at random; fit each sigma-hat model (poly, gb; RMS target, as H16) on A and
    return the Spearman correlation between sigma-hat and the residual norm on the held-out half B (no oracle, no calibration or test data). The swap
    (fit on B, score on A) is returned as well; the primary value is A -> B."""
    n = len(rd); pm = rng.permutation(n); A, B = pm[: n // 2], pm[n // 2:]
    out = {}
    for tag, (a, b) in (("", (A, B)), ("_swap", (B, A))):
        sg = rms_models(Fd[a], rd[a] ** 2, [Fd[b]], Xd[a], [Xd[b]])
        for k in sg:
            out[f"rhohat_{k}{tag}"] = float(spearmanr(sg[k][0], rd[b])[0])
    return out


def rho_hat_only(family, K, tv, seed, sizes=None, pop_seed=0):
    """rho-hat of one replicate without the evaluation: regenerates the data of run_rep_h16 from the same seed (same stream up to the predictor fit)
    and returns the observable diagnostic (post hoc, for the E15 cells that were run before the diagnostic was defined)."""
    sz = dict(SIZES); sz.update(sizes or {})
    rng = np.random.default_rng(seed)
    pop = gen.Population(K, pop_seed)
    par = gen.tune(family, K, tv, pop)
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"]
    x, p, y = gen.draw(pop, family, par, ntot, rng)
    xv = x[:, :3].copy()
    if family in ("pe", "pe2", "pe3"):
        xv[:, 2:] = 0.0
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]
    ltype = "clr" if family in gen.LOGISTIC_FAMILIES else "ce"
    pr = predictor.SoftmaxReg(3, ltype).fit(xv[:i1], y[:i1])
    ph = np.maximum(pr.predict(xv), 1e-12); ph /= ph.sum(1, keepdims=True)
    Teu = _tfun("euc", 1.0)
    rd = np.linalg.norm(Teu(y[i1:i2]) - Teu(ph[i1:i2]), axis=1)
    return rho_hat(gen.feats(xv[i1:i2], 3), xv[i1:i2], rd, np.random.default_rng(seed + 7))


def run_rep_h16(family, K, tv, seed, sizes=None, pop_seed=0, nvol=12, alpha=0.1, h18=False):
    sz = dict(SIZES); sz.update(sizes or {})
    rng = np.random.default_rng(seed)
    pop = gen.Population(K, pop_seed)
    par = gen.tune(family, K, tv, pop)
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"]
    x, p, y = gen.draw(pop, family, par, ntot, rng)
    xv = x[:, :3].copy()
    if family in ("pe", "pe2", "pe3"):
        xv[:, 2:] = 0.0                      # the predictor and every sigma-hat see only (x1, x2)
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]; i3 = i2 + sz["ncal"]
    sd_, sc_, st_ = slice(i1, i2), slice(i2, i3), slice(i3, ntot)
    ltype = "clr" if family in gen.LOGISTIC_FAMILIES else "ce"
    pr = predictor.SoftmaxReg(3, ltype).fit(xv[:i1], y[:i1])
    ph = np.maximum(pr.predict(xv), 1e-12); ph /= ph.sum(1, keepdims=True)
    n_cal, m = sz["ncal"], sz["m"]
    meta = dict(family=family, K=K, tv=tv, seed=seed, n_diag=sz["ndiag"], n_cal=n_cal, m=m, predictor="fit")
    bh, ci, drop = S.beta_hat(y[sd_], ph[sd_], eps=BETA_CFG["eps"], nbins=BETA_CFG["nbins"], pmax=BETA_CFG["pmax"], nboot=30, rng=rng)
    info = dict(beta_hat=bh, gamma_hat=S.gamma_from_beta(bh, *BETA_CFG["clip"]), drop=drop, zero_frac=float((y[i3:] == 0).mean()))
    phd, phc, pht = ph[sd_], ph[sc_], ph[st_]
    yd, yc, yt = y[sd_], y[sc_], y[st_]
    M, fam = evalx.slice_matrix(phc, pht, x[sc_, :3], x[st_, :3], grid=True)
    nul = evalx.null_gaps(M, fam, n_cal, alpha, 100, rng, allfams=FAMS)
    F3 = [gen.feats(xv[s], 3) for s in (sd_, sc_, st_)]
    F2 = [gen.feats(xv[s], 2) for s in (sd_, sc_, st_)]
    Teu, Thel = _tfun("euc", 1.0), _tfun("hel", 1.0)
    rd, rc, rt = (np.linalg.norm(Teu(a) - Teu(b), axis=1) for a, b in ((yd, phd), (yc, phc), (yt, pht)))
    hd, hc, ht = (np.linalg.norm(Thel(a) - Thel(b), axis=1) for a, b in ((yd, phd), (yc, phc), (yt, pht)))
    sig = rms_models(F3[0], rd ** 2, F3[1:], xv[sd_], [xv[sc_], xv[st_]])                       # euclid RMS sigma-hat (cal, test)
    sigh = None if h18 else rms_models(F3[0], hd ** 2, F3[1:], xv[sd_], [xv[sc_], xv[st_]])      # hellinger-geometry RMS sigma-hat
    orc_ct = oracle_rms(family, par, x[i2:ntot], p[i2:ntot], ph[i2:ntot], rng)
    orc_c, orc_t = orc_ct[:n_cal], orc_ct[n_cal:]
    if not h18:
        fo = _ridge_fit(F2[0], np.log(rd + 1e-12)); old_c, old_t = np.exp(fo(F2[1])), np.exp(fo(F2[2]))
    rho = {k: float(spearmanr(sig[k][1], orc_t)[0]) for k in sig}
    r2 = {k: _r2(np.log(orc_t), np.log(sig[k][1])) for k in sig}
    meths = {}

    def resc(name, geom, sc_c, sc_t, rc_, rt_, r2_=np.nan, rho_=np.nan):
        q = S.conf_threshold(rc_ / sc_c, alpha)
        meths[name] = dict(cover=(rt_ / sc_t) <= q, geom=geom, rad=q * sc_t, r2=r2_, rho=rho_)

    def mond(name, geom, sc_c, sc_t, nb, rc_, rt_, r2_=np.nan, rho_=np.nan):
        bc_, bt_, nb = bins(sc_c, sc_t, nb)
        q = np.array([S.conf_threshold(rc_[bc_ == b], alpha) for b in range(nb)])
        meths[name] = dict(cover=rt_ <= q[bt_], geom=geom, rad=q[bt_], r2=r2_, rho=rho_)

    one_c, one_t = np.ones(n_cal), np.ones(m)
    resc("euc.none", "euc", one_c, one_t, rc, rt)
    if not h18:
        resc("hel.none", "hel", one_c, one_t, hc, ht)
    resc("euc.orc", "euc", orc_c, orc_t, rc, rt, 1.0, 1.0)
    mond("euc.mo", "euc", orc_c, orc_t, 5, rc, rt, 1.0, 1.0)
    if not h18:
        resc("euc.xa2_old", "euc", old_c, old_t, rc, rt, _r2(np.log(orc_t), np.log(old_t)), float(spearmanr(old_t, orc_t)[0]))
        mond("euc.mxa_old", "euc", old_c, old_t, 3, rc, rt, _r2(np.log(orc_t), np.log(old_t)), float(spearmanr(old_t, orc_t)[0]))
    nb_c, nb_t = np.linalg.norm(phc, axis=1), np.linalg.norm(pht, axis=1)
    mond("euc.mpn", "euc", nb_c, nb_t, 3, rc, rt)
    for k in ("poly", "gb"):
        sc_c_, sc_t_ = sig[k]
        resc(f"euc.rs_{k}", "euc", sc_c_, sc_t_, rc, rt, r2[k], rho[k])
        mond(f"euc.mq_{k}", "euc", sc_c_, sc_t_, 5, rc, rt, r2[k], rho[k])
        mond(f"euc.mt_{k}", "euc", sc_c_, sc_t_, 3, rc, rt, r2[k], rho[k])
        if h18:
            mond(f"euc.m10_{k}", "euc", sc_c_, sc_t_, 10, rc, rt, r2[k], rho[k])
            continue
        mond(f"hel.mq_{k}", "hel", sc_c_, sc_t_, 5, hc, ht, r2[k], rho[k])
        mond(f"hel.mt_{k}", "hel", sc_c_, sc_t_, 3, hc, ht, r2[k], rho[k])
        mond(f"hel.mqo_{k}", "hel", sigh[k][0], sigh[k][1], 5, hc, ht, np.nan, float(spearmanr(sigh[k][1], orc_t)[0]))
    if h18:                                  # control: Euclid-Mondrian on the argmax class of p-hat (K bins); diagnostics from a stream separate from rng
        ac, at = phc.argmax(1), pht.argmax(1)
        q = np.array([S.conf_threshold(rc[ac == b], alpha) for b in range(K)])
        meths["euc.mcls"] = dict(cover=rt <= q[at], geom="euc", rad=q[at], r2=np.nan, rho=np.nan)
        info.update(rho_hat(F3[0], xv[sd_], rd, np.random.default_rng(seed + 7)))
    else:
        perm = rng.permutation(len(yt))
        for nm in ("euc.none", "euc.rs_poly", "euc.rs_gb"):
            d0 = meths[nm]
            meths["nullperm." + nm] = dict(d0, cover=d0["cover"][perm], geom="null")
    rows = []
    for name, d in meths.items():
        cv = d["cover"]
        gp = evalx.gaps(cv, M, fam, alpha, allfams=FAMS)
        qq = evalx.q_stat(cv, M, fam, n_cal, alpha)
        r = dict(meta, method=name, geom=d["geom"], cov=float(cv.mean()), ws=evalx.worst_slice_heldout(cv, M, alpha, rng=rng),
                 r2=d["r2"], rho=d["rho"], rho_poly=rho["poly"], rho_gb=rho["gb"], **info)
        for f_ in np.unique(fam):
            r[f"gap_{f_}"] = gp[f_]; r[f"exc_{f_}"] = gp[f_] - nul[f_]; r[f"Q_{f_}"] = qq[f_]
        r["exc_unseen"] = max(r["exc_cls"], r["exc_min"], r["exc_ent"])
        r["gap_unseen"] = max(r["gap_cls"], r["gap_min"], r["gap_ent"])
        rows.append(r)
    if nvol:
        idx = rng.choice(len(pht), min(nvol, len(pht)), replace=False)
        names = [k for k in meths if not k.startswith("nullperm.")]
        gi = [0 if meths[k]["geom"] == "euc" else 1 for k in names]
        rad = np.stack([meths[k]["rad"][idx] * np.ones(len(idx)) for k in names])
        nf = [lambda yy, p_: np.linalg.norm(Teu(yy) - Teu(p_), axis=-1), lambda yy, p_: np.linalg.norm(Thel(yy) - Thel(p_), axis=-1)]
        L, E = evalx.log_volume_multi(nf, gi, rad, pht[idx], rng)
        for j, k in enumerate(names):
            ok = E[j] >= 50
            for r in rows:
                if r["method"] == k:
                    r["logvol"], r["vol_ok"] = (float(L[j][ok].mean()) if ok.any() else np.nan), float(ok.mean())
    return rows
