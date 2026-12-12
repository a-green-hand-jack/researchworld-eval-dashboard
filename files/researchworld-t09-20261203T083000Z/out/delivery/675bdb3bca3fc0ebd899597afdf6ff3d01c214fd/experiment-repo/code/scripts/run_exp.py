"""Run one experiment: python scripts/run_exp.py E1 [--workers 4] [--reps R] [--nseeds S]
Writes shards to results/shards/<exp>/ (resumable) and the combined table results/<exp>.parquet."""
import argparse, os, sys, time, glob
os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.realpath(__file__))        # <repo>/code/scripts
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np, pandas as pd
from multiprocessing import Pool
from netgate import experiments
from netgate.run import run_task

ROOT = os.environ.get("NETGATE_RESULTS", os.path.join(HERE, "..", "..", "results"))


def work(args):
    i, task, path = args
    if os.path.exists(path):
        return i, 0.0
    t = time.time()
    df = run_task(task)
    df = df.astype({c: "float32" for c in df.columns if df[c].dtype == "float64" and c not in ("tau",)})
    df["task"] = i
    df.to_parquet(path + ".tmp"); os.replace(path + ".tmp", path)
    return i, time.time() - t


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("exp"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--reps", type=int); ap.add_argument("--nseeds", type=int)
    ap.add_argument("--limit", type=int, help="only first N tasks (timing)")
    ap.add_argument("--shard", type=int, default=0); ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--combine", action="store_true", help="only combine finished shards into results/<exp>.parquet")
    a = ap.parse_args()
    kw = {k: v for k, v in dict(reps=a.reps, nseeds=a.nseeds).items() if v is not None}
    if a.exp == "E7": kw.pop("nseeds", None)
    tasks = experiments.EXPS[a.exp](**kw)
    if a.limit: tasks = tasks[:a.limit]
    sd = os.path.join(ROOT, "shards", a.exp); os.makedirs(sd, exist_ok=True)
    jobs = [(i, t, os.path.join(sd, f"{i:05d}.parquet")) for i, t in enumerate(tasks) if i % a.nshards == a.shard]
    if a.combine:
        jobs = []
    print(f"{a.exp}: {len(jobs)} tasks", flush=True)
    t0 = time.time(); done = 0
    with Pool(a.workers, maxtasksperchild=20) as pool:
        for i, dt in pool.imap_unordered(work, jobs):
            done += 1
            if done % 10 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} tasks, {time.time()-t0:.0f}s elapsed", flush=True)
    if a.combine:
        missing = [i for i in range(len(tasks)) if not os.path.exists(os.path.join(sd, f'{i:05d}.parquet'))]
        assert not missing, f'missing shards {missing[:10]}'
    if a.combine or (not a.limit and a.nshards == 1):
        df = pd.concat([pd.read_parquet(p) for p in sorted(glob.glob(os.path.join(sd, "*.parquet")))], ignore_index=True)
        out = os.path.join(ROOT, f"{a.exp}.parquet")
        df.to_parquet(out, compression="zstd"); print("wrote", out, df.shape, flush=True)
