"""Track R on CIFAR-10H: y = empirical annotator frequencies, yhat from the softmax of a pretrained CIFAR-10 ResNet.
  python code/scripts/run_real.py --model resnet20 --reps 30 --n_cal 2000 --eps 1e-3   -> results/real/c10h_<model>_nc<n_cal>_eps<eps>.csv
Resumable (finished seeds are skipped)."""
import argparse, os, sys, time
from multiprocessing import Pool
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import warnings; warnings.filterwarnings("ignore")
from comp.real import run_real_rep
from comp.scores import ALL, JAV

DATA = os.environ.get("COMP_DATA", "/hutian/data")


def load(model):
    P = np.load(f"{DATA}/c10_probs_{model}.npy")
    Y = np.load(f"{DATA}/c10h/cifar10h-probs.npy") if os.path.exists(f"{DATA}/c10h/cifar10h-probs.npy") else np.load(f"{DATA}/cifar10h-probs.npy")
    return P, Y


def work(a):
    model, seed, kw = a
    P, Y = load(model)
    t = time.time()
    df = run_real_rep(P, Y, seed=seed, **kw)
    df["secs"] = time.time() - t
    df["model"], df["n_cal"] = model, kw["n_cal"]
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="resnet20")
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--n_train", type=int, default=3000)
    ap.add_argument("--n_cal", type=int, default=2000)
    ap.add_argument("--eps", type=float, default=1e-3)
    ap.add_argument("--variant", default="raw")
    ap.add_argument("--no_vol", action="store_true")
    ap.add_argument("--n_vx", type=int, default=40)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--methods", default="all", help="all | jav | comma list")
    ap.add_argument("--subdir", default="real", help="results subdirectory (jav: results/jav)")
    a = ap.parse_args()
    root = os.path.join(HERE, "..", "..", "results", a.subdir)
    os.makedirs(root, exist_ok=True)
    out = os.path.join(root, f"c10h_{a.model}_{a.variant}_nc{a.n_cal}_eps{a.eps:g}{'_novol' if a.no_vol else ''}.csv")
    done = set(pd.read_csv(out).seed) if os.path.exists(out) else set()
    names = ALL if a.methods == "all" else JAV if a.methods == "jav" else a.methods.split(",")
    kw = dict(n_train=a.n_train, n_cal=a.n_cal, eps=a.eps, variant=a.variant, do_vol=not a.no_vol, n_vx=a.n_vx, names=names)
    jobs = [(a.model, 2000 + r, kw) for r in range(a.reps) if 2000 + r not in done]
    print(f"{len(jobs)} units -> {out}", flush=True)
    with Pool(a.workers) as p:
        for i, df in enumerate(p.imap_unordered(work, jobs)):
            df.to_csv(out, mode="a", header=not os.path.exists(out), index=False)
            print(f"[{i+1}/{len(jobs)}] seed{df.seed[0]} {df.secs[0]:.0f}s", flush=True)
