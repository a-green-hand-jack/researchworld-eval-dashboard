"""Eligible target pairs behind every pair-accuracy cell: per role x regime x n/N x gap bin (gap in SRS standard errors), the pooled number of pairs,
the number of benchmarks with at least MIN pairs, and the benchmarks that have fewer. The count does not depend on the method (checked).
python code/scripts/pairs_eligible.py [--in results/pairwise_by_benchmark.csv] [--out results/pairs_eligible.csv] [--min 100]"""
import argparse
import pandas as pd
ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", default="results/pairwise_by_benchmark.csv"); ap.add_argument("--out", default="results/pairs_eligible.csv")
ap.add_argument("--min", type=int, default=100)
a = ap.parse_args()
d = pd.read_csv(a.inp)
k = ["benchmark", "role", "regime", "n_over_N", "gap_z_lo", "gap_z_hi"]
assert d.groupby(k).n_pairs.nunique().max() == 1, "pair counts differ between methods"
b = d.groupby(k, as_index=False).n_pairs.first()
rows = []
bench = d.groupby(["role", "regime"]).benchmark.unique()  # benchmarks of the regime; one with no pair in a bin has no row there (0 pairs)
for (role, reg, f, lo, hi), g in b.groupby(["role", "regime", "n_over_N", "gap_z_lo", "gap_z_hi"]):
    rows.append(dict(role=role, regime=reg, n_over_N=f, gap_z_lo=lo, gap_z_hi=hi, k_benchmarks_regime=len(bench[(role, reg)]), k_benchmarks_with_pairs=len(g), n_pairs_total=int(g.n_pairs.sum()),
                     k_benchmarks_min_pairs=int((g.n_pairs >= a.min).sum()), min_pairs=a.min,
                     benchmarks_below_min=";".join([f"{x.benchmark}:{x.n_pairs}" for x in g[g.n_pairs < a.min].itertuples()] + [f"{x}:0" for x in sorted(set(bench[(role, reg)]) - set(g.benchmark))])))
o = pd.DataFrame(rows); o.to_csv(a.out, index=False)
print(o[(o.gap_z_lo == 0.5) & (o.n_over_N == 0.02) & (o.role == "confirm")].to_string())
