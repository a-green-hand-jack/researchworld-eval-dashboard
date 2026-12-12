"""Recompute intervals from the exported primary bundle contrasts (not raw predictions)."""
import argparse
import csv
from pathlib import Path
from statistics import fmean, stdev

import numpy as np
from scipy.stats import t


KEYS = (
    ("primary", "mae"), ("primary", "pair_loss"), ("correction", "mse"),
    ("fit_rule", "mse"), ("net_matched", "mse"), ("net_matched_adaptive", "mse"),
    ("net_matched", "pair_loss"),
)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("exports", type=Path, help="smudged results/ from the study revision")
    p = ap.parse_args().exports
    with (p / "contrasts.csv").open(newline="") as f:
        saved = {
            (r["contrast"], r["endpoint"], float(r["level"])): r
            for r in csv.DictReader(f)
            if (r["panel"], r["benchmark"], r["k"]) == ("publisher_openllm", "macro", "50")
        }
    with np.load(p / "primary_bundle_contrasts.npz", allow_pickle=False) as d:
        for contrast, endpoint in KEYS:
            x = d[f"{contrast}__{endpoint}"].tolist()
            n, mu = len(x), fmean(x)
            assert n == 1439 and np.isfinite(x).all()
            for level in (0.95, 0.975):
                halfwidth = t.ppf((1 + level) / 2, n - 1) * stdev(x) / n**0.5
                values = (mu, mu - halfwidth, mu + halfwidth)
                ref = [float(saved[contrast, endpoint, level][key]) for key in ("estimate", "lo", "hi")]
                np.testing.assert_allclose(values, ref, atol=1e-12, rtol=0)
                print(contrast, endpoint, level, *(f"{v:.6f}" for v in values))
        difference = d["correction__mse"] + d["fit_rule__mse"] - d["net_matched__mse"]
        np.testing.assert_allclose(difference, 0, atol=1e-12, rtol=0)
        print("maximum per-bundle mechanism addition residual", abs(difference).max())
    row = saved["primary", "clip_mae", 0.95]
    print("exported score clipping sensitivity", *(f"{float(row[k]):.6f}" for k in ("estimate", "lo", "hi")))


if __name__ == "__main__":
    main()
