"""Invariant checks on the delivered result tables (run after every summarize_*; fails loudly).
Checks: key columns unique (no duplicated rows); counts within their universes (datasets <= 9 benchmarks, predictors <= 60, cells in the
design files); repetitions per cell equal to the design; every pre-declared statistic present (file: column).  Absent files are reported
as MISSING, not skipped silently.  Usage: python3 scripts/check_invariants.py [--strict]   (strict: MISSING is a failure)"""
import sys, os
import numpy as np, pandas as pd

strict = "--strict" in sys.argv
fails, missing = [], []
BENCH = {"galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education", "plankton", "ballots"}


def load(f):
    p = f"results/{f}"
    if not os.path.exists(p):
        missing.append(f); return None
    return pd.read_csv(p)


def check(ok, msg):
    if not ok: fails.append(msg)


def unique(d, keys, f):
    check(not d.duplicated(keys).any(), f"{f}: duplicate rows on {keys} ({int(d.duplicated(keys).sum())})")
    check(not d.duplicated().any(), f"{f}: exact duplicate rows")


def has(d, cols, f):
    for c in cols: check(c in d.columns, f"{f}: statistic column '{c}' missing")


d = load("e1_gap.csv")
if d is not None:
    unique(d, ["scenario", "shape", "Vr_over_sigma2", "beta", "n", "N", "method"], "e1_gap.csv")
    has(d, ["diff_meas", "diff_pred", "diff_se", "R"], "e1_gap.csv"); check(d.R.isin([100000]).all(), "e1_gap.csv: R != 1e5 somewhere")
d = load("e1b_clip_summary.csv")
if d is not None:
    unique(d, ["scenario", "n", "N"], "e1b_clip_summary.csv"); check((d.R == 100000).all(), "e1b: R != 1e5")
    has(d, ["gap_meas_clip_oracle", "gap_pred", "gap_se", "gap_z", "width_ratio_free_over_shipped"], "e1b_clip_summary.csv")
d = load("e2_audit.csv")
if d is not None:
    unique(d, ["dataset", "learner"], "e2_audit.csv"); check(set(d.dataset) <= BENCH, "e2_audit.csv: dataset outside the 9 benchmarks")
    has(d, ["Vr_over_sigma2", "ci_lo", "ci_hi", "Ninf_width_ratio"], "e2_audit.csv")
    check((d.ci_lo <= d.Vr_over_sigma2 + 1e-12).all() and (d.Vr_over_sigma2 <= d.ci_hi + 1e-12).all(), "e2_audit.csv: estimate outside its interval")
d = load("e2_beta_clip.csv")
if d is not None:
    unique(d, ["dataset", "learner"], "e2_beta_clip.csv"); has(d, ["beta", "Vf_over_sigma2", "clip_part_headline", "n", "N"], "e2_beta_clip.csv")
    a = load("e2_audit.csv")
    if a is not None:
        m = a.merge(d, on=["dataset", "learner"], suffixes=("_a", "_b"))
        check(len(m) == len(d) == len(a) and np.allclose(m.Vr_over_sigma2_a, m.Vr_over_sigma2_b), "e2_beta_clip.csv: V_r/sigma^2 disagrees with e2_audit.csv")
c3 = load("e3_cells.csv")
d = load("e3_cell_summary.csv")
if d is not None:
    unique(d, ["dataset", "n", "N", "file", "method", "layer"], "e3_cell_summary.csv")
    check(set(d.dataset) <= BENCH, "e3_cell_summary.csv: dataset outside the 9 benchmarks")
    has(d, ["coverage", "cov_lo", "valid", "mean_width", "width_ratio_vs_ppipp", "ratio_ci99_lo", "ratio_ci99_hi", "width_ratio_vs_ppipp_free", "width_claim_ok", "tier"], "e3_cell_summary.csv")
    if c3 is not None:
        cells = set(zip(c3.dataset, c3.n, c3.N)); got = set(zip(d.dataset, d.n, d.N))
        check(got <= cells, f"e3_cell_summary.csv: cells not in the design: {sorted(got - cells)[:3]}")
        check(len(got) == len(cells), f"e3_cell_summary.csv: {len(got)} of {len(cells)} design cells present (partial)")
        Rmax = c3.groupby(["dataset", "n", "N"]).R.max()
        check(all(r <= Rmax[(a, b, c)] for a, b, c, r in zip(d.dataset, d.n, d.N, d.R)), "e3_cell_summary.csv: R above the design")
for f, exp in (("e4_spectrum.csv", None),):
    d = load(f)
    if d is not None:
        unique(d, ["name", "learner", "n", "N"], f); check(d.name.nunique() <= 60, f"{f}: more than 60 predictors"); check((d.R == 5000).all(), f"{f}: R != 5000")
        c4 = load("e4_cells.csv"); check(len(d.groupby(["name", "n", "N"])) == len(c4), f"{f}: {len(d.groupby(['name','n','N']))} cells of {len(c4)} designed")
        has(d, ["ratio_measured", "ci99_lo", "ci99_hi", "valid", "width_claim_ok", "ratio_predicted_oracle", "ratio_predicted_learned", "ratio_vs_free"], f)
d = load("e6_rules.csv")
if d is not None:
    unique(d, ["name", "n", "N", "rule", "fallback"], "e6_rules.csv"); check((d.R == 5000).all(), "e6_rules.csv: R != 5000")
