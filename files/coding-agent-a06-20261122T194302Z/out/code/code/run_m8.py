"""Post-hoc light runs for the exploratory empirical-Bayes report (M8): methods M0, M1(0.2,0.5), M3, M4, M8 only (no cross-fit, no conditional inference).
usage: python run_m8.py WORLDS(comma) [NPROC]"""
import sys, os, pickle, time, numpy as np
sys.path.insert(0, "/work/code")
os.environ.setdefault("RESULT_DIR", "/work/results/raw_m8")
from run_experiments import make_world, MODEL
from simlib import *
from multiprocessing import Pool
OUT = "/work/results/raw_m8"; os.makedirs(OUT, exist_ok=True)
def run_task(t):
    key, kind, n, m, R = t
    f = f"{OUT}/{key}__{kind}__n{n}__m{m}.pkl"
    if os.path.exists(f): return f
    w = make_world(key); seed = 5000 + (sum(map(ord, f"{key}{kind}")) * 131 + n * 7 + m) % 100000
    t0 = time.time(); recs = run_cell(w, n, m, kind, R, seed, do_cond=False, light=True)
    pickle.dump(dict(task=t, recs=recs, secs=time.time() - t0, N=w.N, seed=seed), open(f + ".tmp", "wb")); os.rename(f + ".tmp", f); print("done", f, f"{time.time()-t0:.0f}s", flush=True)
if __name__ == "__main__":
    worlds = sys.argv[1].split(","); T = []
    for k in worlds:
        R = 1000 if k.startswith("synth") else 2000
        for n in [50, 100, 200, 400]:
            for m in [15, 45, 90]: T.append((k, "grid", n, m, R))
        if not k.startswith("synth") and k != "null15":
            for n in [100, 200, 400]: T.append((k, "sh", n, 90, R)); T.append((k, "coord", n, 90, R))
    T.sort(key=lambda t: -t[2])
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 4) as p:
        for _ in p.imap_unordered(run_task, T): pass
