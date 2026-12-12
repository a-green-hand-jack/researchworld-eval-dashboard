"""Loaders and resampling for results/summary/ of the delivered archive (columns in results/summary/README.md).

RESULTS is <archive>/results/summary when this file sits in <archive>/figures/make/; override with the
FIGTAB_RESULTS environment variable. Every float script reads only through here.
"""
import os
import numpy as np
import pandas as pd

RESULTS = os.environ.get("FIGTAB_RESULTS", os.path.join(os.path.dirname(__file__), "..", "..", "results", "summary"))
RNG_SEED = 20261129
N_BOOT = 2000


def read(name):
    p = os.path.join(RESULTS, name)
    if not os.path.exists(p):
        raise FileNotFoundError(f"{p} not found: the float is not drawn without its result file")
    return pd.read_parquet(p) if p.endswith(".parquet") else pd.read_csv(p)


def need(df, cols, what):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        raise KeyError(f"{what}: missing columns {miss}; have {list(df.columns)}")


def cluster_boot_ci(df, stat, cluster=("model_seed", "instance_id"), n_boot=N_BOOT, seed=RNG_SEED, level=0.95):
    """Percentile CI of stat(frame) resampling instances (within model seeds when more than one).

    stat takes a DataFrame and returns a float. Instances are the cluster; with >= 2 model seeds, seeds
    are resampled first, then instances within each drawn seed (the protocol of ANALYSIS_PLAN.md).
    """
    rng = np.random.default_rng(seed)
    seeds = df["model_seed"].unique() if "model_seed" in df else np.array([0])
    by_seed = {s: [g for _, g in df[df["model_seed"] == s].groupby("instance_id")] for s in seeds} if "model_seed" in df else {0: [g for _, g in df.groupby("instance_id")]}
    out = np.empty(n_boot)
    for b in range(n_boot):
        draw_seeds = rng.choice(seeds, size=len(seeds)) if len(seeds) > 1 else seeds
        parts = []
        for s in draw_seeds:
            groups = by_seed[s]
            idx = rng.integers(0, len(groups), size=len(groups))
            parts.extend(groups[i] for i in idx)
        out[b] = stat(pd.concat(parts))
    lo, hi = np.quantile(out, [(1 - level) / 2, 1 - (1 - level) / 2])
    return stat(df), lo, hi
