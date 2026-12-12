"""Read-only check of the result-led outline against delivered decision ledgers."""

import argparse
from pathlib import Path

import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="delivered analysis/results directory")
    args = parser.parse_args()

    def read(name):
        return pd.read_parquet(args.results / name)

    win = read("audit/native/winner.parquet")
    print(win[["schedule", "n", "baseline_winner", "n_challengers", "strict_l", "strict_u",
               "nonstrict_l", "nonstrict_u"]].to_string(index=False))
    for design in ("native", "common"):
        g = read(f"audit/{design}/pair_grid.parquet").query("draw == 0 and k > 0")
        for schedule, observations in g.groupby("schedule"):
            lap = observations.universe_certifies
            ar = observations.arithmetic_certifies
            print(schedule, "denominator", len(observations), "Laplacian", int(lap.sum()),
                  "arithmetic", int(ar.sum()), "Laplacian only", int((lap & ~ar).sum()),
                  "arithmetic only", int((ar & ~lap).sum()))
    keys = ["schedule", "ridge", "design", "draw", "permission", "model_x", "model_y"]
    for design in ("native", "balanced"):
        balanced = read(f"audit/{design}/pairs.parquet").query("balanced and baseline_status == 'strict'")
        if design == "native":
            balanced = balanced.query("schedule == 'mt_gpt'")
        # audit.py includes this known-radius checkpoint when oracle_radius <= search_cap.
        print(design, "balanced cases with exact radius in shared search checkpoints:",
              int((balanced.oracle_radius <= balanced.search_cap).sum()), "/", len(balanced))
        search = read(f"audit/{design}/search.parquet").merge(
            balanced[keys + ["oracle_radius"]], on=keys, validate="many_to_one"
        )
        hits = search.query("k == oracle_radius and sign == -1")
        print(design, "verified at the exact budget by method/stage:",
              hits.groupby(["method", "stage"]).size().to_dict())


if __name__ == "__main__":
    main()
