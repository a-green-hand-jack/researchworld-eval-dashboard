"""Geometry x scale factorial (Brief rev. 4/4d): one replicate of a synthetic cell, fitted and oracle predictor.

geometry in {euc (gamma=1), hel (gamma=1/2), ait (clr, delta=1e-4), pw (gamma-hat from the frozen beta-hat estimator)};
scale in {none, loc (p-hat features, as the E2 `loc` score), xa2/xa3 (ridge on degree-2/3 polynomial of x), orc (oracle
sigma(x) = exp E[log residual norm | x], Monte Carlo over the generator's noise), mxa (Mondrian on terciles of the xa2 sigma-hat,
un-normalised score), mcls (Mondrian by argmax p-hat; euc and pw only)}.
Every score is ||T_g(y) - T_g(p-hat)|| / sigma(x); sigma-hat models regress log residual norm in the same geometry on the
diagnostic split; all fitted quantities use the diagnostic split only. `v2` rows copy the geometry chosen by decision rule v2."""
import numpy as np
from . import gen, predictor, scores as S, evalx
from .runner import BETA_CFG, SIZES

GEOMS = ("euc", "hel", "ait", "pw")
SCALES = ("none", "loc", "xa2", "xa3", "orc", "mxa")
FAMS_ALL = ("min", "ent", "cls", "x")   # 'all' = max over these (as in E2); 'xg' (4x4 grid over x1,x2) and 'x3' (bins of true x3) are reported separately, 'allg' = max over all six
MC_DRAWS = {3: 64, 10: 40}


def _tfun(g, gam, delta=S.DELTA):
    if g == "euc":
        return lambda y: S.T(y, 1.0)
    if g == "hel":
        return lambda y: S.T(y, 0.5)
    if g == "ait":
        return lambda y: S.T(y, 0, delta)
    return lambda y: S.T(y, gam)


def _ridge_fit(F, t, lam=1e-3):
    """ridge with an unpenalised intercept on standardised features; returns predict(F_new)."""
    mu, sd = F[:, 1:].mean(0), F[:, 1:].std(0) + 1e-9
    Z = np.hstack([np.ones((len(F), 1)), (F[:, 1:] - mu) / sd])
    P = lam * len(F) * np.eye(Z.shape[1]); P[0, 0] = 0
    w = np.linalg.solve(Z.T @ Z + P, Z.T @ t)
    return lambda Fn: np.hstack([np.ones((len(Fn), 1)), (Fn[:, 1:] - mu) / sd]) @ w


def _loc_fit(ph_d, t, lam=1e-3):
    F = S._lfeat(ph_d)
    w = np.linalg.solve(F.T @ F + lam * len(F) * np.eye(F.shape[1]), F.T @ t)
    return lambda ph: S._lfeat(ph) @ w


def _r2(t, f):
    return float(1 - ((t - f) ** 2).sum() / ((t - t.mean()) ** 2).sum())


def oracle_logscale(family, K, par, x, p, ph_list, geoms_T, rng):
    """E[log ||T_g(y') - T_g(p-hat(x))||] over y' ~ noise(p(x), x), for each p-hat in ph_list and each geometry."""
    D = MC_DRAWS[K]
    n = len(x)
    pr = np.repeat(p, D, 0)
    xr = np.repeat(x, D, 0)
    y = gen.sample_noise(family, pr, xr, par, rng)
    out = {}
    for name, ph in ph_list.items():
        for g, Tg in geoms_T.items():
            r = np.linalg.norm(Tg(y) - Tg(np.repeat(ph, D, 0)), axis=1)
            out[(name, g)] = np.log(r + 1e-12).reshape(n, D).mean(1)
    return out


