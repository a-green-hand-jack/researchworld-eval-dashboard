"""Per-instance file (experiment-repo#2 item 2). usage: export_instance.py -> results/instance_level.parquet
Concatenation of $WORK/inst/*.parquet (instance_level.py): one row per (dataset, model, estimator_code, instance, budget); instance_set in {population, margin_strat}.
Columns are defined in results/README.md (section instance_level.parquet). German cells included once instance_level has been run for them."""
import os, glob
import numpy as np, pandas as pd

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def main():
    fs = sorted(glob.glob(f"{WORK}/inst/*.parquet"))
    df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    # largest |phi*| of the instance (from the exact Shapley vectors stored with the tables) and the near-tied flag: gap between the two largest |phi*| < 1e-3 max|phi*|
    mx = {}
    for (ds, m), _ in df.groupby(["dataset", "model"]):
        for f in sorted(glob.glob(f"{WORK}/tables/{ds}_{m}_*_*.npz"), key=lambda f: int(f.split("_")[-2])):
            z = np.load(f); lo = int(z["lo"])
            for k, v in enumerate(np.abs(z["PHI"]).max(1)):
                mx[(ds, m, lo + k)] = float(v)
    df["phi_max_abs"] = [mx[k] for k in zip(df.dataset, df.model, df.instance)]
    df["near_tied"] = df.gap_abs < 1e-3 * df.phi_max_abs
    df.to_parquet(f"{OUT}/instance_level.parquet", index=False, compression="zstd")
    print(len(fs), "cells", len(df), "rows", df.groupby("dataset").size().to_dict())


if __name__ == "__main__":
    main()
