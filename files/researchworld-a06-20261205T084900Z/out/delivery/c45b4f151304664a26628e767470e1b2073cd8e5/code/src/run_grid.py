"""Run a grid of cells (generator x n x K x procedure) with R replications each, in parallel; writes per-rep
results (long parquet) and, when protocols are on, per-protocol rows. Seeds: SeedSequence(seed).spawn per cell.
Pool bootstrap: with --boot B, additionally B weighted-pool replays of --boot-reps replications per cell.
Usage: run_grid.py POOLSPEC OUTPREFIX GRIDJSON [--reps R] [--seed S] [--procs P] [--boot B --boot-reps r]"""
import sys, json, argparse, itertools, time, os
import numpy as np, pandas as pd
from multiprocessing import Pool as MPPool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from experiments import rep
import poolio

ap = argparse.ArgumentParser()
ap.add_argument("poolspec"); ap.add_argument("out"); ap.add_argument("grid")
ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--procs", type=int, default=4); ap.add_argument("--boot", type=int, default=0)
ap.add_argument("--boot-reps", type=int, default=100)
ap.add_argument("--shard", default="0/1", help="i/m: run cells with index = i mod m (cell ids unchanged)")
ap.add_argument("--boot-paired", action="store_true", help="bootstrap pool b uses the SAME weights in every cell (seeded by --seed and b), so slopes over n are paired within a bootstrap pool")
ap.add_argument("--boot-protocols", action="store_true", help="run the reporting protocols inside the pool-bootstrap replications too")
args = ap.parse_args()
POOL = None


def init():
    global POOL
    POOL = poolio.load(args.poolspec)


def work(job):
    cell, seedseq, reps, boot, bootreps = job
    rng = np.random.default_rng(seedseq)
    rows, prow = [], []
    for r in range(reps):
        o = rep(POOL, cell, rng)
        res = o.pop("rows", None)
        o.update(cell_id=cell["id"], rep=r, kind="mc")
        rows.append(o)
        if res:
            for nm, e, lo, hi, f, c in res:
                prow.append(dict(cell_id=cell["id"], rep=r, protocol=nm, est=e, lo=lo, hi=hi, target=f, delivered=c, kind="mc", boot=-1))
    for b in range(boot):
        w = (np.random.default_rng([args.seed, 12345, b]) if args.boot_paired else rng).multinomial(POOL.N, np.full(POOL.N, 1.0 / POOL.N)).astype(float)
        ds, ls, rgs, fgs = [], [], [], []
        for r in range(bootreps):
            o = rep(POOL, cell if args.boot_protocols else dict(cell, protocols=False), rng, w)
            ds.append(o["delta"]); ls.append(o["leak"])
            if "z_fresh" in o: rgs.append(o["reported"] - o["z_reported"]); fgs.append(o["fresh"] - o["z_fresh"])
            for nm, e, lo, hi, f, c in o.get("rows", []):
                prow.append(dict(cell_id=cell["id"], rep=r, protocol=nm, est=e, lo=lo, hi=hi, target=f, delivered=c, kind="boot", boot=b))
        dl = np.array(ds) - np.array(ls)   # selection+adaptivity part of delta (leakage removed)
        brow = dict(cell_id=cell["id"], rep=b, kind="boot", paired=bool(args.boot_paired), delta=float(np.mean(ds)), delta_var_within=float(np.var(ds, ddof=1) / bootreps),
                    leak=float(np.mean(ls)), dl=float(dl.mean()), dl_var_within=float(np.var(dl, ddof=1) / bootreps))
        if rgs:      # gains over the untuned reference Z0 (reported, fresh) and their difference (the optimism of the lift), with the within-pool noise of each mean
            rg, fg = np.array(rgs), np.array(fgs)
            brow.update(reported_gain=float(rg.mean()), reported_gain_var_within=float(np.var(rg, ddof=1) / bootreps), fresh_gain=float(fg.mean()), fresh_gain_var_within=float(np.var(fg, ddof=1) / bootreps),
                        excess=float((rg - fg).mean()), excess_var_within=float(np.var(rg - fg, ddof=1) / bootreps))
        rows.append(brow)
    return rows, prow


if __name__ == "__main__":
    grid = json.load(open(args.grid))
    ss = np.random.SeedSequence(args.seed).spawn(len(grid))
    si, sm = map(int, args.shard.split("/"))
    keep = [i for i in range(len(grid)) if i % sm == si]
    grid = [grid[i] for i in keep]; ss = [ss[i] for i in keep]
    jobs = [(c, s, args.reps, args.boot, args.boot_reps) for c, s in zip(grid, ss)]
    t = time.time(); R, PR = [], []
    with MPPool(args.procs, initializer=init) as p:
        for i, (r, pr) in enumerate(p.imap_unordered(work, jobs)):
            R += r; PR += pr
            if i % 10 == 0: print(f"HUTIAN_PROGRESS {i+1}/{len(jobs)} cells {time.time()-t:.0f}s", flush=True)
    cells = pd.DataFrame([{k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in c.items()} for c in grid])
    cells.to_parquet(args.out + "_cells.parquet")
    pd.DataFrame(R).to_parquet(args.out + "_reps.parquet")
    if PR: pd.DataFrame(PR).to_parquet(args.out + "_protocols.parquet")
    print("done", len(R), "rep rows", len(PR), "protocol rows", f"{time.time()-t:.0f}s secs; cpu-hours ~{(time.time()-t)*args.procs/3600:.2f}", flush=True)
