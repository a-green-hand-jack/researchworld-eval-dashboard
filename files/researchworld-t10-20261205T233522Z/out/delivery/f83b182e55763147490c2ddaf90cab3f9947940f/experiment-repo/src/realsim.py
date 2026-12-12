"""Coverage / width simulation at fixed inputs on a labelled pool (E3, E7).

Pool = all rows with (Y, f, X).  Each repetition draws n+N distinct rows without replacement; the first n are
'labeled', the rest 'unlabeled' (labels hidden).  Target = pool mean of Y.  All methods see the same draw
(paired).  Randomness of a repetition: the draw (which rows, which split) and the cross-fitting fold partition,
both from SeedSequence([root, crc32(cell key), rep]) so results do not depend on sharding.
"""
import os
import zlib
import numpy as np
from . import estimators as E
from . import learners as Ln

ROOT_SEED = 20261206


def load_pool(name, ddir="data/"):
    if name.startswith("e4_"):  # constructed predictor (scripts/e4_build.py): Y, f, X
        d = np.load(f"{ddir.rstrip('/')}/e4/pools/{name[3:]}.npz")
        return d["Y"].astype(float), np.column_stack([d["f"].astype(float), d["X"].astype(float)])
    from ppi_py.datasets import load_dataset
    d = load_dataset(ddir, name)
    Y, f = d["Y"].astype(float), d["Yhat"].astype(float)
    if name == "alphafold":
        X = np.column_stack([d["phosphorylated"], d["ubiquitinated"], d["acetylated"]]).astype(float)
    elif name.startswith("census_"):
        X = d["X"].astype(float)
    else:
        X = np.zeros((len(Y), 0))
    return Y, np.column_stack([f, X])


def oracle_names(hasX):
    return ["oracle_spline"] + (["oracle_add"] if hasX else [])


def pool_oracles(Y, Zp):
    """Not-a-method floors: g fit by OLS on ALL pool rows (labels of the whole pool), spline in f [+ linear X]."""
    out = {}
    for kind, nm in (("spline", "oracle_spline"), ("add", "oracle_add")):
        if nm == "oracle_add" and not _hasX(Zp):
            continue
        L = Ln.LinearBasis(kind).prepare(Zp)
        out[nm] = L.B(Zp) @ L.fit(Zp, Y)
    return out


def _hasX(Zp):
    return Zp.shape[1] > 1 and bool((Zp[:, 1:].std(0) > 0).any())


def _diag_learners(learners, hasX=False):
    """E6 diagnostic rows (env E6_DIAG=1, E4 job only): labeled-only CV estimate of V_r/sigma^2 for the spline learner
    (and the additive learner when X exists), computed from the out-of-fold residuals of the affine fit and of that
    learner in the same repetition.  Needs 'affine' and the learner in `learners`.  Consumes no random numbers."""
    if os.environ.get("E6_DIAG") != "1" or "affine" not in learners:
        return []
    return [L for L in ("spline", "add") if L in learners and (L != "add" or hasX)]


def method_names(learners, hasX=False):
    names = ["classical", "ppi", "ppipp", "ppipp_free"] + oracle_names(hasX)
    for L in learners:
        if L == "strat":
            names += ["stratppi", "stratppi_fixedw"]
            continue
        names += [f"pool_{L}", f"tuned_{L}", f"cross_{L}"]
    return names + [f"diag_{L}" for L in _diag_learners(learners, hasX)]