d = load("e5_crossover.csv")
if d is not None:
    unique(d, ["a", "n", "r", "method"], "e5_crossover.csv"); check(len(d) == 3650, f"e5_crossover.csv: {len(d)} rows, design 3650")
    check((d.R >= 20000).all(), "e5_crossover.csv: R < 20000 somewhere")
d = load("e5_nstar.csv")
if d is not None:
    unique(d, ["estimator", "a", "d", "r"], "e5_nstar.csv"); check(len(d) == 160, f"e5_nstar.csv: {len(d)} rows, expected 160")
    has(d, ["nstar_measured", "ci_lo", "ci_hi", "censored", "nstar_formula", "primary", "status"], "e5_nstar.csv")
d = load("e3_cell_summary.csv")
if d is not None:
    st = d[d.method.isin(["stratppi", "stratppi_fixedw"])]
    check(set(st.method) == {"stratppi", "stratppi_fixedw"} and (st.R == 10000).all(), "e3_cell_summary.csv: stratppi rows (RC6) missing or R != 10000")
    check(st.groupby("method").size().eq(178).all(), "e3_cell_summary.csv: stratppi rows are not 89 cells x 2 layers")
d = load("e6b_rules.csv")
if d is not None:
    unique(d, ["name", "n", "N", "rule", "fallback"], "e6b_rules.csv"); check((d.R == 5000).all(), "e6b_rules.csv: R != 5000")
d = load("e6_decision_cells.csv")
if d is not None:
    unique(d, ["name", "n", "N", "rule"], "e6_decision_cells.csv")
d = load("e4_regular_cells.csv")
if d is not None:
    unique(d, ["name", "learner", "n", "N"], "e4_regular_cells.csv")
    check(d.regular.isin([0, 1]).all() and d.cost_pre.notna().all() and d.kurt_f.notna().all(), "e4_regular_cells.csv: criterion inputs missing")
d = load("e2_capacity.csv")
if d is not None:
    unique(d, ["dataset", "learner", "rung"], "e2_capacity.csv")
    has(d, ["Vr_over_sigma2", "ci_lo", "ci_hi", "foldseed1", "mse_affine", "mse_learner", "seconds"], "e2_capacity.csv")
    check(len(d) == 34, f"e2_capacity.csv: {len(d)} rows, design 5 datasets x 5 HGB + alphafold 3 RF + 3 MLP + gene_expression 3 RF = 34")
    check((d.ci_lo <= d.Vr_over_sigma2 + 1e-12).all() and (d.Vr_over_sigma2 <= d.ci_hi + 1e-12).all(), "e2_capacity.csv: estimate outside its interval")
    check(np.allclose(d.Vr_over_sigma2, d.mse_affine / d.mse_learner - 1), "e2_capacity.csv: V_r/sigma^2 != mse_affine/mse_learner - 1")
    check(d.groupby("dataset").learner.apply(lambda x: set(x) <= {"hgb"}).drop(["alphafold", "gene_expression"]).all() and set(d[d.dataset == "gene_expression"].learner) == {"hgb", "rf"}, "e2_capacity.csv: RF/MLP outside alphafold/gene_expression (v4-A, v4-C)")
d = load("e2_capacity_summary.csv")
if d is not None:
    unique(d, ["dataset", "learner"], "e2_capacity_summary.csv"); has(d, ["best_Vr", "max_ci_upper_all_rungs", "reading"], "e2_capacity_summary.csv")
d = load("e5_vs_e3_n0.csv")
if d is not None:
    unique(d, ["dataset", "estimator", "n", "N"], "e5_vs_e3_n0.csv")
    e3 = load("e3_cell_summary.csv")
    if e3 is not None:
        k = e3[(e3.layer == "z") & e3.method.isin(["pool_spline", "cross_spline"])]
        check(len(k[k.dataset.isin(set(d.dataset))]) == len(d), "e5_vs_e3_n0.csv: cells do not match the E3 spline cells of its datasets")
d = load("e5_vs_e3_n0_summary.csv")
if d is not None:
    unique(d, ["dataset"], "e5_vs_e3_n0_summary.csv"); has(d, ["q_eff", "rho_E2_spline3", "n0_pool_spline", "nstar_at_rho_range"], "e5_vs_e3_n0_summary.csv")
d = load("e5_nstar_wilson.csv")
if d is not None:
    n5 = load("e5_nstar.csv")
    if n5 is not None: check(int(d.iloc[0].total) == int((n5.primary == 1).sum()), "e5_nstar_wilson.csv: combination count differs from e5_nstar.csv")
    check((d.wilson95_lo <= d.confirmed / d.total + 1e-12).all(), "e5_nstar_wilson.csv: interval does not contain the estimate")
d = load("e8_summary.csv")
if d is not None:
    unique(d, ["n", "N", "method"], "e8_summary.csv"); check((d.R == 2000).all(), "e8_summary.csv: R != 2000")
for f in ("e1_gap.csv", "e2_audit.csv", "e3_cell_summary.csv", "e4_spectrum.csv", "e5_nstar.csv", "e6_rules.csv", "e8_summary.csv"): pass
print("MISSING:", missing or "none")
if fails:
    print("FAIL:"); [print(" -", m) for m in fails]; sys.exit(1)
print("invariants OK" + (" (some files missing)" if missing else ""))
sys.exit(1 if (strict and missing) else 0)
