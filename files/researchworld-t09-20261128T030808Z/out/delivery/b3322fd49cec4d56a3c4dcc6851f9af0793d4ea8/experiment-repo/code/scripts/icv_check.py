"""i-CV: the bootstrap with the generating class chosen by cross-validation, against design variance (iii) at sigma 0
(pre-registration rev. 8).

Usage: python3 scripts/icv_check.py DEGREE_DIR ICV_DIR [RICHER_DIR]

For each degree graph and mechanism (sigma 0, gamma 1, Bernoulli p = 1/2) the reference is the design SD of REG-A over
the 500 replications of the degree cell (iii). The i-CV standard error is compared on the first 200 replications: the
root mean square of se_icv divided by that SD; a ratio in [0.9, 1.1] matches (iii). Zero design variance is matched by
a zero SE. The class chosen by cross-validation is counted over the replications. With RICHER_DIR, the rev. 7 ratios
of i-Q (and of i-Q2 for two_hop) are printed beside it for reference; they are not the i-CV test.
"""

import sys

import numpy as np
import pandas as pd

GRAPHS = ("rr_d5_n2000", "er_d5_n2000", "rr_d10_n2000", "er_d10_n2000", "rr_d20_n2000", "er_d20_n2000",
          "rr_d40_n2000", "er_d40_n2000", "rr_d80_n2000", "er_d80_n2000")
MATCH_LO, MATCH_HI = 0.9, 1.1


def rms(x):
    return float(np.sqrt(np.nanmean(np.asarray(x, dtype=float) ** 2)))


def main(degree_dir, icv_dir, richer_dir=None):
    rows = []
    for graph in GRAPHS:
        deg = pd.read_csv(f"{degree_dir}/degree_{graph}.csv.gz")
        deg = deg[(deg.method == "REG-A") & (deg.sigma == 0.0) & (deg.p == 0.5) & (deg.gamma == 1.0)]
        icv = pd.read_csv(f"{icv_dir}/icv_{graph}.csv.gz")
        rich = pd.read_csv(f"{richer_dir}/richer_{graph}.csv.gz") if richer_dir else None
        for mech, r in icv.groupby("mech"):
            d = deg[deg.mech == mech]
            design_sd = d.est.std(ddof=1)
            merged = r.merge(d[["rep", "est"]], on="rep", suffixes=("", "_deg"))
            # the bootstrap's replicates are the degree cell's estimates (same assignment and outcome)
            est_gap = float(np.max(np.abs(merged.est - merged.est_deg)))
            zero = design_sd < 1e-10
            ratio = np.nan if zero else rms(merged.se_icv) / design_sd
            matches = rms(merged.se_icv) < 1e-10 if zero else MATCH_LO <= ratio <= MATCH_HI
            top = r["class"].value_counts()
            row = dict(graph=graph, mech=mech, reps=len(merged), design_sd=design_sd,
                       icv_ratio=ratio, matches=bool(matches), est_gap=est_gap,
                       chosen=f"{top.index[0]} ({top.iloc[0] / len(r):.2f})", n_classes=len(top))
            if rich is not None:
                q = rich[rich.mech == mech]
                for variant in sorted(q.variant.unique()):
                    qv = q[q.variant == variant]
                    row[f"ratio_{variant}"] = np.nan if zero else rms(qv.se_richer) / design_sd
            rows.append(row)
    out = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print("Ratios of root-mean-square standard errors (first 200 replications) to the design SD (500 replications), "
          "sigma 0, p = 1/2, gamma = 1:")
    print(out.round(4).to_string(index=False))
    print(f"\nmax |est - degree est| over replications (must be ~0): {out.est_gap.max():.2e}")
    print(f"i-CV matches (iii) in {int(out.matches.sum())} of {len(out)} cells (ratio in [{MATCH_LO}, {MATCH_HI}]; "
          "zero design variance matched by a zero SE)")
    by_mech = out.groupby("mech").agg(cells=("graph", "size"), matches=("matches", "sum"),
                                      min_ratio=("icv_ratio", "min"), max_ratio=("icv_ratio", "max"))
    print("\nBy mechanism:")
    print(by_mech.round(3).to_string())
    return out


if __name__ == "__main__":
    main(*sys.argv[1:])
