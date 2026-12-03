"""Aggregate Monte-Carlo outputs into per-(cell, method) summary tables.
Usage: python -I code/summarize.py results/real results/synth out_dir

Randomness described by the intervals: Monte-Carlo trials (each trial re-draws labelled sample, unlabelled sample and
fold assignment from a FIXED pool/data-generating process).  Coverage: Wilson 95% CI over trials.  Width ratios: paired
percentile bootstrap over trials (2000 resamples), i.e. the interval describes Monte-Carlo error only, NOT variation
across datasets.
"""
import glob, json, os, re, sys
import numpy as np
import pandas as pd
from scipy import stats

NB = 2000
REFS = ("ppipp_t", "ppipp_z")
R2KEY = {"ppipp_t": "rho2", "sp3_t": "sp3", "sp5_t": "sp5", "sp8_t": "sp8", "bin10_t": "bin10", "cfiso_t": "iso_heldout",
         "linX_t": "linX", "sp3X_t": "sp3X", "cfgbm_t": "gbmX_heldout", "sp3_lam1": "sp3"}
BINARY_PREFIX = ("pool-galaxies", "pool-forest", "pool-alphafold", "pool-census_healthcare", "plankton", "binpred")


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def predicted_q(pop, method, r):
    """Asymptotic width ratio vs PPI++ implied by population R^2 (see DESIGN.md)."""
    if pop is None or method not in R2KEY or R2KEY[method] not in pop:
        return np.nan
    rho2, e2 = pop["rho2"], pop[R2KEY[method]]
    den = 1 - rho2 / (1 + r)
    if method == "sp3_lam1":
        return float(np.sqrt(((1 - e2) + e2 * r) / den))
    return float(np.sqrt((1 - e2 / (1 + r)) / den))


def summarize_dir(d, pop, rng):
    rows = []
    for f in sorted(glob.glob(f"{d}/*.npz")):
        z = np.load(f, allow_pickle=False)
        cid = os.path.basename(f)[:-4]
        m = re.match(r"(.*)_n(\d+)_N(\d+)$", cid)
        setting, n, N = m.group(1), int(m.group(2)), int(m.group(3))
        names = [str(s) for s in z["methods"]]
        lo, hi, truth = z["lo"], z["hi"], float(z["truth"])
        assert not np.isnan(lo).any() and not np.isnan(hi).any(), cid
        R = lo.shape[0]
        width = hi - lo
        cover = (lo <= truth) & (truth <= hi)
        binary = setting.startswith(BINARY_PREFIX)
        cwidth = np.minimum(hi, 1.0) - np.maximum(lo, 0.0) if binary else width
        counts = rng.multinomial(R, np.full(R, 1.0 / R), size=NB).astype(float) / R   # NB x R bootstrap weights
        bw = counts @ width                                                          # NB x M bootstrap mean widths
        bcw = counts @ cwidth
        refs = {r: names.index(r) for r in REFS}
        for j, name in enumerate(names):
            k = int(cover[:, j].sum())
            lw, uw = wilson(k, R)
            row = dict(cell=cid, setting=setting, n=n, N=N, r=n / N, method=name, R=R, coverage=k / R, cov_lo=lw, cov_hi=uw,
                       width=width[:, j].mean(), width_sd=width[:, j].std(ddof=1), cwidth=cwidth[:, j].mean(),
                       bias=(z["theta"][:, j] - truth).mean(), rmse=np.sqrt(((z["theta"][:, j] - truth) ** 2).mean()),
                       sec_per_trial=float(z["seconds_per_method"][j]) / R)
            for rn, rj in refs.items():
                q = bw[:, j] / bw[:, rj]
                row[f"q_{rn}"] = width[:, j].mean() / width[:, rj].mean()
                row[f"q_{rn}_lo"], row[f"q_{rn}_hi"] = np.percentile(q, [2.5, 97.5])
                qc = bcw[:, j] / bcw[:, rj]
                row[f"qc_{rn}"] = cwidth[:, j].mean() / cwidth[:, rj].mean()
                row[f"qc_{rn}_lo"], row[f"qc_{rn}_hi"] = np.percentile(qc, [2.5, 97.5])
            # paired coverage difference vs ppipp_t (McNemar-type SE)
            dcov = cover[:, j].astype(float) - cover[:, refs["ppipp_t"]].astype(float)
            row["dcov_vs_ppipp_t"], row["dcov_se"] = dcov.mean(), dcov.std(ddof=1) / np.sqrt(R)
            row["q_pred"] = predicted_q(pop.get(setting), name, n / N)
            row["binary"] = binary
            rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pop = json.load(open("/work/results/population.json"))
    out = sys.argv[-1]
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(12345)
    for d in sys.argv[1:-1]:
        df = summarize_dir(d, pop, rng)
        df.to_csv(f"{out}/summary_{os.path.basename(d)}.csv", index=False)
        print(d, df.shape)
