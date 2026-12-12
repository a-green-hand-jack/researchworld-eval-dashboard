"""Real-arm replication grid on the cached response matrix (E1-E8, real LLM).
usage: run_real.py MATRIX.npz CONFIGS.json SHARD NSHARDS OUT.parquet MODE [NREP]
  MATRIX.npz from build_matrix.py (R [176, 8000]); U = items [0, 5000) is the search universe, T = items [5000, 8000) the truth block.
  Pools (real_data.pools): A = 72 pool-A configs without demos (3 instruction x ... grid), B = 80 LLM-proposed instructions, C = all 176 configs (A, the 24 demo-prefix configs, B).
  MODE = main (protocol validity and gap grid: pools A, B, C and the equal-quality nulls A0, B0; procedures random / sh / adaptive)
         conc (conclusion-level rates, designs indep and shared; pools A, B, C and nulls A0, B0)
         head (headline cells, replicate count given by NREP)
Cell i uses default_rng([i, 31, mode_id]) whatever the sharding; shard s takes the cells with i % NSHARDS == s."""
import sys, os, itertools, json, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from experiment import run_cell
from conclusions import conclusions_cell
from real_data import pools as cfg_pools, features

NS = [50, 100, 200, 400, 800]; KS = [2, 4, 8, 16, 32, 64]; N_U = 5000
DEFAULT_NAME = "A_i1_c0"   # untuned default: "Answer with the letter of the correct option." + cue "The answer is "
HEADLINE = [dict(pool=p, proc="random", n=200, K=K) for p in ("A", "B") for K in (8, 32)]

def balanced_null(R, rng):
    """Equal-quality null from a real matrix: each item keeps its number k_i of correct outcomes among the Kp configs, but they are given to a
    cyclic window of k_i consecutive configs starting at a position that cycles through all Kp positions over a random order of the items, so that every
    config gets the same number of correct outcomes up to one item (difficulty and item-level residual structure kept, config identity destroyed)."""
    Kp, N = R.shape; k = R.sum(0).astype(int)
    shift = rng.permutation(N) % Kp
    return (((np.arange(Kp)[:, None] - shift[None, :]) % Kp) < k[None, :]).astype(R.dtype)

def cells(mode):
    if mode == "head": return [dict(c) for c in HEADLINE]
    out = []
    if mode == "main":
        for lab in ("A", "B", "C"):
            for proc in ("random", "sh") + (("adaptive",) if lab != "C" else ()):
                for n, K in itertools.product(NS, KS):
                    out.append(dict(pool=lab, proc=proc, n=n, K=K))
        for lab in ("A0", "B0"):
            for n, K in itertools.product((100, 400), (8, 32)): out.append(dict(pool=lab, proc="random", n=n, K=K))
    elif mode == "conc":
        for lab in ("A", "B", "C", "A0", "B0"):
            for n in NS:
                for Ks, Kb in ((8, 64), (4, 16)): out.append(dict(pool=lab, n=n, Ks=Ks, Kb=Kb))
    return out

def main(mat, cfgfile, shard, nsh, out, mode, nrep):
    z = np.load(mat, allow_pickle=True); M = z["R"].astype(np.int8); names = [str(x) for x in z["names"]]
    cfg = json.load(open(cfgfile))["configs"]; assert [c["name"] for c in cfg] == names
    P = cfg_pools(cfg); P["C"] = np.arange(len(cfg)); di = names.index(DEFAULT_NAME)   # C = A u demo sets u B (176)
    U, T = M[:, :N_U], M[:, N_U:]
    cl = cells(mode); mode_id = dict(main=1, conc=2, head=3)[mode]
    dfs, t0 = [], time.time()
    for ci, c in enumerate(cl):
        if ci % nsh != shard: continue
        lab, base = c["pool"], c["pool"][0]; null = lab.endswith("0")
        rng = np.random.default_rng([ci, 31, mode_id])
        idx = P[base] if mode != "conc" else np.array([di] + [i for i in P[base] if i != di])
        Xu, Xt = U[idx], T[idx]
        if null:
            r0 = np.random.default_rng([ci, 78, mode_id]); Xu, Xt = balanced_null(Xu, r0), balanced_null(Xt, r0)
        if mode in ("main", "head"):
            F = features(cfg, idx, base) if c["proc"] == "adaptive" else None
            df = run_cell(Xu, Xt, rng, n=c["n"], K=c["K"], procedure=c["proc"], nrep=nrep, alphas=(0.1, 0.05) if mode == "head" else (0.1,), F=F)
            df["pool"] = lab; df["cell"] = ci
        else:
            rows = []
            F = features(cfg, idx, base) if base in "AB" else None
            for shared in (False, True):
                r = np.random.default_rng([ci, 31, mode_id, int(shared)])
                rows.append(conclusions_cell(Xu, Xt, r, c["n"], c["Ks"], c["Kb"], nrep, 0, F=F, shared_S=shared))
            df = pd.concat(rows); df["pool"] = lab; df["cell"] = ci
        dfs.append(df.astype({x: "float32" for x in df.select_dtypes("float64").columns}))
        print(f"HEARTBEAT cell {ci}/{len(cl)} {time.time()-t0:.0f}s", flush=True)
    from safeio import safe_write
    safe_write(out, pd.concat(dfs).to_parquet)

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]), int(a[4]), a[5], a[6], int(a[7]) if len(a) > 7 else 1000)
