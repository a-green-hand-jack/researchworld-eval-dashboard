"""H19 (Brief rev. 8, R10): audit-and-select. Seven fixed candidates, a validation split, the 1-SE-fallback rule, outcomes on random slice directions and on a second
held-out family; data-matched (calibration + validation) versions of every fixed method; GCC, E-rq, kNN local weights and an ilr local-covariance ellipsoid as
descriptive baselines. Protocol: results/h19_protocol.md (v2).

Candidates (calibrated on the calibration split, all marginally valid):
  E-none  Euclid score r = ||y - p-hat||, no scale          E-mpn   Euclid Mondrian on terciles of ||p-hat||
  E-rs    r / sigma-hat-gb                                  E-mcls  Euclid Mondrian on the argmax class of p-hat
  E-mq    Euclid Mondrian on quintiles of sigma-hat-gb      H-none  Hellinger score (norm of sqrt(y) - sqrt(p-hat))
  H-mq    Hellinger Mondrian on the same sigma-hat-gb (Euclid RMS) quintiles
  H-rs    (descriptive, not selectable) Hellinger score / sigma-hat-gb
sigma-hat-gb: HistGradientBoostingRegressor (as H16) fitted on the diagnostic split to the squared Euclid residual norm; sigma-hat = sqrt(max(f, 1% of the mean squared residual)).
Baselines: E-rq (Euclid score / gradient-boosted 0.9-quantile regression of r, diagnostic split), GCC (authors' package, vendored; class {1, 4 sigma-hat-gb quintile dummies,
K-1 argmax-class dummies, linear in the covariates}), kNN (Euclid score, threshold from the k = 10% of n_cal nearest calibration points in the covariate space), ilr-ell
(Mahalanobis score in ilr coordinates, local covariance from the k = 10% of n_diag nearest diagnostic residuals, ridge), E-orc (synthetic S cells: Euclid score / oracle RMS sigma(x)).
Matched versions (suffix |m): the same method calibrated on calibration + the first n_val (1000) validation rows.
Outcomes (test split): exc_rand = mean over 20 random unit directions (terciles of the projection) of [max |slice coverage - 0.9| - exact-null median of that direction's max];
exc_rand_max = max over directions of the same; exc_pool60 = max over all 60 slices minus the null of that max (the rev. 7 definition); exc_hold2 = mean over the four families
{terciles of ||x||, sign of x1x2, x2x3, x1x3} of the null-subtracted max gap; exc_unseen = max(class, min-component, entropy) as H16; exc_sel on F_sel.
Rule: S_val(c) = null-subtracted max gap on the validation split over F_sel = {argmax-class slices, terciles of each selection coordinate}; paired bootstrap (B = 200)
of the validation items for the standard error of S_val(E-none) - S_val(c*); c* = argmin S_val; if the difference is < 1 SE, take E-none."""
import numpy as np
from scipy.spatial import cKDTree
from sklearn.ensemble import HistGradientBoostingRegressor
from . import gen, predictor, scores as S, evalx
from .runner import SIZES
from .factorial import _tfun

CANDS = ("E-none", "E-rs", "E-mq", "E-mpn", "H-none", "H-mq", "E-mcls")
EXTRA = ("H-rs",)
BASES = ("E-rq", "GCC", "kNN", "ilr-ell")
ORC = "E-orc"
NV_SWEEP = (500, 1000, 2000)
NV_MAX = 2000
NDIR = 20
LAMS = np.array([0.55, 0.65, 0.75, 0.85, 0.92, 1.0, 1.08, 1.18, 1.3, 1.5, 1.75, 2.0, 2.4])   # radius scale grid for the matched-volume gap
BOOT_B = 200
ALPHA = 0.1
S_ORACLE_FAMS = ("hadd2", "hln4", "cdir4", "hmix4", "hmix5")


def gb(loss=None, quantile=None):
    kw = dict(max_iter=100, learning_rate=0.1, max_depth=3, min_samples_leaf=40, early_stopping=False, random_state=0)
    if loss:
        kw.update(loss=loss, quantile=quantile)
    return HistGradientBoostingRegressor(**kw)


def tercile_rows(zc, zt):
    e = np.quantile(zc, [1 / 3, 2 / 3])
    b = np.searchsorted(e, zt)
    return [b == j for j in range(3)]


