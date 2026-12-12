"""Shared loading and interval helpers for summarize.py, fits.py, decompose.py."""
import os, re, numpy as np, pandas as pd
from scipy.stats import t as tdist, norm, chi2


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def load(stem):
    base = os.path.basename(stem)
    m = re.match(r"([a-z0-9_]+?)(?:_tau([0-9.]+))?(?:_s(\d+))?$", base)
    tag, tau, ps = m.group(1), m.group(2), m.group(3)
    cells = pd.read_parquet(stem + "_cells.parquet"); reps = pd.read_parquet(stem + "_reps.parquet")

    meta = dict(tag=tag, tau=float(tau) if tau else np.nan, pool_seed=int(ps) if ps else 0)
    reps = reps.merge(cells[["id", "gen", "n", "K", "proc", "params"]], left_on="cell_id", right_on="id").drop(columns="id")
    prot = None
    if os.path.exists(stem + "_protocols.parquet"):
        prot = pd.read_parquet(stem + "_protocols.parquet")
        if "kind" not in prot: prot["kind"] = "mc"; prot["boot"] = -1
        prot = prot.merge(cells[["id", "gen", "n", "K", "proc", "params"]], left_on="cell_id", right_on="id").drop(columns="id")
    for k, v in meta.items():
        reps[k] = v
        if prot is not None: prot[k] = v
    return reps, prot


KEY = ["tag", "tau", "gen", "proc", "params", "n", "K"]


def pool_level(vals_by_pool, boot_vals, boot_noise, center):
    """pool-level interval for a statistic: across pool seeds if several, else bootstrap (noise-corrected)."""
    if len(vals_by_pool) > 1:
        sd = np.std(vals_by_pool, ddof=1); h = tdist.ppf(0.975, len(vals_by_pool) - 1) * sd / np.sqrt(len(vals_by_pool))
        return center - h, center + h, sd
    if len(boot_vals) > 3:
        v = np.var(boot_vals, ddof=1) - boot_noise
        if v <= 0:      # between-pool variance not distinguishable from the within-pool replication noise: no interval claimed
            return np.nan, np.nan, np.nan
        return center - 1.96 * np.sqrt(v), center + 1.96 * np.sqrt(v), np.sqrt(v)
    return np.nan, np.nan, np.nan


def pool_sd_ub(boot_vals, boot_noise):
    """95% upper bound on the between-pool sd from the bootstrap replicates (chi-square bound on their variance, noise removed);
    reported when pool_level returns no interval."""
    b = len(boot_vals)
    if b < 4: return np.nan
    return float(np.sqrt(max(0.0, (b - 1) * np.var(boot_vals, ddof=1) / chi2.ppf(0.05, b - 1) - boot_noise)))