def run_rep_fact(family, K, tv, seed, sizes=None, pop_seed=0, nvol=12, par=None, xcols=None, alpha=0.1, scales=SCALES,
                 variants=("fit", "orc"), mcls=True, volume=True):
    sz = dict(SIZES)
    sz.update(sizes or {})
    rng = np.random.default_rng(seed)
    pop = gen.Population(K, pop_seed)
    if par is None:
        par = gen.tune(family, K, tv, pop)
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"]
    x, p, y = gen.draw(pop, family, par, ntot, rng)
    xv = x[:, :3].copy()                       # what predictor and scorers may see
    if xcols is None and family == "pe":
        xcols = 2                              # pe: the predictor and sigma-hat never see x3
    if xcols is not None:
        xv[:, xcols:] = 0.0
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]; i3 = i2 + sz["ncal"]
    sd_, sc_, st_ = slice(i1, i2), slice(i2, i3), slice(i3, ntot)
    ltype = "clr" if family in gen.LOGISTIC_FAMILIES else "ce"
    pr = predictor.SoftmaxReg(3, ltype).fit(xv[:i1], y[:i1])
    phs = {"fit": pr.predict(xv), "orc": p.copy()}
    for k_ in phs:
        phs[k_] = np.maximum(phs[k_], 1e-12); phs[k_] /= phs[k_].sum(1, keepdims=True)
    phs = {k_: phs[k_] for k_ in variants}
    n_cal, m = sz["ncal"], sz["m"]
    meta = dict(family=family, K=K, tv=tv, seed=seed, n_diag=sz["ndiag"], n_cal=n_cal, m=m)
    # beta-hat / gamma-hat per predictor variant (frozen estimator), geometry transforms
    info = {}
    for v, ph in phs.items():
        bh, ci, drop = S.beta_hat(y[sd_], ph[sd_], eps=BETA_CFG["eps"], nbins=BETA_CFG["nbins"], pmax=BETA_CFG["pmax"], nboot=30, rng=rng)
        gam = S.gamma_from_beta(bh, *BETA_CFG["clip"])
        info[v] = dict(beta_hat=bh, beta_lo=ci[0], beta_hi=ci[1], gamma_hat=gam, drop=drop,
                       bm=float((y[sd_].min(1) < 1e-4).mean()))
    # oracle log scales (sigma(x) depends on the geometry, hence on gamma-hat of that predictor variant)
    xcal_te = slice(i2, ntot)
    olog = {}
    for v, ph in phs.items():
        Tg = {g: _tfun(g, info[v]["gamma_hat"]) for g in GEOMS}
        if "orc" in scales:
            o = oracle_logscale(family, K, par, x[xcal_te], p[xcal_te], {v: ph[xcal_te]}, Tg, rng)
            for g in GEOMS:
                olog[(v, g)] = o[(v, g)]
    rows = []
    for v, ph in phs.items():
        Tg = {g: _tfun(g, info[v]["gamma_hat"]) for g in GEOMS}
        phd, phc, pht = ph[sd_], ph[sc_], ph[st_]
        yd, yc, yt = y[sd_], y[sc_], y[st_]
        xd, xc, xt = xv[sd_], xv[sc_], xv[st_]
        M, fam = evalx.slice_matrix(phc, pht, x[sc_, :3], x[st_, :3], grid=True)   # slices use the true x
        nul = evalx.null_gaps(M, fam, n_cal, alpha, 100, rng, allfams=FAMS_ALL)
        nulg = evalx.null_gaps(M, fam, n_cal, alpha, 100, rng, allfams=FAMS_ALL + ("xg", "x3"))["all"]
        Fd2, Fc2, Ft2 = (gen.feats(a, 2) for a in (xd, xc, xt))
        Fd3, Fc3, Ft3 = (gen.feats(a, 3) for a in (xd, xc, xt))
        meths = {}   # name -> dict(cover, geom, scale, sig_te (radius multiplier at test pts), sig_cal, qs, r2, r2_orc)
        for g in GEOMS:
            Tf = Tg[g]
            rd = np.linalg.norm(Tf(yd) - Tf(phd), axis=1)
            rc = np.linalg.norm(Tf(yc) - Tf(phc), axis=1)
            rt = np.linalg.norm(Tf(yt) - Tf(pht), axis=1)
            ld, lt_ = np.log(rd + 1e-12), np.log(rt + 1e-12)
            sig = {"none": (np.ones(len(rc)), np.ones(len(rt)))}
            r2 = {"none": np.nan}
            if "loc" in scales:
                f = _loc_fit(phd, ld)
                sig["loc"] = (np.exp(f(phc)), np.exp(f(pht))); r2["loc"] = _r2(lt_, f(pht))
            for nm, (Fd, Fc, Ft) in (("xa2", (Fd2, Fc2, Ft2)), ("xa3", (Fd3, Fc3, Ft3))):
                if nm in scales or (nm == "xa2" and "mxa" in scales):
                    f = _ridge_fit(Fd, ld)
                    sig[nm] = (np.exp(f(Fc)), np.exp(f(Ft))); r2[nm] = _r2(lt_, f(Ft))
            if "orc" in scales:
                o = olog[(v, g)]
                oc, ot = o[: len(rc)], o[len(rc):]
                sig["orc"] = (np.exp(oc), np.exp(ot)); r2["orc"] = _r2(lt_, ot)
            for sname in scales:
                if sname == "mxa":
                    sc_c, sc_t = sig["xa2"]
                    e = np.quantile(sc_c, [1 / 3, 2 / 3]); bc_, bt_ = np.searchsorted(e, sc_c), np.searchsorted(e, sc_t)
                    q = np.array([S.conf_threshold(rc[bc_ == b], alpha) for b in range(3)])
                    cover = rt <= q[bt_]; rad = q[bt_]
                    meths[f"{g}.mxa"] = dict(cover=cover, geom=g, scale="mxa", rad=rad, r2=r2.get("xa2", np.nan))
                    continue
                if sname not in sig:
                    continue
                sc_c, sc_t = sig[sname]
                q = S.conf_threshold(rc / sc_c, alpha)
                meths[f"{g}.{sname}"] = dict(cover=(rt / sc_t) <= q, geom=g, scale=sname, rad=q * sc_t, r2=r2[sname])
            if mcls and g in ("euc", "pw"):
                bc_, bt_ = phc.argmax(1), pht.argmax(1)
                q = np.array([S.conf_threshold(rc[bc_ == b], alpha) if (bc_ == b).sum() > 9 else np.inf for b in range(K)])
                meths[f"{g}.mcls"] = dict(cover=rt <= q[bt_], geom=g, scale="mcls", rad=q[bt_], r2=np.nan)
        # decision rule v2 (rev. 4): chosen geometry copied from the fixed (unscaled) rows
        bh = info[v]["beta_hat"]
        gv2 = "euc" if bh < 0.25 else ("hel" if bh < 0.75 else ("ait" if info[v]["bm"] < 0.01 else "hel"))
        meths["v2.none"] = dict(meths[f"{gv2}.none"], geom="v2", v2_geom=gv2)
        perm = rng.permutation(len(yt))   # permutation null: same cross-geometry correlation, conditional coverage exact
        for g in GEOMS:
            for sname in ("none", "xa2"):
                if f"{g}.{sname}" in meths:
                    d0 = meths[f"{g}.{sname}"]
                    meths[f"nullperm.{g}.{sname}"] = dict(d0, cover=d0["cover"][perm], geom="null." + g, rad=d0["rad"])
        r2_orc = {g: meths.get(f"{g}.orc", {}).get("r2", np.nan) for g in GEOMS}
        for name, d in meths.items():
            cv = d["cover"]
            gp = evalx.gaps(cv, M, fam, alpha, allfams=FAMS_ALL)
            qq = evalx.q_stat(cv, M, fam, n_cal, alpha)
            r = dict(meta, predictor=v, method=name, geom=d["geom"], scale=d["scale"], cov=float(cv.mean()),
                     ws=evalx.worst_slice_heldout(cv, M, alpha, rng=rng), r2=d["r2"],
                     r2_orc=r2_orc.get(d["geom"], np.nan), v2_geom=d.get("v2_geom", ""), **info[v],
                     zero_frac=float((yt == 0).mean()))
            for f_ in np.unique(fam):
                r[f"gap_{f_}"] = gp[f_]; r[f"exc_{f_}"] = gp[f_] - nul[f_]; r[f"Q_{f_}"] = qq[f_]
            r["gap_all"] = gp["all"]; r["exc_all"] = gp["all"] - nul["all"]
            r["Q_sum"] = qq["min"] + qq["cls"] + qq["x"]
            allg = max(gp["all"], gp["xg"], gp["x3"]); r["exc_allg"] = allg - nulg
            rows.append(r)
        if volume and nvol:
            idx = rng.choice(len(pht), min(nvol, len(pht)), replace=False)
            names = [k for k in meths if not k.startswith(("v2.", "nullperm."))]
            gidx = [GEOMS.index(meths[k]["geom"]) for k in names]
            rad = np.stack([meths[k]["rad"][idx] * np.ones(len(idx)) for k in names])
            nf = [(lambda Tf: (lambda yy, p_: np.linalg.norm(Tf(yy) - Tf(p_), axis=-1)))(Tg[g]) for g in GEOMS]
            L, E = evalx.log_volume_multi(nf, gidx, rad, pht[idx], rng)
            vol = {}
            for j, k in enumerate(names):
                ok = E[j] >= 50
                vol[k] = (float(L[j][ok].mean()) if ok.any() else np.nan, float(ok.mean()))
            vol["v2.none"] = vol[f"{meths['v2.none']['v2_geom']}.none"]
            for r in rows:
                if r["predictor"] == v and r["method"] in vol:
                    r["logvol"], r["vol_ok"] = vol[r["method"]]
    return rows
