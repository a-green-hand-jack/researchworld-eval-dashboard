"""MTEB on the common-target design, in the same form as helm_summary.py (experiment-repo#7, paper-repo#14 review).

paper-repo's T7 puts MTEB's common-target numbers next to HELM's, but its MTEB column comes from the primary
family (common_rnd20.csv, the per-task intersection estimator), not from common_targets.py. This writes the MTEB
common-target differences (selector minus random, per held-out model, bootstrap over models, paired_diff of
helm_summary.py) so that both matrices are read from one estimator on one design.

Output: /hutian/work/results/common_all_diff.csv, the columns of helm_diff.csv (design "common").
Usage: python3 mteb_common_diff.py
"""

import glob

import pandas as pd

import helm_summary as hs

RES = "/hutian/work/results"


def main():
    files = sorted(glob.glob(f"{RES}/common_all_s*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df["selector"] = df.selector.str.replace(r"^random_d\d+$", "random", regex=True)
    df = df[df.selector.isin(["random", "facility", "kmedoids", "pivqr", "aopt"])]
    diffs = hs.paired_diff(df[hs.COLS], "common")
    diffs.to_csv(f"{RES}/common_all_diff.csv", index=False)
    pd.set_option("display.width", 200)
    print(f"files: {len(files)}; models: {df.model.nunique()}")
    print(diffs.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