def one_rep(Y, Zp, n, N, learners, K, seed_key, rep, root=ROOT_SEED, orc=None):
    rng = np.random.default_rng(np.random.SeedSequence([root, zlib.crc32(seed_key.encode()), rep]))
    idx = rng.choice(len(Y), n + N, replace=False)
    li, ui = idx[:n], idx[n:]
    Yl, Zl, Zu = Y[li], Zp[li], Zp[ui]
    fl, fu = Zl[:, 0], Zu[:, 0]
    Zall = np.vstack([Zl, Zu])
    out = {}  # name -> (theta, var0, var1, lam)

    def add(name, gl, gu, lam):
        t0, v0 = E.family(Yl, gl, gu, lam, 0)
        _, v1 = E.family(Yl, gl, gu, lam, 1)
        out[name] = (t0, v0, v1, lam)

    add("classical", np.zeros(n), np.zeros(N), 0.0)
    add("ppi", fl, fu, 1.0)
    add("ppipp", fl, fu, E.lam_ppipp(Yl, fl, fu))
    add("ppipp_free", fl, fu, E.lam_ppipp(Yl, fl, fu, clip=False))
    if "strat" in learners:
        t0, v0, v1, v0f, v1f = E.stratppi(Yl, fl, fu)
        out["stratppi"] = (t0, v0, v1, np.nan)
        out["stratppi_fixedw"] = (t0, v0f, v1f, np.nan)
    rho = E.lam_pool(n, N)
    oof = {}
    for nm, gp in (orc or {}).items():
        add(nm, gp[li], gp[ui], rho)
    for L in learners:
        if L == "strat":
            continue
        if L in ("affine", "quad", "spline", "add"):
            gl, gu, _ = Ln.crossfit_linear(Ln.LinearBasis(L), Zl, Yl, Zu, K, rng, Zall)
        elif L == "iso":
            gl, gu = Ln.crossfit_generic(Ln.Iso, Zl, Yl, Zu, K, rng)
        elif L == "gbm":
            from sklearn.ensemble import GradientBoostingRegressor
            gl, gu = Ln.crossfit_generic(
                lambda: GradientBoostingRegressor(n_estimators=50, max_depth=2, learning_rate=0.1,
                                                  random_state=int(rng.integers(1 << 30))),
                Zl, Yl, Zu, K, rng)
        else:
            raise ValueError(L)
        oof[L] = gl
        add(f"pool_{L}", gl, gu, rho)
        add(f"tuned_{L}", gl, gu, E.lam_ppipp(Yl, gl, gu))
        add(f"cross_{L}", gl, gu, 1.0)
    for L in _diag_learners(learners, _hasX(Zp)):
        # (rho_hat, se, MSE_learner, MSE_affine): rho_hat=(MSE_aff-MSE_L)/MSE_L from the paired out-of-fold squared errors,
        # se = sd(per-row difference)/sqrt(n)/MSE_L (denominator treated as fixed).
        ea, el = (Yl - oof["affine"]) ** 2, (Yl - oof[L]) ** 2
        d = ea - el
        out[f"diag_{L}"] = (d.mean() / el.mean(), d.std(ddof=1) / np.sqrt(n) / el.mean(), el.mean(), ea.mean())
    return out


def run_chunk(args):
    name, n, N, learners, K, r0, r1, ddir = args
    if name not in _POOL:
        Y, Zp = load_pool(name, ddir)
        _POOL[name] = (Y, Zp, pool_oracles(Y, Zp))
    Y, Zp, orc = _POOL[name]
    key = f"{name}|{n}|{N}"
    names = method_names(learners, _hasX(Zp))
    R = r1 - r0
    res = np.empty((R, len(names), 4))
    for k, rep in enumerate(range(r0, r1)):
        o = one_rep(Y, Zp, n, N, learners, K, key, rep, orc=orc)
        for j, m in enumerate(names):
            res[k, j] = o[m]
    return args, res


_POOL = {}


def finalize(res, truth, n):
    """res: (R, M, 4) of theta, var(ddof0), var(ddof1), lam -> dict of arrays."""
    th, v0, v1, lam = [res[..., i] for i in range(4)]
    zl, zu = th - E.Z975 * np.sqrt(v0), th + E.Z975 * np.sqrt(v0)
    q = E.tq(n)
    tl, tu = th - q * np.sqrt(v1), th + q * np.sqrt(v1)
    return dict(theta=th, lo_z=zl, hi_z=zu, lo_t=tl, hi_t=tu, lam=lam, truth=np.array(truth))
