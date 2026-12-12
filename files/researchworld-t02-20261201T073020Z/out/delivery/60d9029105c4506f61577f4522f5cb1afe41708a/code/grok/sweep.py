"""Run the cells of a manifest (JSONL: {"id", "cfg", "seeds"}). Resumable: a finished cell has results/<sweep>/<id>.npz.
usage: python -m grok.sweep MANIFEST OUTDIR [--shard i/N] [--max-seconds T]
A shard takes cells i, i+N, ... of the manifest (manifest is written cost-sorted, so shards balance)."""
import sys, os, json, time, argparse
import numpy as np
from .core import run_batch

def save(outdir, cid, res, cfg):
    arrs = {}
    meta = []
    for r in res:
        s = r["seed"]
        for k, v in r["traj"].items():
            arrs[f"s{s}_{k}"] = v
        meta.append({k: r[k] for k in ("seed", "stop_event", "stop95", "ended", "batch_wall", "batch_cpu", "batch_size")})
    tmp = os.path.join(outdir, cid + ".tmp.npz")
    np.savez_compressed(tmp, meta=json.dumps(dict(cfg=cfg, runs=meta)), **arrs)
    os.replace(tmp, os.path.join(outdir, cid + ".npz"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest"); ap.add_argument("outdir")
    ap.add_argument("--shard", default="0/1"); ap.add_argument("--max-seconds", type=float, default=1e18)
    a = ap.parse_args()
    i, N = map(int, a.shard.split("/"))
    os.makedirs(a.outdir, exist_ok=True)
    cells = [json.loads(l) for l in open(a.manifest) if l.strip()]
    mine = cells[i::N]
    t0 = time.time()
    for c in mine:
        if os.path.exists(os.path.join(a.outdir, c["id"] + ".npz")): continue
        if time.time() - t0 > a.max_seconds:
            print("HUTIAN_WAKE: time limit reached, shard %s not finished" % a.shard, flush=True); break
        t = time.time()
        res = run_batch(c["cfg"], c["seeds"])
        save(a.outdir, c["id"], res, c["cfg"])
        ends = [r["stop_event"] for r in res]
        print(f'{c["id"]} done {time.time()-t:.0f}s stop_events={ends}', flush=True)
    else:
        print("shard %s complete" % a.shard, flush=True)

if __name__ == "__main__":
    main()
