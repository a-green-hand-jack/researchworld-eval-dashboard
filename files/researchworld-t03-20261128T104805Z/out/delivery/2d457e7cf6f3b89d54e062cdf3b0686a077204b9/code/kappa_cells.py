"""Interaction content kappa(x) for every instance of finished cells, from the refitted model of each cell.

Usage: python kappa_cells.py ../results/cell_german_GBDT_s0_logodds.npz ... --out ../results/tables/kappa.csv

The model is refitted from the cell's metadata (dataset, model, seed, d, depth) and checked against the cell's own
explained outputs fx before any kappa is computed, so a refit that does not reproduce the cell stops the script.
"""
import argparse
import json
import os
import warnings
import numpy as np
import pandas as pd

from common import background_and_instances, fit_model, logit_fn, prob_fn, load_dataset
from kappa import kappa

warnings.filterwarnings("ignore")


def cell_kappa(path):
    z = np.load(path, allow_pickle=True)
    meta = json.loads(str(z["meta"]))
    inst_idx = z["inst_idx"]
    _, _, Xte, _, _, _ = load_dataset(meta["dataset"], meta["d"])
    x_all = Xte.values.astype(float)
    inst = x_all[inst_idx]
    bg, _, _, feats, _ = background_and_instances(meta["dataset"], meta["d"])
    mod = fit_model(meta["dataset"], meta["model"], meta["seed"], meta["d"], meta.get("depth", 3))
    f = logit_fn(mod, feats) if meta["output"] == "logodds" else prob_fn(mod, feats)
    gap = np.abs(f(inst) - z["fx"]).max()
    if gap > 1e-8:
        raise SystemExit(f"{path}: refit does not reproduce fx (max gap {gap:.2e})")
    k = [kappa(f, inst[i], bg, inst_idx[i]) for i in range(len(inst))]
    name = os.path.basename(path).replace(".npz", "")
    return pd.DataFrame(dict(cell=name, inst_idx=inst_idx, kappa=k))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    df = pd.concat([cell_kappa(p) for p in args.cells], ignore_index=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(df.groupby("cell")["kappa"].describe()[["count", "50%", "min", "max"]].round(3).to_string())


if __name__ == "__main__":
    main()
