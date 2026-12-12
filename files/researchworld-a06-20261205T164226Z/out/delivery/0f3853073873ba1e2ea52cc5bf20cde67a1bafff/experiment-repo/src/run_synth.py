"""Synthetic arm: usage run_synth.py SHARD NSHARDS OUT.parquet [NREP [LO HI]]. LO:HI = optional sub-range of the shard's cells (seeds unchanged, so a sub-range reproduces the same cells as the whole shard). Contiguous blocks of cells (pool-major order)."""
import sys, itertools, numpy as np, pandas as pd, time
sys.path.insert(0, "/hutian/repo/src"); sys.path.insert(0, "src")
from synth import make_pool
from experiment import run_cell

STRUCT = dict(indep=dict(rank=0, se=0.5, su=0.0), lr4=dict(rank=4, se=0.3, su=0.8), lr16=dict(rank=16, se=0.3, su=0.8))
TAUS = [0.0, 0.05, 0.15, 0.4]; BASES = [0.3, 0.6]; POOLSEEDS = [0, 1]
NS = [50, 100, 200, 400, 800, 1600]; KS = [2, 4, 8, 16, 32, 64]; PROCS = ["random", "sh"]

def cells():
    for st, tau, base, ps in itertools.product(STRUCT, TAUS, BASES, POOLSEEDS):
        for proc, n, K in itertools.product(PROCS, NS, KS):
            yield dict(struct=st, tau=tau, base=base, poolseed=ps, proc=proc, n=n, K=K)

if __name__ == "__main__":
    shard, nsh, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    nrep = int(sys.argv[4]) if len(sys.argv) > 4 else 300
    allc = list(cells())  # ordered by pool key; shards take contiguous blocks so a pool is generated once
    per = -(-len(allc) // nsh); mine = allc[shard * per:(shard + 1) * per]
    lo, hi = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (0, len(mine))
    cache, dfs, t0 = {}, [], time.time()
    for ci, c in enumerate(mine):
        if not lo <= ci < hi: continue
        key = (c["struct"], c["tau"], c["base"], c["poolseed"])
        if key not in cache:
            seed = 1000 * list(STRUCT).index(c["struct"]) + 100 * TAUS.index(c["tau"]) + 10 * BASES.index(c["base"]) + c["poolseed"]
            cache = {key: make_pool(np.random.default_rng(seed), Kp=128, N_search=8000, N_truth=20000, base=c["base"], tau=c["tau"], **STRUCT[c["struct"]])}
        U, T = cache[key]
        rng = np.random.default_rng([ci, shard, 7])
        df = run_cell(U, T, rng, n=c["n"], K=c["K"], procedure=c["proc"], nrep=nrep, alphas=(0.1,))
        for k, v in c.items():
            if k not in ("proc", "n", "K"): df["pool_" + k] = v
        dfs.append(df.astype({x: "float32" for x in df.select_dtypes("float64").columns}))
        if ci % 20 == 0: print(f"HEARTBEAT {ci}/{len(mine)} {time.time()-t0:.0f}s", flush=True)
    from safeio import safe_write
    safe_write(out, pd.concat(dfs).to_parquet)
