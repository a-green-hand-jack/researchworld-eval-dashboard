"""Configurations (design x predictor) and their evaluation on a (sources, targets) split."""
import itertools
import numpy as np
from . import core


def build(si, cfg, n, Yt=None):
    """si: SourceInfo of the sources of the split; cfg: dict(pred=..., H, c, gd, ...)."""
    N = si.N
    H, c = cfg.get("H", 1), cfg.get("c", 1.0)
    pF = si.pF(cfg.get("gd", 1.0)) if H > 1 else None
    des = core.make_design(N, n, pF, H, c, key=("des", n, H, c, cfg.get("gd", 1.0)))
    k = cfg["pred"]
    if k == "none":
        pred = core.Zero()
    elif k == "fixed":
        pred = core.Fixed(si.pF(cfg["gp"]), "fixed")
    elif k == "logit":
        pred = core.Logit(si.features(cfg["feat"]), lam=cfg.get("lam", 1.0))
    elif k == "ridge_src":
        pred = core.RidgeSrc(si.S, alpha=cfg.get("alpha", 10.0))
    elif k == "oracle_ability":                                      # ceilings only (need the targets' full rows)
        pred = core.PerTarget(core.oracle_ability(si.z, Yt)[0], k)
    elif k == "oracle_info":
        pred = core.PerTarget(core.oracle_logit(si.features(cfg.get("feat", "z+f10")), Yt, cfg.get("lam", 1.0)), k)
    else:
        raise ValueError(k)
    return des, pred


def cfg_name(cfg):
    return "|".join(f"{k}={v}" for k, v in sorted(cfg.items()))


def evaluate(si, Yt, cfg, n, R, key, chunk_R=None):
    """Returns dict of per-target arrays (M,): rmse, mae, bias, cov, width, and est/var (M,R)."""
    des, pred = build(si, cfg, n, Yt)
    rng = core.sample_rng(*key, des.key)             # samples common across methods with the same design
    idx = des.draw(R, rng)
    est, var = core.estimate(des, idx, Yt, pred, core.sample_rng(*key, "folds", des.key))
    truth = Yt.mean(1)
    err = est - truth[:, None]
    half = 1.96 * np.sqrt(var)
    return dict(rmse=np.sqrt((err ** 2).mean(1)), mae=np.abs(err).mean(1), bias=err.mean(1),
                cov=(np.abs(err) <= half).mean(1), width=(2 * half).mean(1), est=est.astype(np.float32),
                var=var.astype(np.float32), truth=truth)


def random_rmse_analytic(truth, N, n):
    """exact RMSE of the sample mean under SRS without replacement."""
    return np.sqrt(truth * (1 - truth) * N / (N - 1) * (1.0 / n - 1.0 / N))


def n_eff(mse, truth, N):
    """equivalent number of random items (finite-population corrected) with the same MSE as `mse`."""
    v1 = truth * (1 - truth) * N / (N - 1)
    inv = mse / v1 + 1.0 / N
    return 1.0 / np.maximum(inv, 1.0 / N)


def grid():
    """The pre-specified grid (fixed before any outer-split evaluation of the proposed method)."""
    preds = [dict(pred="none")]
    preds += [dict(pred="fixed", gp=g) for g in (0.0, 1.0)]
    preds += [dict(pred="logit", feat=f, lam=l) for f in ("z", "z+ztop", "z+f3") for l in (0.3, 3.0)]
    preds += [dict(pred="ridge_src", alpha=a) for a in (10.0, 100.0)]
    designs = [dict(H=1, c=1.0), dict(H=10, c=1.0)]
    designs += [dict(H=10, c=c, gd=gd) for c in (0.5, 0.2) for gd in (0.5, 1.5)]
    return [{**p, **d} for d in designs for p in preds]


def is_source_only(cfg):
    return cfg["pred"] in ("none", "fixed")


def is_uniform(cfg):
    return cfg.get("H", 1) == 1
