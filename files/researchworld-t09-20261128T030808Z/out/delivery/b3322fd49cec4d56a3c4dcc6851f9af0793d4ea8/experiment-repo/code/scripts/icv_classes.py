"""i-CV: the share of replications in which cross-validation selects each class, per mechanism and degree graph
(pre-registration rev. 8, i-CV). Read-only on the runs; no new replications.

Usage: python3 scripts/icv_classes.py DEGREE_DIR ICV_DIR [CSV_PATH]

Sigma 0, gamma 1, Bernoulli p = 1/2, the first 200 replications of each cell. A cell whose degree REG-A has zero design
SD is marked trivial (as in scripts/icv_check.py): its bootstrap SE is zero and the match to (iii) is set aside.
With CSV_PATH the shares are also written in long format (graph, mech, reps, class, share), one row per class.
"""

import sys

import pandas as pd

from icv_check import GRAPHS

CLASSES = ("1 linear", "1 quadratic", "1+2 linear", "1+2 quadratic", "1+2+3 linear", "1+2+3 quadratic")


def main(degree_dir, icv_dir, csv_path=None):
    rows = []
    long = []
    for graph in GRAPHS:
        deg = pd.read_csv(f"{degree_dir}/degree_{graph}.csv.gz")
        deg = deg[(deg.method == "REG-A") & (deg.sigma == 0.0) & (deg.p == 0.5) & (deg.gamma == 1.0)]
        icv = pd.read_csv(f"{icv_dir}/icv_{graph}.csv.gz")
        for mech, r in icv.groupby("mech"):
            design_sd = deg[deg.mech == mech].est.std(ddof=1)
            share = r["class"].value_counts(normalize=True).reindex(CLASSES, fill_value=0.0)
            row = dict(graph=graph, mech=mech, reps=len(r), trivial=bool(design_sd < 1e-10))
            row.update({c: share[c] for c in CLASSES})
            rows.append(row)
            long += [dict(graph=graph, mech=mech, reps=len(r), **{"class": c}, share=share[c]) for c in CLASSES]
    out = pd.DataFrame(rows)
    if csv_path:
        pd.DataFrame(long).to_csv(csv_path, index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print("Share of replications in which cross-validation selects each class (sigma 0, gamma 1, p = 1/2, "
          "first 200 replications):")
    print(out.round(3).to_string(index=False))
    print("\nBy mechanism, averaged over the ten graphs (shares of all replications; trivial cells counted):")
    print(out.groupby("mech")[list(CLASSES)].mean().round(3).to_string())
    print(f"\nTrivial (zero design variance) cells: {int(out.trivial.sum())} of {len(out)} "
          f"({', '.join(sorted(out[out.trivial].mech.unique()))})")
    print("Non-trivial cells:")
    print(out[~out.trivial].groupby("mech").size().to_string())
    return out


if __name__ == "__main__":
    main(*sys.argv[1:4])
