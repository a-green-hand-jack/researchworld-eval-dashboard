"""Replication harness shared by E1-E6, E10. One replication = one random search/report split of a pool.

rep(pool, spec, rng, w) -> dict with: delta (R0 - fresh), reported, fresh, selected config, K_eff, spread/noise,
z_reported / z_fresh (the reference config Z0 on the same search set and truth block), leak (measured leakage of the reported number, counterfactual = reference config Z0 if the pool has one), and, if
spec['protocols'], rows of all reporting protocols scored against the fresh accuracy of the config they deliver.
"""
import numpy as np
from core import PROCS, draw_split, fresh, k_eff, spread_noise
import protocols as P


def leak_of(pool, S, c):
    """Mean over S of (X[q,c] - X[q,ref]) for the demo questions of config c (ref = zero-demo reference config)."""
    d = pool.demos[c]
    ref = pool.meta.get("ref")
    if not d or ref is None: return 0.0
    d = np.array([q for q in d if q in set(S.tolist())], dtype=int)
    if len(d) == 0: return 0.0
    return float((pool.X[d, c].astype(float) - pool.X[d, ref]).sum() / len(S))


def rep(pool, spec, rng, w=None):
    gen, n, K, proc = spec["gen"], spec["n"], spec["K"], spec["proc"]
    params = spec.get("params", {})
    cand = pool.cands(gen)
    demo_gen = bool(gen == "D")
    S = draw_split(pool, n, rng, demo_gen, w)
    tr = PROCS[proc](pool, S, cand, K, rng, **params)
    ok = not np.isnan(tr.Y).any()
    rep0 = float(tr.Y[:, tr.selcol].mean())
    fr = float(fresh(pool, tr.sel, S, w))
    out = dict(delta=rep0 - fr, reported=rep0, fresh=fr, sel=tr.sel, rounds=tr.rounds,
               K_eff=k_eff(tr.Y) if ok else np.nan, sn=spread_noise(tr.Y) if ok else np.nan,
               leak=leak_of(pool, S, tr.sel))
    ref = pool.meta.get("ref")
    if ref is not None:      # untuned reference Z0 on the SAME search set and the SAME truth block (gains of the selected config over Z0)
        out["z_reported"] = float(pool.X[S, ref].mean()); out["z_fresh"] = float(fresh(pool, ref, S, w))
    if spec.get("protocols"):
        rows = []
        P.tier_a(pool, S, tr, rng, demo_gen, rows)
        P.tier_b(pool, S, cand, proc, params, K, rng, demo_gen, rows, frac=spec.get("frac", 0.5))
        res = []
        for nm, e, lo, hi, c in rows:
            c = tr.sel if c is None else c
            f = float(fresh(pool, c, S, w))
            res.append((nm, e, lo, hi, f, c))
        out["rows"] = res
    return out
