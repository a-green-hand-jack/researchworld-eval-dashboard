"""Real-data runs: fixed predictor, repeated random fit/cal/test splits.
usage: python code/experiments/run_real.py DATASET OUTPREFIX [--R 200] [--alpha 0.1] [--eps 1e-3]
DATASET: cifar10h:<epoch> | chaos_snli:<model> | chaos_mnli:<model>   (model in roberta_large_mnli, deberta_v3_nli)"""
import argparse, sys, os, json, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cpc.simplex import softmax
from cpc.realdata import run_splits

DATA = os.environ.get("CPC_DATA", "/hutian/data")      # where data/fetch_data.sh put the human label distributions
PRED = os.path.join("results", "predictors")   # saved predictor outputs (logits), see predictors/
def load(name):
    kind, arg = name.split(":")
    if kind == "cifar10h":
        lg = np.load(f"{PRED}/logits_ep{arg}.npy"); H = np.load(f"{DATA}/cifar10h/cifar10h-probs.npy")
        return softmax(lg.astype(float)), H, dict(n_fit=1000, n_cal=2000)
    d = np.load(f"{PRED}/{arg}.npz"); sub = {"chaos_snli": "snli", "chaos_mnli": "mnli_m"}[kind]
    return softmax(d[sub + "_logits"].astype(float)), d[sub + "_human"], dict(n_fit=300, n_cal=500)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("dataset"); ap.add_argument("out"); ap.add_argument("--R", type=int, default=200)
    ap.add_argument("--alpha", type=float, default=0.1); ap.add_argument("--eps", type=float, default=1e-3); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(); t0 = time.time(); P, H, sp = load(a.dataset)
    assert np.allclose(H.sum(1), 1) and np.allclose(P.sum(1), 1)
    res = run_splits(P, H, sp["n_fit"], sp["n_cal"], a.R, a.alpha, a.eps, a.seed)
    np.savez(a.out + "_chat.npz", **{f"chat::{k}": v for k, v in res["chat"].items()}, **{f"lab::{k}": v for k, v in res["labels"].items()}, times=res["times"], P=P, H=H)
    pd.DataFrame(res["split_rows"]).to_parquet(a.out + "_splits.parquet")
    json.dump(dict(dataset=a.dataset, **sp, R=a.R, alpha=a.alpha, eps=a.eps, seed=a.seed, n=len(P), seconds=time.time() - t0), open(a.out + "_cfg.json", "w"))
    print("done", a.dataset, time.time() - t0)