def dir_matrix(Rc, Rt, U):
    """terciles of the projection on each unit direction (rows of U); edges from the calibration split. Returns M (3*len(U), m) and the direction id of each row."""
    rows, did = [], []
    for k, u in enumerate(U):
        rows += tercile_rows(Rc @ u, Rt @ u)
        did += [k] * 3
    return np.array(rows), np.array(did)


def sel_matrix(phc, ph_x, Zc, Zx):
    """selection families F_sel for the items (ph_x, Zx): argmax-class slices and terciles of every selection coordinate (edges from the calibration split)."""
    am = ph_x.argmax(1)
    rows = [am == k for k in range(phc.shape[1])]
    for j in range(Zc.shape[1]):
        rows += tercile_rows(Zc[:, j], Zx[:, j])
    return np.array(rows)


def hold2_matrix(Zc, Zt):
    """F_hold2 = {terciles of ||x||, sign of x1x2, x2x3, x1x3} (x = the selection coordinates; the first three). Returns M and the family id of each row."""
    rows = tercile_rows(np.linalg.norm(Zc[:, :3], axis=1), np.linalg.norm(Zt[:, :3], axis=1)); fam = [0, 0, 0]
    for f, (a, b) in enumerate(((0, 1), (1, 2), (0, 2)), start=1):
        s = Zt[:, a] * Zt[:, b]
        rows += [s > 0, s <= 0]; fam += [f, f]
    return np.array(rows), np.array(fam)


def cell_dirs(K, tv, d=3, base=195_000_000):
    rng = np.random.default_rng(base + 100_000 * K + 1000 * int(round(tv * 100)))
    U = rng.normal(size=(NDIR, d))
    return U / np.linalg.norm(U, axis=1, keepdims=True)


def _gaps(cv, Mf, cnt, minsize=30):
    cov = (Mf @ cv.astype(float)) / np.maximum(cnt, 1)
    d = np.abs(cov - (1 - ALPHA))
    d[cnt < minsize] = 0
    return d


def _boot_gaps(CV, Mf, W, minsize=30):
    """CV (c, n) boolean covers, Mf (S, n), W (n, B) bootstrap counts -> (c, B) max-slice gaps."""
    cnt = Mf @ W
    out = np.empty((len(CV), W.shape[1]))
    for i, cv in enumerate(CV):
        cov = (Mf @ (W * cv[:, None].astype(float))) / np.maximum(cnt, 1)
        d = np.abs(cov - (1 - ALPHA))
        d[cnt < minsize] = 0
        out[i] = d.max(0)
    return out


def _boot_dirmean(CV, Mf, W, nd, minsize=30):
    """as _boot_gaps for rows grouped in nd directions of 3 slices: (c, B) mean over directions of the per-direction max gap (null not subtracted)."""
    cnt = Mf @ W
    out = np.empty((len(CV), W.shape[1]))
    for i, cv in enumerate(CV):
        cov = (Mf @ (W * cv[:, None].astype(float))) / np.maximum(cnt, 1)
        d = np.abs(cov - (1 - ALPHA))
        d[cnt < minsize] = 0
        out[i] = d.reshape(nd, 3, -1).max(1).mean(0)
    return out


def gcc_thresholds(Phi_c, s_c, Phi_t, alpha=ALPHA):
    """GCC cutoff t(x) per test point with the authors' exact computation (compconf.third_party.condconf_gcc, quantile 1-alpha, not randomised). Returns (t, n_fail)."""
    from .third_party.condconf_gcc import CondConf
    cc = CondConf(lambda x, y: y, lambda x: x)
    cc.setup_problem(Phi_c, s_c)
    out = np.empty(len(Phi_t)); fail = 0
    for i in range(len(Phi_t)):
        try:
            out[i] = float(np.asarray(cc.predict(1 - alpha, Phi_t[i], lambda s, x: s)).reshape(-1)[0])
        except Exception:
            out[i] = np.inf; fail += 1
    return out, fail


def helmert(K):
    """orthonormal basis (K, K-1) of the sum-zero subspace (ilr coordinates of a clr vector are clr @ V)."""
    V = np.zeros((K, K - 1))
    for j in range(1, K):
        V[:j, j - 1] = 1.0 / j
        V[j, j - 1] = -1.0
        V[:, j - 1] *= np.sqrt(j / (j + 1.0))
    return V


