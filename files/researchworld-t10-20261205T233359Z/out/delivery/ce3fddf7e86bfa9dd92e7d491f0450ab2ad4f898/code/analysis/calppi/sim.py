"""Repeated-sampling harness. One cell = (source, n, N): `reps` paired draws, all arms on the same draw."""
import os, sys, time, json, hashlib
import numpy as np
from .estimators import (combine, crossing_ci, sort_and_stats, make_bins, strat_ppi, astar, CGRID, C95)
from .pools import QS
from ppi_py import ppi_mean_ci

BASE = ["classical", "ppi", "ppipp", "cross1d", "cal_tuned", "calppi", "calppi_bin", "strat", "astar"]
NULLV = ["classical", "ppi", "ppipp", "cross1d", "cal_tuned", "calppi", "calppi_bin", "astar"]
ARMS = BASE + [a + "_r" for a in BASE] + [a + "_rn" for a in NULLV]  # "_r": monotone rearrangement of the estimated CDF before test inversion (quantiles only)
# arm -> (control set, lambda, which cross-fit statistics: 'iso' | 'bin' | None)
SPEC = {  # (strat handled separately)
    "classical": ("none", "tuned", "iso"), "ppi": ("lin", 1.0, "iso"), "ppipp": ("lin", "tuned", "iso"),
    "cross1d": ("cal", 1.0, "iso"), "cal_tuned": ("cal", "tuned", "iso"), "calppi": ("both", "tuned", "iso"),
    "calppi_bin": ("both", "tuned", "bin"),
}
SPEC.update({a + suf: v for a, v in list(SPEC.items()) for suf in ("_r", "_rn")})
iC95 = int(np.where(np.isclose(CGRID, 1.96))[0][0])


def make_grid(YL, fL, fU, G):
    """Evaluation grid for test inversion: quantiles of the labelled Y (extended by half its range on both sides) and
    of the pooled score; uses only (Y,f) on L and f on U."""
    rng_y = YL.max() - YL.min()
    g = np.concatenate([np.quantile(YL, np.linspace(0, 1, G // 2)), np.quantile(np.concatenate([fL, fU]), np.linspace(0.005, 0.995, G // 2)),
                        [YL.min() - 0.5 * rng_y, YL.max() + 0.5 * rng_y]])
    return np.unique(g)


def cell_seed(*parts):
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:8], "little")


def run_cell(src, n, N, reps, seed=0, mean=True, quant=True, qs=QS, G=800, K=5, B=20, rep0=0, log=None):
    qs = np.asarray(qs)
    qvalid = src.q_valid(qs) if quant else np.zeros(len(qs), bool)
    tm = src.truth_mean()
    tq = src.truth_q(qs) if quant else None
    nA = len(ARMS)
    out = dict(mean_est=np.full((reps, nA), np.nan), mean_se=np.full((reps, nA), np.nan),
               q_lo=np.full((reps, nA, len(qs), len(CGRID)), np.nan, np.float32),
               q_hi=np.full((reps, nA, len(qs), len(CGRID)), np.nan, np.float32),
               q_clip=np.zeros((reps, nA, len(qs)), bool),
               pkg_mean=np.full((reps, 2, 2), np.nan))  # [rep, (ppi lam=1, ppi++ tuned/clipped), (lo, hi)] at alpha=0.05
    t0 = time.time()
    for r in range(reps):
        rng = np.random.default_rng([seed, cell_seed(src.name, n, N), rep0 + r])
        fL, YL, fU = src.draw(rng, n, N)
        bins = make_bins(np.concatenate([fL, fU]), B)
        if mean:
            g0 = np.zeros(1)
            for ip, kw in enumerate([dict(lam=1), dict()]):
                lo_, hi_ = ppi_mean_ci(YL, fL, fU, alpha=0.05, **kw)
                out["pkg_mean"][r, ip] = float(np.ravel(lo_)[0]), float(np.ravel(hi_)[0])
            S = {"iso": sort_and_stats(fL, YL, fU, K, g0, True, True, rng),
                 "bin": sort_and_stats(fL, YL, fU, K, g0, False, True, rng, x_of=bins)}
            for a, name in enumerate(ARMS):
                if name.endswith("_r") or name.endswith("_rn"):
                    continue
                if name == "strat":
                    e, s = strat_ppi(fL, YL, fU, g0, True)
                elif name == "astar":
                    e, s = astar(fL, YL, fU, None, True)
                else:
                    ctrl, lam, kind = SPEC[name]
                    e, s = combine(*S[kind], n, N, ctrl, lam)
                out["mean_est"][r, a], out["mean_se"][r, a] = e[0], s[0]
        if quant and qvalid.any():
            grid = make_grid(YL, fL, fU, G)
            S = {"iso": sort_and_stats(fL, YL, fU, K, grid, True, False, rng),
                 "bin": sort_and_stats(fL, YL, fU, K, grid, False, False, rng, x_of=bins)}
            cache = {}
            for a, name in enumerate(ARMS):
                rearr = name.endswith("_r") or name.endswith("_rn")
                nullv = name.endswith("_rn")
                base = name[:-3] if nullv else (name[:-2] if rearr else name)
                if not nullv:
                    if base not in cache:
                        if base == "strat":
                            cache[base] = strat_ppi(fL, YL, fU, grid, False)
                        elif base == "astar":
                            cache[base] = astar(fL, YL, fU, grid, False)
                        else:
                            ctrl, lam, kind = SPEC[base]
                            cache[base] = combine(*S[kind], n, N, ctrl, lam)
                    e, s = cache[base]
                    if rearr:
                        e = np.sort(e)
                elif base == "astar":
                    pa = astar(fL, YL, fU, grid, False, parts=True)
                for iq, q in enumerate(qs):
                    if not qvalid[iq]:
                        continue
                    if nullv:
                        if base == "astar":
                            e = np.sort(pa[0])
                            s = np.sqrt(np.maximum(np.maximum(q * (1 - q) + pa[2], 0) / n + pa[3] / N, 1e-300))
                        else:
                            ctrl, lam, kind = SPEC[base]
                            e, s = combine(*S[kind], n, N, ctrl, lam, null_q=q)
                            e = np.sort(e)
                    for ic, c in enumerate(CGRID):
                        lo, hi, cl = crossing_ci(grid, e, s, q, c)
                        out["q_lo"][r, a, iq, ic], out["q_hi"][r, a, iq, ic] = lo, hi
                        if ic == iC95:
                            out["q_clip"][r, a, iq] = cl
        if log and (r + 1) % 50 == 0:
            print(f"{src.name} n={n} N={N}: {r+1}/{reps} {time.time()-t0:.0f}s", file=log, flush=True)
    meta = dict(source=src.name, kind=src.kind, n=n, N=N, reps=reps, seed=seed, rep0=rep0, G=G, K=K, B=B, arms=ARMS,
                qs=list(map(float, qs)), q_valid=qvalid.tolist(), q_atom=(src.atom_mass(qs).tolist() if quant else None), truth_mean=tm,
                truth_q=None if tq is None else list(map(float, tq)), cgrid=list(map(float, CGRID)),
                pool=None if not np.isfinite(src.M) else int(src.M), frac=float(src.frac(n, N)), seconds=time.time() - t0)
    return out, meta


def save_cell(path, out, meta):
    np.savez_compressed(path, meta=json.dumps(meta), **out)
