"""Replay the replicates of a finished diagnostic grid and add the exact worst-case-bias kernel integral of the REG-L weights
(PREREG amendment A2; netgate/bstar.py).  Replays the same random draws as the original run (same seeds; each replicate has its own stream, so what follows the outcome draw is not needed), skipping the pieces that
do not feed back into the random stream (D1, D1-Q, D2, D1c, D4, the bootstrap fits, the sandwich, HT, theory), so the graph, assignment, outcome
and REG-L columns are identical to the grid's raw table; this is asserted.
usage: python3 scripts/replay_bstar.py <grid> [--R N] [--workers 2] [--limit K]   -> results/raw/bstar_<grid>.parquet"""
import argparse
import copy
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from netgate import bstar, diagnostics as Dg  # noqa: E402
from netgate.grids import GRIDS  # noqa: E402
from netgate.runner import run_cell  # noqa: E402

_d3 = Dg.d3
NAN = float("nan")


def d3_plus(ctx, spec, st, y, S):
    out = _d3(ctx, spec, st, y, S)
    out.update(bstar.summary(ctx, spec, st))
    return out


def boot_draws(ctx, spec, st, y, B=200, rng=None, feat="REG-L"):
    return np.array([NAN, NAN])


def boot_blocks_draws(ctx, spec, st, y, labels, B=200, rng=None, feat="REG-L"):
    return np.array([NAN, NAN])


Dg.d3 = d3_plus
Dg.d1 = lambda *a, **k: dict(d1=NAN)
Dg.spread = lambda *a, **k: dict(d2=NAN)
Dg.d1c = lambda *a, **k: {}
Dg.d4 = lambda *a, **k: {}
Dg.boot_pairs = boot_draws
Dg.boot_blocks = boot_blocks_draws


def work(args):
    i, cfg, seed = args
    c = copy.deepcopy(cfg)
    c["seed_cfg"] = cfg.get("seed_cfg", cfg)
    c["theory_M"] = 0
    c["replay_fast"] = True
    c["sandwich"] = False        # only feeds standard errors and D3, taken from the raw table
    c.pop("ht", None)
    rows = run_cell(c, seed)
    keep = ["rep", "tau", "p_obs", "REG-L", "kint", "kmax", "kmean_signed", "rho", "d_eff", "d_hm"]
    return [dict(cell=i, **{k: r[k] for k in keep if k in r}) for r in rows]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("grid"); ap.add_argument("--R", type=int, default=None); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, default=None); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    cells = GRIDS[a.grid]()
    if a.limit:
        cells = cells[:a.limit]
    R0 = cells[0]["n_rep"]
    if a.R:
        for c in cells:
            c["seed_cfg"] = copy.deepcopy(c)      # the seed names the original configuration (n_rep included)
            c["n_rep"] = a.R
    with Pool(a.workers) as pool:
        out = pool.map(work, [(i, c, a.seed) for i, c in enumerate(cells)], chunksize=1)
    df = pd.DataFrame([r for rows in out for r in rows])
    raw = pd.read_parquet(f"results/raw/{a.grid}.parquet")
    raw["cell"] = np.arange(len(raw)) // R0
    m = df.merge(raw[["cell", "rep", "tau", "REG-L", "p_obs"]], on=["cell", "rep"], suffixes=("", "_raw"))
    for k in ("tau", "REG-L", "p_obs"):
        assert np.allclose(m[k], m[k + "_raw"], rtol=1e-9, atol=1e-12, equal_nan=True), f"replay differs from the grid's raw table in {k}"
    df.to_parquet(f"results/raw/bstar_{a.grid}.parquet", index=False)
    print(f"replay of {a.grid}: {len(df)} replicates match the raw table; wrote results/raw/bstar_{a.grid}.parquet")
