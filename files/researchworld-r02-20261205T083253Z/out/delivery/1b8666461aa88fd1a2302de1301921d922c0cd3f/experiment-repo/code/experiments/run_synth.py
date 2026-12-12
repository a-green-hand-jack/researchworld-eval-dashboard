"""Run one synthetic cell: python experiments/run_synth.py OUT.parquet-prefix --reps 200 --procs 4 [--cfg key=value ...]
Writes OUT_cov.parquet, OUT_slice.parquet, OUT_gap.parquet and OUT_cfg.json."""
import argparse, json, sys, os, time
from multiprocessing import Pool
from dataclasses import asdict, fields
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.gen import SynthConfig
from cpc.runsynth import run_replicate

def _one(args):
    cfg, rep, eps = args
    return run_replicate(cfg, rep, eps)

def parse_cfg(kvs):
    types = {f.name: f.type for f in fields(SynthConfig)}
    kw = {}
    for kv in kvs:
        k, v = kv.split("=")
        t = types[k]; kw[k] = (t if t in (int, float, str) else eval(t))(v) if isinstance(t, type) else {"int": int, "float": float, "str": str}[t](v)
    return SynthConfig(**kw)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--procs", type=int, default=4); ap.add_argument("--eps", type=float, default=1e-3)
    ap.add_argument("--rep0", type=int, default=0); ap.add_argument("--cfg", nargs="*", default=[]); ap.add_argument("--cell", default=None)
    a = ap.parse_args(); t0 = time.time()
    from cpc.configs import grid
    cfg = grid()[a.cell] if a.cell else parse_cfg(a.cfg)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with Pool(a.procs) as p:
        res = p.map(_one, [(cfg, r, a.eps) for r in range(a.rep0, a.rep0 + a.reps)], chunksize=1)
    for i, nm in enumerate(("cov", "slice", "gap")):
        pd.DataFrame([r for x in res for r in x[i]]).to_parquet(f"{a.out}_{nm}.parquet", compression="zstd", compression_level=19)
    json.dump(dict(cfg=asdict(cfg), reps=a.reps, rep0=a.rep0, eps=a.eps, seconds=time.time() - t0), open(f"{a.out}_cfg.json", "w"))
    print("done", a.out, time.time() - t0, flush=True)