def local_cov_inv(Zq, Zd, Ed, k):
    """inverse of the ridge-regularised covariance of the k nearest diagnostic ilr residuals (rows of Ed, covariates Zd) for each query row of Zq. Returns (n, p, p)."""
    p = Ed.shape[1]
    tree = cKDTree(Zd)
    out = np.empty((len(Zq), p, p))
    for a in range(0, len(Zq), 500):
        _, nb = tree.query(Zq[a:a + 500], k=k)
        E = Ed[nb]                                                   # (b, k, p)
        E = E - E.mean(1, keepdims=True)
        C = np.einsum("bki,bkj->bij", E, E) / (k - 1)
        tr = np.trace(C, axis1=1, axis2=2) / p
        C = C + 1e-3 * tr[:, None, None] * np.eye(p)[None]
        out[a:a + 500] = np.linalg.inv(C)
    return out


def knn_thresholds(Zcal, scal, Zq, k):
    """kNN-localised split conformal: for each query x, the ceil((k+1)(1-alpha))-th smallest score among the k nearest calibration points (approximately valid)."""
    tree = cKDTree(Zcal)
    _, nb = tree.query(Zq, k=k)
    j = int(np.ceil((k + 1) * (1 - ALPHA))) - 1
    return np.partition(scal[nb], j, axis=1)[:, j]


