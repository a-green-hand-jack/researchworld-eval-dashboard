"""Track C: label sets on CIFAR-10 softmax outputs (pretrained ResNets, CIFAR-10 test set), random cal/test splits.
  python code/scripts/run_trackc.py --reps 100  -> results/trackc/trackc.csv"""
import argparse, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import warnings; warnings.filterwarnings("ignore")
from comp import trackc as T

DATA = os.environ.get("COMP_DATA", "/hutian/data")
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--models", default="resnet20,resnet32,resnet44,resnet56")
    ap.add_argument("--n_cals", default="500,2000,5000")
    ap.add_argument("--alphas", default="0.1,0.05")
    a = ap.parse_args()
    y = np.load(f"{DATA}/c10_labels.npy")
    rows = []
    for model in a.models.split(","):
        P = np.load(f"{DATA}/c10_probs_{model}.npy")
        acc = (P.argmax(1) == y).mean()
        for alpha in map(float, a.alphas.split(",")):
            for n_cal in map(int, a.n_cals.split(",")):
                for r in range(a.reps):
                    rng = np.random.default_rng(3000 + r)
                    for row in T.run_split(P, y, n_cal, rng, alpha=alpha):
                        row.update(model=model, acc=acc, alpha=alpha, n_cal=n_cal, seed=3000 + r)
                        rows.append(row)
                print(model, alpha, n_cal, flush=True)
    out = os.path.join(HERE, "..", "..", "results", "trackc")
    os.makedirs(out, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(out, "trackc.csv"), index=False)
