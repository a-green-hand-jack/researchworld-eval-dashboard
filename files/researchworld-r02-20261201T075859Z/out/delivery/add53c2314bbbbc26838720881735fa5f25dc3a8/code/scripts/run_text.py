"""Track R on the interior-mass real set (20 Newsgroups topic proportions, see prep_topics.py).
  python code/scripts/run_text.py --K 5 --reps 24   -> results/real/topics_K5_nc<n_cal>_eps<eps>.csv   (resumable)"""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import warnings; warnings.filterwarnings("ignore")
from comp.real import run_real_rep
from comp.scores import ALL, JAV

DATA = os.environ.get("COMP_DATA", "/hutian/data")


def work(a):
    K, seed, kw = a
    X, Y = np.load(f"{DATA}/topics/X_K{K}.npy"), np.load(f"{DATA}/topics/Y_K{K}.npy")
    t = time.time()
    df = run_real_rep(X, Y, seed=seed, **kw)
    df["secs"] = time.time() - t
    df["model"], df["n_cal"], df["K"] = "mlp_on_tfidf_svd", kw["n_cal"], K
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--K", type=int, default=5)
    ap.add_argument("--reps", type=int, default=24)
    ap.add_argument("--n_train", type=int, default=1500)
    ap.add_argument("--n_cal", type=int, default=1000)
    ap.add_argument("--eps", type=float, default=1e-3)
    ap.add_argument("--n_vx", type=int, default=40)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--methods", default="all", help="all | jav | comma list")
    ap.add_argument("--subdir", default="real", help="results subdirectory (jav: results/jav)")
    a = ap.parse_args()
    root = os.path.join(HERE, "..", "..", "results", a.subdir)
    os.makedirs(root, exist_ok=True)
    out = os.path.join(root, f"topics_K{a.K}_nc{a.n_cal}_eps{a.eps:g}.csv")
    done = set(pd.read_csv(out).seed) if os.path.exists(out) else set()
    names = ALL if a.methods == "all" else JAV if a.methods == "jav" else a.methods.split(",")
    kw = dict(n_train=a.n_train, n_cal=a.n_cal, eps=a.eps, variant="refit", do_vol=True, n_vx=a.n_vx, names=names)
    jobs = [(a.K, 4000 + r, kw) for r in range(a.reps) if 4000 + r not in done]
    print(f"{len(jobs)} units -> {out}", flush=True)
    with Pool(a.workers) as p:
        for i, df in enumerate(p.imap_unordered(work, jobs)):
            df.to_csv(out, mode="a", header=not os.path.exists(out), index=False)
            print(f"[{i+1}/{len(jobs)}] seed{df.seed[0]} {df.secs[0]:.0f}s", flush=True)
