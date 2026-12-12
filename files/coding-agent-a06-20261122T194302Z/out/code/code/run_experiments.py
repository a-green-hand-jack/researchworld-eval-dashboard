"""Driver: builds the task list and runs it with a process pool; one pickle per task in /work/results/raw.
usage: python run_experiments.py WORLDS(comma) [NPROC]   (worlds: r15, r05, null15, synth)"""
import sys, os, glob, pickle, time, numpy as np
sys.path.insert(0, "/work/code")
from simlib import *
from multiprocessing import Pool
OUT = os.environ.get("RESULT_DIR", "/work/results/raw"); os.makedirs(OUT, exist_ok=True)
R_OVERRIDE = int(os.environ.get("R_OVERRIDE", "0"))
MODEL = {"r15": "Qwen2.5-1.5B-Instruct", "r05": "Qwen2.5-0.5B-Instruct", "null15": "Qwen2.5-1.5B-Instruct"}
NMAX = {"r15": 2000, "r05": 2000, "null15": 2000}
NS_ = [50, 100, 200, 400]; MS_ = [2, 5, 15, 45, 90]

def load_Y(model, nmax):
    fs = sorted(glob.glob(f"/work/cache/{model}/chunk_*.npz")); Y = np.concatenate([np.load(f)["correct"] for f in fs]).astype(np.uint8)
    return Y[:nmax]

def make_world(key, spec=None):
    if key in MODEL:
        Y = load_Y(MODEL[key], NMAX[key]); Y = Y[:(len(Y) // 25) * 25]
        return NullWorld(Y, seed=7) if key.startswith("null") else RealWorld(Y)
    if key.startswith("synth"):   # synth_tau_sa
        _, tau, se = key.split("_"); return SynthWorld(K=90, base_acc=0.30, se=float(se), tau=float(tau), seed=11)

def tasks_for(key):
    T = []
    R = 1000 if key.startswith("synth") else 2000
    if key.startswith("synth"):
        for n in NS_:
            for m in [15, 90]: T.append((key, "grid", n, m, R))
        return T
    for n in NS_:
        for m in MS_: T.append((key, "grid", n, m, R))
    if key in ("r15", "r05"):
        for n in [100, 200, 400]:
            T.append((key, "sh", n, 90, R)); T.append((key, "coord", n, 90, R)); T.append((key, "sh", n, 15, R))
        for n in [100, 200]: T.append((key, "grid_lowspread", n, 18, R)); T.append((key, "grid", n, 18, R))
        for n in NS_:
            for m in [15, 89]: T.append((key, "claim_default", n, m, R)); T.append((key, "claim_oracle", n, m, R))
        for n in NS_: T.append((key, "compare", n, 0, R))
    return T

def run_task(t):
    key, kind, n, m, R = t
    if R_OVERRIDE: R = R_OVERRIDE
    f = f"{OUT}/{key}__{kind}__n{n}__m{m}.pkl"
    if os.path.exists(f): return f
    w = make_world(key); seed = 1000 + abs(hash((key, kind, n, m))) % 100000 if False else 1000 + (sum(map(ord, f"{key}{kind}")) * 131 + n * 7 + m) % 100000
    t0 = time.time(); rng = np.random.default_rng(seed)
    if kind in ("grid", "sh", "coord"):
        recs = run_cell(w, n, m, kind, R, seed, do_cond=(kind == "grid"))
    elif kind == "grid_lowspread":
        def cf(r): d = r.integers(5); return d * 18 + np.sort(r.choice(18, m, replace=False))
        recs = run_cell(w, n, m, "grid", R, seed, cand_fn=cf)
    elif kind in ("claim_default", "claim_oracle"):
        base = 0 if kind == "claim_default" else int(np.argmax(w.theta))
        recs = [claim_replicate(w, n, m, base, rng) for _ in range(R)]
    elif kind == "compare":
        recs = [compare_replicate(w, n, rng) for _ in range(R)]
    pickle.dump(dict(task=t, recs=recs, secs=time.time() - t0, N=w.N, seed=seed), open(f + ".tmp", "wb")); os.rename(f + ".tmp", f)
    print("done", f, f"{time.time()-t0:.0f}s", flush=True); return f

if __name__ == "__main__":
    worlds = sys.argv[1].split(","); npr = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    T = []
    for k in worlds:
        if k == "synth":
            for tau in (0.0, 0.1, 0.3):
                for se in (0.3, 1.0): T += tasks_for(f"synth_{tau}_{se}")
        else: T += tasks_for(k)
    # longest first: larger n, sh/coord
    T.sort(key=lambda t: -(t[2] * (3 if t[1] in ("sh", "coord") else 1)))
    with Pool(npr) as p:
        for _ in p.imap_unordered(run_task, T): pass
