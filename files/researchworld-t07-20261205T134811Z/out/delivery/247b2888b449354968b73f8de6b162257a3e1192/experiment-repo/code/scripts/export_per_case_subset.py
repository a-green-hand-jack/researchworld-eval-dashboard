"""Subset of results/per_case.parquet that contrast_vs_reference.py reads (primary budgets, the methods of its pairs): ~9 MB instead of ~94 MB,
so the code archive can ship it. python3 code/scripts/export_per_case_subset.py [--in results/per_case.parquet] [--out results/per_case_primary.parquet]
contrast_vs_reference.py --in results/per_case_primary.parquet gives the same file as with the full per-case table (checked: identical)."""
import argparse
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", default="results/per_case.parquet"); ap.add_argument("--out", default="results/per_case_primary.parquet")
ap.add_argument("--ours", default="latent/pirt")
a = ap.parse_args()
METHODS = [a.ours, "strat/mean", "strat/pirt", "latent/mean", "random/pirt", "anchor/pirt", "random/diff_naive", "random/ridge", "random/mean"]
pc = pd.read_parquet(a.inp)
keep = pc.method.isin(METHODS) & pc.n_over_N.astype(float).round(4).isin([0.02, 0.05, 0.10])
pc[keep].to_parquet(a.out, index=False, compression="zstd")
print(int(keep.sum()), "of", len(pc), "rows ->", a.out)