def run_core(ctx, rng, rng_boot, nvs=NV_SWEEP, gcc_reps=True, nvol=12, meta=None, matched=True, test_boot=0, main_nv=1000, rng_orc=None):
    """ctx keys: K; compositions yd, phd, yc, phc, yv, phv, yt, pht (validation block of >= max(nvs) rows); Xd, Xc, Xv, Xt covariates for sigma-hat; Xg* covariates for GCC (linear part);
    Z* selection coordinates (also the covariates of kNN / ilr-ell and the coordinates of F_hold2); R* random-direction coordinates; U directions; optional oc, ot (oracle RMS
    sigma(x) on the calibration, test split) and ov (validation block). Returns the list of per-method rows."""
    K = ctx["K"]; n_cal = len(ctx["yc"]); m = len(ctx["yt"])
    Teu, Thel = _tfun("euc", 1.0), _tfun("hel", 1.0)
    clr = lambda y: S.T(y, 0)
    V = helmert(K)
    splits = "dcvt"
    F = {s: {} for s in splits}
    for s in splits:
        y, ph = ctx["y" + s], ctx["ph" + s]
        F[s]["rE"] = np.linalg.norm(Teu(y) - Teu(ph), axis=1)
        F[s]["rH"] = np.linalg.norm(Thel(y) - Thel(ph), axis=1)
        F[s]["nb"] = np.linalg.norm(ph, axis=1)
        F[s]["cls"] = ph.argmax(1)
        F[s]["E"] = (clr(y) - clr(ph)) @ V
    rd = F["d"]["rE"]
    fl = 0.01 * (rd ** 2).mean()
    mdl = gb().fit(ctx["Xd"], rd ** 2)
    qm = gb("quantile", 1 - ALPHA).fit(ctx["Xd"], rd)
    qfl = 0.01 * rd.mean()
    mu_z, sd_z = ctx["Zd"].mean(0), ctx["Zd"].std(0) + 1e-12
    k_d = max(int(0.1 * len(rd)), 4 * (K - 1))
    for s in splits:
        F[s]["sig"] = np.sqrt(np.maximum(mdl.predict(ctx["X" + s]), fl))
        F[s]["qh"] = np.maximum(qm.predict(ctx["X" + s]), qfl)
        F[s]["Zs"] = (ctx["Z" + s] - mu_z) / sd_z
        F[s]["Xg"] = ctx["Xg" + s]
    for s in "cvt":
        F[s]["Si"] = local_cov_inv(F[s]["Zs"], F["d"]["Zs"], F["d"]["E"], k_d)
        F[s]["mh"] = np.sqrt(np.einsum("ni,nij,nj->n", F[s]["E"], F[s]["Si"], F[s]["E"]))
    if "oc" in ctx:
        F["c"]["orc"], F["t"]["orc"] = ctx["oc"], ctx["ot"]
        F["v"]["orc"] = ctx["ov"]
    nvm = main_nv
    F["vm"] = {k: v[:nvm] for k, v in F["v"].items()}               # validation rows used by the matched versions

    thr = lambda a: S.conf_threshold(a, ALPHA)

    def build(calkeys, evals, with_gcc):
        """radii of every method for the splits in evals, calibrated on the concatenation of the splits in calkeys."""
        cat = lambda key: np.concatenate([F[s][key] for s in calkeys])
        rE, rH, sig, nb, cl, qh, mh = (cat(k) for k in ("rE", "rH", "sig", "nb", "cls", "qh", "mh"))
        n = len(rE)
        out = {}

        def ball(name, geom, sc, den_key):
            q = thr(sc / (cat(den_key) if den_key else 1.0))
            out[name] = dict(geom=geom, rad={s: q * (F[s][den_key] if den_key else np.ones(len(F[s]["rE"]))) for s in evals})

        def mond(name, geom, sc, key, nbn):
            if nbn is None:
                bc = cat("cls"); f = lambda s: F[s]["cls"]; nb_ = K
            else:
                e = np.quantile(cat(key), np.linspace(0, 1, nbn + 1)[1:-1]); bc = np.searchsorted(e, cat(key)); f = lambda s: np.searchsorted(e, F[s][key]); nb_ = nbn
            q = np.array([thr(sc[bc == b]) if (bc == b).any() else np.inf for b in range(nb_)])
            out[name] = dict(geom=geom, rad={s: q[f(s)] for s in evals})

        ball("E-none", "euc", rE, None)
        ball("E-rs", "euc", rE, "sig")
        mond("E-mq", "euc", rE, "sig", 5)
        mond("E-mpn", "euc", rE, "nb", 3)
        ball("H-none", "hel", rH, None)
        mond("H-mq", "hel", rH, "sig", 5)
        mond("E-mcls", "euc", rE, None, None)
        ball("H-rs", "hel", rH, "sig")
        ball("E-rq", "euc", rE, "qh")
        ball("ilr-ell", "ilr", mh, None)
        if "orc" in F["c"] and all("orc" in F[s] for s in calkeys):
            ball(ORC, "euc", rE, "orc")
        # kNN local weights (test split only): k = 10% of the calibration size
        kk = max(int(0.1 * n), 10)
        Zcal = np.concatenate([F[s]["Zs"] for s in calkeys])
        out["kNN"] = dict(geom="euc", rad={"t": knn_thresholds(Zcal, rE, F["t"]["Zs"], kk)})
        if with_gcc:
            qe = np.quantile(sig, [0.2, 0.4, 0.6, 0.8])
            def Phi(s_):
                Dq = np.stack([np.searchsorted(qe, F[s_]["sig"]) == j for j in range(1, 5)], 1).astype(float)
                Dc = np.stack([F[s_]["cls"] == k for k in range(1, K)], 1).astype(float)
                return np.hstack([np.ones((len(F[s_]["sig"]), 1)), Dq, Dc, F[s_]["Xg"]])
            Phi_c = np.vstack([Phi(s) for s in calkeys])
            tg, gf = gcc_thresholds(Phi_c, rE, Phi("t"))
            out["GCC"] = dict(geom="euc", rad={"t": tg}, gfail=gf)
        return out

    A = build(("c",), ("t", "v"), gcc_reps)
    Bm = build(("c", "vm"), ("t",), gcc_reps) if matched else {}
    names = list(A) + [k + "|m" for k in Bm]
    meths = dict(A)
    meths.update({k + "|m": v for k, v in Bm.items()})
    for k, d in meths.items():
        d["score"] = {"euc": F["t"]["rE"], "hel": F["t"]["rH"], "ilr": F["t"]["mh"]}[d["geom"]]
        d["n_eff"] = n_cal + (nvm if k.endswith("|m") else 0)

    # ---- slice matrices on the test split
    Mu, fu = evalx.slice_matrix(ctx["phc"], ctx["pht"])
    Mr, did = dir_matrix(ctx["Rc"], ctx["Rt"], ctx["U"])
    Mh, fh = hold2_matrix(ctx["Zc"], ctx["Zt"])
    has2 = "U2" in ctx                                              # H20 B2: a second direction set (the coordinates the predictor sees), outcome exc_rand2
    if has2:
        Mr2, did2 = dir_matrix(ctx["R2c"], ctx["R2t"], ctx["U2"])
    Msel_t = sel_matrix(ctx["phc"], ctx["pht"], ctx["Zc"], ctx["Zt"])
    fs = np.array(["sel"] * len(Msel_t))
    Mf = {k: v.astype(float) for k, v in (("u", Mu), ("r", Mr), ("h", Mh), ("s", Msel_t))}
    if has2:
        Mf["r2"] = Mr2.astype(float)
    cn = {k: v.sum(1) for k, v in Mf.items()}
    nulls = {}
    for ne in sorted({d["n_eff"] for d in meths.values()}):
        nulls[ne] = dict(u=evalx.null_gaps(Mu, fu, ne, ALPHA, 100, rng), r=evalx.null_gaps(Mr, did, ne, ALPHA, 100, rng), h=evalx.null_gaps(Mh, fh, ne, ALPHA, 100, rng),
                         s=evalx.null_gaps(Msel_t, fs, ne, ALPHA, 100, rng)["sel"])
        if has2:
            nulls[ne]["r2"] = evalx.null_gaps(Mr2, did2, ne, ALPHA, 100, rng)
    dids, fhs = np.unique(did), np.unique(fh)

    def outcome(cv, ne, short=False):
        nu = nulls[ne]
        o = {}
        dr = _gaps(cv, Mf["r"], cn["r"])
        pdir = np.array([dr[did == k].max() - nu["r"][k] for k in dids])
        o["exc_rand"] = float(pdir.mean())
        if has2:
            d2 = _gaps(cv, Mf["r2"], cn["r2"])
            o["exc_rand2"] = float(np.mean([d2[did2 == k].max() - nu["r2"][k] for k in np.unique(did2)]))
        dh = _gaps(cv, Mf["h"], cn["h"])
        o["exc_hold2"] = float(np.mean([dh[fh == f].max() - nu["h"][f] for f in fhs]))
        du = _gaps(cv, Mf["u"], cn["u"])
        o["exc_unseen"] = max(float(du[fu == f_].max() - nu["u"][f_]) for f_ in ("min", "ent", "cls"))
        if short:
            return o
        o["exc_rand_max"] = float(pdir.max())
        o["exc_pool60"] = float(dr.max() - nu["r"]["all"])
        for f_ in ("min", "ent", "cls"):
            o["exc_" + f_] = float(du[fu == f_].max() - nu["u"][f_])
        o["exc_sel"] = float(_gaps(cv, Mf["s"], cn["s"]).max() - nu["s"])
        return o

    # ---- matched volume (radius scale lambda so that the mean log-volume equals that of E-none at lambda = 1)
    idx = rng.choice(m, min(nvol, m), replace=False)
    Sinv_pts = F["t"]["Si"][idx]

    def nf_ilr(yy, p_, i):
        e = (clr(yy) - clr(p_)) @ V
        return np.sqrt(np.einsum("ni,ij,nj->n", e, Sinv_pts[i], e))

    nf = [lambda yy, p_, i: np.linalg.norm(Teu(yy) - Teu(p_), axis=-1), lambda yy, p_, i: np.linalg.norm(Thel(yy) - Thel(p_), axis=-1), nf_ilr]
    gix = {"euc": 0, "hel": 1, "ilr": 2}
    gi, rr_ = [], []
    nl = len(LAMS) if matched else 1
    for k in names:
        for lam in (LAMS if matched else [1.0]):
            gi.append(gix[meths[k]["geom"]]); rr_.append(meths[k]["rad"]["t"][idx] * lam)
    L, E = evalx.log_volume_multi(nf, gi, np.stack(rr_), ctx["pht"][idx], rng, with_index=True)
    l1 = list(LAMS).index(1.0) if matched else 0
    Lm = {}
    for j, k in enumerate(names):
        Lj, Ej = L[j * nl:(j + 1) * nl], E[j * nl:(j + 1) * nl]
        ok = Ej >= 50
        Lm[k] = np.array([Lj[a][ok[a]].mean() if ok[a].any() else np.nan for a in range(nl)])
        meths[k]["okfrac"] = float(ok[l1].mean())
    ref = Lm["E-none"][l1]
    # ---- per-method outcomes
    rows, covs_t = [], {}
    for k in names:
        d = meths[k]
        cv = d["score"] <= d["rad"]["t"]
        covs_t[k] = cv
        o = outcome(cv, d["n_eff"])
        r = dict(meta or {}, method=k, geom=d["geom"], n_eff=d["n_eff"], cov=float(cv.mean()), logvol=float(Lm[k][l1]), vol_ok=d["okfrac"], **o)
        if k.startswith("GCC"):
            r["gcc_fail"] = d["gfail"]
        if matched:
            lv = np.maximum.accumulate(np.nan_to_num(Lm[k], nan=-1e9))
            if np.isfinite(ref) and (lv[0] <= ref <= lv[-1]) and np.isfinite(Lm[k]).all():
                lam = float(np.exp(np.interp(ref, lv, np.log(LAMS))))
                cvm = d["score"] <= lam * d["rad"]["t"]
                om = outcome(cvm, d["n_eff"], short=True)
                r.update({f"mv_{a}": b for a, b in om.items()}); r["mv_lam"] = lam; r["mv_cov"] = float(cvm.mean())
            else:
                r["mv_lam"] = np.nan
        rows.append(r)
    # ---- F_sel / random-direction overlap (mean over directions of the largest |phi| between a direction's tercile indicators and any F_sel indicator), test split
    Ms, Mrf = Msel_t.astype(float), Mr.astype(float)
    Ms_ = (Ms - Ms.mean(1, keepdims=True)) / (Ms.std(1, keepdims=True) + 1e-12)
    Mr_ = (Mrf - Mrf.mean(1, keepdims=True)) / (Mrf.std(1, keepdims=True) + 1e-12)
    cor = np.abs(Mr_ @ Ms_.T) / m
    corr_dir_sel = float(np.mean([cor[did == k].max() for k in dids]))
    # ---- selection on the validation block
    byname = {r["method"]: r for r in rows}
    rule_rows = []
    for nv in nvs:
        Msel_v = sel_matrix(ctx["phc"], ctx["phv"][:nv], ctx["Zc"], ctx["Zv"][:nv])
        fsv = np.array(["sel"] * len(Msel_v))
        nul_v = evalx.null_gaps(Msel_v, fsv, n_cal, ALPHA, 100, rng)["sel"]
        Mv = Msel_v.astype(float); cv_cnt = Mv.sum(1)
        sv_score = {"euc": F["v"]["rE"], "hel": F["v"]["rH"]}
        CV = np.array([sv_score[A[k]["geom"]][:nv] <= A[k]["rad"]["v"][:nv] for k in CANDS])
        sv = np.array([_gaps(c_, Mv, cv_cnt).max() for c_ in CV]) - nul_v
        W = rng_boot.multinomial(nv, np.full(nv, 1.0 / nv), size=BOOT_B).T.astype(float)
        gb_ = _boot_gaps(CV, Mv, W)
        diff = gb_[0][None, :] - gb_                                     # S_val(E-none) - S_val(c) per bootstrap draw
        se = diff.std(axis=1, ddof=1)
        cs = int(np.argmin(sv))                                          # first minimum; E-none first on ties
        choice = 0 if (cs == 0 or (sv[0] - sv[cs]) < se[cs]) else cs
        # validation-bootstrap distribution of the rule's choice (same rule applied to each bootstrap draw, with the observed SEs)
        raw_b = np.argmin(gb_, axis=0)
        ch_b = np.where((raw_b == 0) | ((gb_[0] - gb_[raw_b, np.arange(BOOT_B)]) < se[raw_b]), 0, raw_b)
        r = dict(byname[CANDS[choice]]); r["method"] = f"RULE{nv}"; r["nv"] = nv; r["choice"] = choice; r["cs_raw"] = cs; r["se_sel"] = float(se[cs]); r["d_sel"] = float(sv[0] - sv[cs])
        r["corr_dir_sel"] = corr_dir_sel
        for k_ in ("E-rq",):                                              # H20: validation-split audit gap of D (= E-rq, calibration only) on F_sel, same null as the candidates
            CVx = np.array([sv_score[A[k_]["geom"]][:nv] <= A[k_]["rad"]["v"][:nv]])
            r[f"sval_{k_}"] = float(_gaps(CVx[0], Mv, cv_cnt).max() - nul_v)
        for i, k in enumerate(CANDS):
            r[f"sval_{k}"] = float(sv[i]); r[f"bfreq_{k}"] = float((ch_b == i).mean())
        if test_boot and nv == main_nv:                                   # real data: paired test-item bootstrap of exc_rand(rule) - exc_rand(c), c unmatched and matched
            Wt = rng_boot.multinomial(m, np.full(m, 1.0 / m), size=test_boot).T.astype(float)
            kk_ = list(CANDS) + [k + "|m" for k in CANDS if k + "|m" in covs_t]
            ex_ = [k for k in ("E-rq", "GCC") if k in covs_t]
            CT = np.array([covs_t[k] for k in kk_] + [covs_t[CANDS[choice]]] + [covs_t[k] for k in ex_])
            gbt = _boot_dirmean(CT, Mrf, Wt, len(dids))
            for i, k in enumerate(kk_):
                r[f"bsd_vs_{k}"] = float((gbt[len(kk_)] - gbt[i]).std(ddof=1))
            if "E-rq" in ex_:                                             # H20: paired bootstrap SD of exc_rand(D) - exc_rand(m), D = E-rq
                gD = gbt[len(kk_) + 1 + ex_.index("E-rq")]
                for k in ("E-none", "E-mq"):
                    r[f"bsdD_vs_{k}"] = float((gD - gbt[kk_.index(k)]).std(ddof=1))
                r["bsdD_vs_RULE"] = float((gD - gbt[len(kk_)]).std(ddof=1))
                if "GCC" in ex_:
                    r["bsdD_vs_GCC"] = float((gD - gbt[len(kk_) + 1 + ex_.index("GCC")]).std(ddof=1))
        rule_rows.append(r)
    return rows + rule_rows


