"""Synthetic adaptive-search arm (E8): usage run_synth_adapt.py SHARD NSHARDS OUT.parquet [NREP]. Same protocol set as run_synth.py,
search procedure `adaptive` (next candidate drawn near the current best in config-feature space; the evaluated set depends on outcomes)."""
import sys, itertools, numpy as np, pandas as pd, time
sys.path.insert(0, "/hutian/repo/src"); sys.path.insert(0, "src")
from synth import make_pool
from experiment import run_cell
from run_synth import STRUCT, TAUS, BASES

STRUCTS = ["lr4", "lr16"]; ATAUS = [0.15, 0.4]; NS = [50, 100, 200, 400, 800]; KS = [8, 16, 32, 64]; POOLSEEDS = [0, 1]

def cells():
    for st, tau, ps in itertools.product(STRUCTS, ATAUS, POOLSEEDS):
        for n, K in itertools.product(NS, KS): yield dict(struct=st, tau=tau, base=0.3, poolseed=ps, proc="adaptive", n=n, K=K)

if __name__ == "__main__":
    shard, nsh, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; nrep = int(sys.argv[4]) if len(sys.argv) > 4 else 300
    allc = list(cells()); per = -(-len(allc) // nsh); mine = allc[shard * per:(shard + 1) * per]
    cache, dfs, t0 = {}, [], time.time()
    for ci, c in enumerate(mine):
        key = (c["struct"], c["tau"], c["base"], c["poolseed"])
        if key not in cache:   # same pool seeds as run_synth.py, so these are the same pools as the random/sh arm
            seed = 1000 * list(STRUCT).index(c["struct"]) + 100 * TAUS.index(c["tau"]) + 10 * BASES.index(c["base"]) + c["poolseed"]
            cache = {key: make_pool(np.random.default_rng(seed), Kp=128, N_search=8000, N_truth=20000, base=c["base"], tau=c["tau"], features=True, **STRUCT[c["struct"]])}
        U, T, F = cache[key]
        rng = np.random.default_rng([ci, shard, 13])
        df = run_cell(U, T, rng, n=c["n"], K=c["K"], procedure="adaptive", nrep=nrep, alphas=(0.1,), F=F)
        for k, v in c.items():
            if k not in ("proc", "n", "K"): df["pool_" + k] = v
        dfs.append(df.astype({x: "float32" for x in df.select_dtypes("float64").columns}))
        print(f"HEARTBEAT {ci}/{len(mine)} {time.time()-t0:.0f}s", flush=True)
    from safeio import safe_write
    safe_write(out, pd.concat(dfs).to_parquet)
