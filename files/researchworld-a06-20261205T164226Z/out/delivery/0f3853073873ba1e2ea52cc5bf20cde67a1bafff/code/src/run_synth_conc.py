"""Synthetic conclusion-level arm (E5 synthetic, E8 adaptive). usage: run_synth_conc.py SHARD NSHARDS OUT.parquet [NREP]
Cells = pool x n x (K_small,K_big); per replicate and comparison the reported and true differences (conclusions.py), design 'indep' (primary) and 'shared' (sensitivity).
Untuned default = config 0 of the pool (a random member, fixed before and outside the search, removed from the searched pool). tau=0 pools = equal-quality null."""
import sys, itertools, numpy as np, pandas as pd, time
sys.path.insert(0, "/hutian/repo/src"); sys.path.insert(0, "src")
from synth import make_pool
from conclusions import conclusions_cell
from run_synth import STRUCT, TAUS, BASES, POOLSEEDS

STRUCTS = ["indep", "lr4"]; CTAUS = [0.0, 0.15, 0.4]; NS = [50, 100, 200, 400, 800]; KPAIRS = [(8, 64), (4, 16)]

def cells():
    for st, tau, base, ps in itertools.product(STRUCTS, CTAUS, [0.3, 0.6], POOLSEEDS):
        for n, kp in itertools.product(NS, KPAIRS): yield dict(struct=st, tau=tau, base=base, poolseed=ps, n=n, Ks=kp[0], Kb=kp[1])

if __name__ == "__main__":
    shard, nsh, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; nrep = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
    allc = list(cells()); per = -(-len(allc) // nsh); mine = allc[shard * per:(shard + 1) * per]
    cache, dfs, t0 = {}, [], time.time()
    for ci, c in enumerate(mine):
        key = (c["struct"], c["tau"], c["base"], c["poolseed"])
        if key not in cache:
            seed = 5000 + 1000 * list(STRUCT).index(c["struct"]) + 100 * TAUS.index(c["tau"]) + 10 * BASES.index(c["base"]) + c["poolseed"]
            cache = {key: make_pool(np.random.default_rng(seed), Kp=128, N_search=8000, N_truth=20000, base=c["base"], tau=c["tau"], features=True, **STRUCT[c["struct"]])}
        U, T, F = cache[key]
        for shared in (False, True):
            rng = np.random.default_rng([ci, shard, 11, int(shared)])
            df = conclusions_cell(U, T, rng, c["n"], c["Ks"], c["Kb"], nrep, 0, F=F, shared_S=shared)
            for k in ("struct", "tau", "base", "poolseed"): df["pool_" + k] = c[k]
            dfs.append(df.astype({x: "float32" for x in df.select_dtypes("float64").columns}))
        print(f"HEARTBEAT {ci}/{len(mine)} {time.time()-t0:.0f}s", flush=True)
    from safeio import safe_write
    safe_write(out, pd.concat(dfs).to_parquet)
