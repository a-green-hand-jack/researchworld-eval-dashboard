"""E0 resolution table: what the design can resolve, per (gen, proc, n, K) cell of a resolution run (synthetic arm shaped like
the real pool: N=1000, C=160, 12-question reservoir). Reads the summarize.py tables.
Columns: split arithmetic (n, report/truth block sizes out of N), truth-block SE of an accuracy, delta with MC and pool intervals,
minimum detectable difference between two cells at 80% power, 5% two-sided (2.8 * sqrt(2) * sd / sqrt(R) for MC noise;
2.8 * sqrt(2) * pool_sd for pool-level noise, with the chi-square upper bound used where the bootstrap shows no pool-level variance),
minimum detectable coverage difference at the cell's replication count R (Monte-Carlo only).
Usage: resolution.py OUT.csv DELTA.csv PROTOCOLS.csv N"""
import sys, numpy as np, pandas as pd
out, dp, pp, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
D = pd.read_csv(dp); P = pd.read_csv(pp); RES = 12; Z = 1.96 + 0.84
D["truth_block"] = np.where(D.gen == "D", N - D.n, N - D.n - RES)     # D: the reservoir lies inside S
D["search_set"] = D.n; D["reservoir"] = RES
D["truth_block_se"] = np.sqrt(D.fresh * (1 - D.fresh) / D.truth_block)
D["mdd_mc"] = Z * np.sqrt(2) * D.delta_split_sd / np.sqrt(D.n_reps)
psd = D.delta_pool_sd.fillna(D.delta_pool_sd_ub)
D["pool_sd_used"] = psd; D["pool_sd_is_upper_bound"] = D.delta_pool_sd.isna()
D["mdd_pool"] = Z * np.sqrt(2) * psd
D["resolvable_vs_zero_mc"] = D.delta_mean.abs() > 1.96 * D.delta_split_sd / np.sqrt(D.n_reps)
D["resolvable_vs_zero_pool"] = D.delta_mean.abs() > 1.96 * psd
r = P[P.protocol == "R0"][["gen", "proc", "n", "K", "n_reps", "coverage"]].rename(columns={"coverage": "r0_coverage"})
r["mdd_coverage_mc"] = Z * np.sqrt(2 * r.r0_coverage * (1 - r.r0_coverage) / r.n_reps)
D = D.merge(r[["gen", "proc", "n", "K", "r0_coverage", "mdd_coverage_mc"]], on=["gen", "proc", "n", "K"], how="left")
D.to_csv(out, index=False)
print(D.groupby(["gen", "proc"])[["mdd_mc", "mdd_pool", "mdd_coverage_mc"]].max().round(4))
