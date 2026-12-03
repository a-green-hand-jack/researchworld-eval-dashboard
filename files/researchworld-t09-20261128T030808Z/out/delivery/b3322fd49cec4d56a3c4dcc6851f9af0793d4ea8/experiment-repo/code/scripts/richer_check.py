"""Richer model-based bootstrap (i') against the design variance (iii) at sigma 0 (pre-registration rev. 7).

Usage: python3 scripts/richer_check.py DEGREE_DIR RICHER_DIR

For each degree graph and mechanism (sigma 0, gamma 1, Bernoulli p = 1/2) the reference is the design SD of REG-A over
the 500 replications of the degree cell (iii). Each bootstrap is compared on the first 200 replications: the root mean
square of its standard error divided by that SD. A ratio in [0.9, 1.1] matches (iii). The model-based bootstrap (i,
se_mb) and the HC1 standard error (se_hc) of the same replications are reported beside it.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

GRAPHS = ("rr_d5_n2000", "er_d5_n2000", "rr_d10_n2000", "er_d10_n2000", "rr_d20_n2000", "er_d20_n2000",
          "rr_d40_n2000", "er_d40_n2000", "rr_d80_n2000", "er_d80_n2000")
MATCH_LO, MATCH_HI = 0.9, 1.1


def rms(x):
    x = np.asarray(x, dtype=float)
    return float(np.sqrt(np.nanmean(x ** 2)))


def main(degree_dir, richer_dir):
    rows = []
    for graph in GRAPHS:
        if not Path(f"{richer_dir}/richer_{graph}.csv.gz").exists():
            continue
        deg = pd.read_csv(f"{degree_dir}/degree_{graph}.csv.gz")
        deg = deg[(deg.method == "REG-A") & (deg.sigma == 0.0) & (deg.p == 0.5) & (deg.gamma == 1.0)]
        rich = pd.read_csv(f"{richer_dir}/richer_{graph}.csv.gz")
        for (mech, variant), r in rich.groupby(["mech", "variant"]):
            d = deg[deg.mech == mech]
            design_sd = d.est.std(ddof=1)
            first = d[d.rep < r.rep.max() + 1]
            merged = r.merge(first[["rep", "est", "se_hc", "se_mb"]], on="rep", suffixes=("", "_deg"))
            # the bootstrap's own replicates must be the degree cell's estimates (same assignment and outcome)
            est_gap = float(np.max(np.abs(merged.est - merged.est_deg)))
            # a design with no variance (linear and interaction at sigma 0: the estimate is exact) has no ratio: the
            # bootstrap matches it when its own SE is zero too
            zero = design_sd < 1e-10
            ratio = np.nan if zero else rms(merged.se_richer) / design_sd
            matches = rms(merged.se_richer) < 1e-10 if zero else MATCH_LO <= ratio <= MATCH_HI
            rows.append(dict(graph=graph, mech=mech, variant=variant, reps=len(merged), design_sd=design_sd,
                             se_hc_ratio=np.nan if zero else rms(merged.se_hc) / design_sd,
                             se_mb_ratio=np.nan if zero else rms(merged.se_mb) / design_sd,
                             se_richer_ratio=ratio, matches=bool(matches), est_gap=est_gap))
    out = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print("Ratios of root-mean-square standard errors (first 200 replications) to the design SD (500 replications), "
          "sigma 0, p = 1/2, gamma = 1:")
    print(out.round(4).to_string(index=False))
    print(f"\nmax |est - degree est| over replications (must be ~0): {out.est_gap.max():.2e}")
    print(f"matches (iii) in {int(out.matches.sum())} of {len(out)} cells (ratio in [{MATCH_LO}, {MATCH_HI}]; "
          "zero design variance matched by a zero SE)")
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
