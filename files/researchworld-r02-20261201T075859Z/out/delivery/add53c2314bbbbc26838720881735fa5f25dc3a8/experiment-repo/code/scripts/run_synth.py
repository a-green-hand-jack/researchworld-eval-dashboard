"""Synthetic oracle study.  One job = one (noise family, D); loops over regime x het x replicate.
  python code/scripts/run_synth.py --mode rep  --family ln --D 5 --reps 24     -> results/synth/ln_D5.csv
  python code/scripts/run_synth.py --mode band --family ln --D 5 --K 200       -> results/band/ln_D5.csv
Resumable: finished (cell, seed) pairs are skipped."""
import argparse, os, sys, itertools, time
from multiprocessing import Pool
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import warnings
warnings.filterwarnings("ignore")
from comp.dgp import Cell
from comp.synth import run_rep, coverage_band
from comp.scores import ALL, EXTRA, JAV

REGS = ["interior", "moderate", "boundary"]
HETS = [0.0, 0.7]


def work(a):
    mode, cell, kw = a
    t = time.time()
    df = run_rep(cell, **kw) if mode == "rep" else coverage_band(cell, **kw)
    df["secs"] = time.time() - t
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="rep")
    ap.add_argument("--family", required=True)
    ap.add_argument("--D", type=int, required=True)
    ap.add_argument("--reps", type=int, default=24)
    ap.add_argument("--K", type=int, default=200)
    ap.add_argument("--n_cal", type=int, default=500)
    ap.add_argument("--n_train", type=int, default=1500)
    ap.add_argument("--regimes", default=",".join(REGS))
    ap.add_argument("--hets", default=",".join(map(str, HETS)))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--tag", default="")
    ap.add_argument("--methods", default="all", help="all | extra | comma list")
    ap.add_argument("--out", default=None)
    ap.add_argument("--eps", type=float, default=1e-3, help="zero replacement for the mult family (other families: 0)")
    ap.add_argument("--subdir", default=None, help="results subdirectory (default synth / band); sweeps use nsweep, epsweep")
    a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "results", a.subdir or ("synth" if a.mode == "rep" else "band"))
    os.makedirs(root, exist_ok=True)
    out = a.out or os.path.join(root, f"{a.family}_D{a.D}{a.tag}.csv")
    done = set()
    if os.path.exists(out):
        d = pd.read_csv(out)
        done = set(zip(d.regime, d.het, d.seed))
    jobs = []
    for reg, het in itertools.product(a.regimes.split(","), map(float, a.hets.split(","))):
        for r in range(a.reps if a.mode == "rep" else 1):
            seed = 1000 + r
            if (reg, het, seed) in done:
                continue
            cell = Cell(family=a.family, D=a.D, regime=reg, het=het, seed=r % 4)  # 4 mean functions
            names = ALL if a.methods == "all" else EXTRA if a.methods == "extra" else JAV if a.methods == "jav" else a.methods.split(",")
            if a.mode == "rep":
                kw = dict(names=names, n_cal=a.n_cal, n_train=a.n_train, seed=seed, do_vol=(a.family != "mult"),
                          eps=(a.eps if a.family == "mult" else 0.0))
            else:
                kw = dict(names=names, n_cal=a.n_cal, n_train=a.n_train, K=a.K, seed=seed, eps=(a.eps if a.family == "mult" else 0.0))
            jobs.append((a.mode, cell, kw))
    print(f"{len(jobs)} units to run -> {out}", flush=True)
    with Pool(a.workers) as p:
        for i, df in enumerate(p.imap_unordered(work, jobs)):
            df.to_csv(out, mode="a", header=not os.path.exists(out), index=False)
            print(f"[{i+1}/{len(jobs)}] {df.family_noise[0]} D{df.D[0]} {df.regime[0]} het{df.het[0]} seed{df.seed[0]} {df.secs[0]:.0f}s", flush=True)
