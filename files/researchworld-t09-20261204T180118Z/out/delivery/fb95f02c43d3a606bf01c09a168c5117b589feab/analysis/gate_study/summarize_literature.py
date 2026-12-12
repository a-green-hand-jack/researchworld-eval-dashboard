"""Validate and summarize the fixed mid-size and public-graph literature benchmark subset."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .design import DESIGNS
from .literature_baselines import IDS, METHODS_EXTENSION
from .simulate import MECHANISMS, RHOS
from .summarize import CELL, error_summary, paired_row, write_archive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--main-raw", required=True, type=Path)
    p.add_argument("--results", required=True, type=Path)
    p.add_argument("--reps", default=400, type=int)
    p.add_argument("--ids", default=",".join(map(str, IDS)))
    p.add_argument("--designs", default=",".join(DESIGNS))
    args = p.parse_args()
    keys = ["graph_id", "rep", "design", "mechanism", "rho"]
    parts = []
    for i in map(int, args.ids.split(",")):
        for d in args.designs.split(","):
            f = pd.read_parquet(args.raw / f"literature_{i:02d}_{d}.parquet")
            assert len(f) == args.reps * len(MECHANISMS) * len(RHOS) and not f.duplicated(keys).any()
            assert np.all(f.graph_id == i) and np.all(f.design == d)
            parts.append(f)
    f = pd.concat(parts, ignore_index=True)
    meta = pd.read_csv(args.results / "graphs.tsv", sep="\t")[["graph_id", *CELL]].drop_duplicates()
    common = ["linear", "cubic", "cv", "two_hop", "local_interaction", "oracle"]
    base_cols = [*keys, "truth", *[f"estimate_{m}" for m in common]]
    base = pd.concat([pd.read_parquet(args.main_raw / f"outcome_{i:02d}_{d}.parquet", columns=base_cols)
                      for i in map(int, args.ids.split(",")) for d in args.designs.split(",")], ignore_index=True)
    write_archive(f, args.results / "literature_outcomes.parquet")
    g = f.merge(base, on=keys, how="left", validate="one_to_one", suffixes=("", "_base"))
    np.testing.assert_allclose(g.truth, g.truth_base, atol=0, rtol=0)
    blind = pd.read_parquet(args.results / "trials.parquet", columns=[*keys[:3], "blind"])
    twin = f[f.mechanism.isin(["linear","tail"])].merge(blind[blind.blind], on=keys[:3],
                                                         validate="many_to_one")
    ix = [*keys[:3],"rho"]
    l = twin[twin.mechanism == "linear"].sort_values(ix)
    t = twin[twin.mechanism == "tail"].sort_values(ix)
    np.testing.assert_array_equal(l[ix].to_numpy(),t[ix].to_numpy())
    cols = [f"estimate_{m}" for m in METHODS_EXTENSION]
    np.testing.assert_allclose(l[cols],t[cols],atol=1e-12,rtol=0.,equal_nan=True)
    g = g.merge(meta, on="graph_id", validate="many_to_one")
    groups = [*CELL, "design", "mechanism", "rho"]
    errors = error_summary(g, groups, [*METHODS_EXTENSION, *common])
    errors.to_csv(args.results / "literature_errors.tsv", sep="\t", index=False, float_format="%.12g")
    diagnostics = []
    for key, block in g.groupby(groups, dropna=False, sort=True):
        for m in ("refex", "post_refex"):
            failures = block[f"{m}_lambda_candidates_nonconvergent"].to_numpy()
            masks = block[f"{m}_feature_mask"].to_numpy()
            diagnostics.append({**dict(zip(groups,key)), "method":m, "n_trials":len(block),
                                "n_with_excluded_lambda":int(np.count_nonzero(failures)),
                                "mean_excluded_lambdas":failures.mean(),
                                "max_excluded_lambdas":int(failures.max()),
                                "n_no_features_selected":int(np.count_nonzero(masks == 0))})
    pd.DataFrame(diagnostics).to_csv(args.results / "literature_optimization.tsv", sep="\t",index=False,
                                      float_format="%.12g")
    rows = []
    for key, block in g.groupby(groups, dropna=False, sort=True):
        for m1 in METHODS_EXTENSION:
            for m0 in common:
                x = (block[f"estimate_{m1}"]-block.truth).to_numpy()
                y = (block[f"estimate_{m0}"]-block.truth).to_numpy()
                rows.append(paired_row(dict(zip(groups,key)), {"method1":m1,"method0":m0}, x,y,block.graph_id.to_numpy()))
    pd.DataFrame(rows).to_csv(args.results / "literature_paired.tsv", sep="\t",index=False,float_format="%.12g")
    print(f"Validated {len(f)} literature benchmark outcomes with same truth and run IDs.")


if __name__ == "__main__":
    main()