def run_rep_h19(family, K, tv, seed, sizes=None, pop_seed=0, gcc_reps=True, nvol=12, matched=True):
    sz = dict(SIZES); sz.update(sizes or {})
    rng = np.random.default_rng(seed + 1)               # null medians, volume points, volume proposals
    rng_boot = np.random.default_rng(seed + 19)         # validation-item bootstrap of the rule
    rng_orc = np.random.default_rng(seed + 2)           # oracle-sigma Monte Carlo
    pop = gen.Population(K, pop_seed)
    par = gen.tune(family, K, tv, pop)
    nv_max = NV_MAX
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"] + nv_max
    x, p, y = gen.draw(pop, family, par, ntot, np.random.default_rng(seed))
    xv = x[:, :3].copy()
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]; i3 = i2 + sz["ncal"]; i4 = i3 + sz["m"]
    ltype = "clr" if family in gen.LOGISTIC_FAMILIES else "ce"
    pr = predictor.SoftmaxReg(3, ltype).fit(xv[:i1], y[:i1])
    ph = np.maximum(pr.predict(xv), 1e-12); ph /= ph.sum(1, keepdims=True)
    sl = dict(d=slice(i1, i2), c=slice(i2, i3), t=slice(i3, i4), v=slice(i4, ntot))
    ctx = dict(K=K, U=cell_dirs(K, tv))
    for s, a in sl.items():
        ctx["y" + s] = y[a]; ctx["ph" + s] = ph[a]; ctx["X" + s] = xv[a]; ctx["Xg" + s] = xv[a]; ctx["Z" + s] = xv[a]; ctx["R" + s] = xv[a]
    if family in S_ORACLE_FAMS:
        from .h16 import oracle_rms
        ctx["oc"] = oracle_rms(family, par, x[sl["c"]], p[sl["c"]], ph[sl["c"]], rng_orc)
        ctx["ot"] = oracle_rms(family, par, x[sl["t"]], p[sl["t"]], ph[sl["t"]], rng_orc)
        ctx["ov"] = oracle_rms(family, par, x[sl["v"]][:1000], p[sl["v"]][:1000], ph[sl["v"]][:1000], rng_orc)
    meta = dict(family=family, K=K, tv=tv, seed=seed, n_cal=sz["ncal"], m=sz["m"])
    return run_core(ctx, rng, rng_boot, NV_SWEEP, gcc_reps, nvol, meta, matched)
