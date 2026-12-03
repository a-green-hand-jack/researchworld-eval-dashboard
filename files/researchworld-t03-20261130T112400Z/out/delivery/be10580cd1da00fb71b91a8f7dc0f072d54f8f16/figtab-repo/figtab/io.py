"""Reading `analysis`'s result files against the contract in SCHEMA.md.

Nothing is filled in: a missing file or column is an error that names it, and a cell that
was not run is an absent row (listed in `cells_not_run`), never a zero.
"""
import json
from pathlib import Path

import pandas as pd

SCHEMA = {
    "cell_summary": ["dataset", "d", "model", "tied_share", "arm", "budget_evals", "is_default_budget",
                     "enumerates_exactly", "k", "stratum", "measure", "threshold",
                     "n_instances", "n_non_tied", "pass_share", "ci_lo", "ci_hi"],
    "doubling_effect": ["dataset", "d", "model", "arm", "k", "measure", "stratum", "effect", "ci_lo", "ci_hi"],
    "variance_sources": ["dataset", "model", "budget", "source", "n_instances", "top1", "top1_lo", "top1_hi",
                            "jac3", "jac3_lo", "jac3_hi"],
    "variance_sources_bg_m": ["dataset", "model", "budget", "source", "n_instances", "top1", "top1_lo", "top1_hi",
                              "background_m"],
    "model_accuracy": ["dataset", "model", "cell", "acc", "auc"],
    "diagnostics_summary": ["dataset", "model", "conclusion", "level", "diagnostic", "split", "metric", "value", "ci_lo", "ci_hi"],
    "linear_validation": ["game", "arm", "n_samples", "n_coalitions", "top1_sim", "top1_pred", "jac3_sim", "jac3_pred"],
    "pilot_cost": ["ds", "model", "d", "arm", "s", "sec_run", "coal"],
    "instance_agreement": ["dataset", "d", "model", "model_seed", "arm", "n_coalitions", "budget_evals",
                           "is_default_budget", "k", "instance", "top1_agree", "jaccard_k",
                           "gap_over_S", "tied_t005", "ref_kind"],
    "adaptive_curve": ["dataset", "model", "policy", "mean_evals", "reproducibility", "fixed_same_cost"],
    "verdict_table": ["dataset", "d", "model", "role", "arm", "conclusion", "budget_label",
                      "pass_share", "ci_lo", "ci_hi", "all_share", "tied_share", "verdict"],
    "noise_bias": ["dataset", "d", "model", "arm", "budget_label", "is_default_budget", "enumerates_exactly",
                   "noise", "noise_lo", "noise_hi", "bias", "bias_lo", "bias_hi"],
    "noise_bias_strict": ["dataset", "d", "model", "arm", "budget_label", "is_default_budget", "enumerates_exactly", "R",
                          "n_non_tied", "noise_unanimous", "noise_lo", "noise_hi", "bias_unanimous", "bias_unanimous_lo",
                          "bias_unanimous_hi"],
    "r10_cell_tests": ["dataset", "model", "arm", "budget_label", "conclusion", "R_native"],
    "cell_tests": ["dataset", "d", "model", "arm", "n_coalitions", "budget_evals", "budget_label", "is_default_budget",
                   "enumerates_exactly", "conclusion", "pass_share", "ci_lo", "ci_hi", "n_non_tied", "all_share",
                   "n_instances", "tied_share", "test"],
    "tied_stratum": ["dataset", "d", "model", "arm", "n_coalitions", "is_default_budget", "enumerates_exactly",
                     "conclusion", "stratum", "n_instances", "pass_share", "ci_lo", "ci_hi"],
    "lib_2d": ["dataset", "d", "model", "arm", "budget_mult", "coalitions_per_run", "n_instances", "n_runs",
               "median_rel_l2", "nonfinite", "maxphi_gt_10x", "maxphi_gt_10x_lo", "maxphi_gt_10x_hi",
               "top1_equals_exact", "top1_equals_exact_lo", "top1_equals_exact_hi"],
    "singular_runs": ["dataset", "model", "d", "arm", "n_coalitions", "n_runs", "singular_runs", "singular_share"],
    "cells_not_run": ["dataset", "model", "arm", "reason"],
}


# analysis's names -> the short names the generators use (display only; no value changes)
ARM_CODE = {"A_kernel": "A_K", "A_perm": "A_P", "A_default_kernel": "A_K", "A_default_permutation": "A_P", "B_paired_l1off": "B",
            "D_permutation_antithetic": "D", "E_mc_plain": "E"}
DATASET_NAME = {"german": "German", "pima": "Pima", "gmsc": "GMSC", "acsincome": "ACSIncome",
                "acspubcov": "ACSPublicCoverage"}
STRATUM_CODE = {"non_tied_t005": "non_tied@0.05", "non_tied_t001": "non_tied@0.01",
                "non_tied_t002": "non_tied@0.02", "non_tied_t010": "non_tied@0.10"}


def _normalise(name, df, d):
    """Map analysis's published columns onto the generators' names. Only renames and derived
    columns that are exact functions of delivered columns; nothing is filled in."""
    df = df.copy()
    if "arm" in df:
        df["arm"] = df["arm"].replace(ARM_CODE)
    if "dataset" in df:
        df["dataset"] = df["dataset"].replace(DATASET_NAME)
    if name == "cell_summary":
        df = df.rename(columns={"pass_lo": "ci_lo", "pass_hi": "ci_hi"})
        df["stratum"] = df["stratum"].replace(STRATUM_CODE)
        if "d" not in df:  # d is a property of the dataset: read it from instance_agreement
            ia = _read(d, "instance_agreement", columns=["dataset", "d"]).drop_duplicates()
            ia["dataset"] = ia["dataset"].replace(DATASET_NAME)
            df = df.merge(ia, on="dataset", how="left")
        if "tied_share" not in df:  # share of the explained instances tied at tau = .05 (same rows)
            df["tied_share"] = 1.0 - df["n_non_tied"] / df["n_instances"]
        if df["model_seed"].nunique() > 1:
            raise ValueError("cell_summary has several model_seed values: the figure rule for "
                             "combining retrain seeds is not agreed yet")
    return df


def _read(d, name, columns=None):
    for ext, rd in ((".parquet", pd.read_parquet), (".csv", pd.read_csv)):
        p = Path(d) / (name + ext)
        if p.exists():
            return rd(p, columns=columns) if ext == ".parquet" else rd(p, usecols=columns)
    raise FileNotFoundError(f"{name}.parquet/.csv not found in {d}")


def load(results_dir, name):
    d = Path(results_dir)
    for ext, rd in ((".parquet", pd.read_parquet), (".csv", pd.read_csv)):
        p = d / (name + ext)
        if p.exists():
            df = _normalise(name, rd(p), d)
            missing = [c for c in SCHEMA.get(name, []) if c not in df.columns]
            if missing:
                raise ValueError(f"{p}: columns missing from the contract: {missing}")
            return df, p
    raise FileNotFoundError(f"{name}.parquet/.csv not found in {d}")


def load_meta(results_dir):
    p = Path(results_dir) / "meta.json"
    return json.loads(p.read_text()) if p.exists() else {}


def tex_label(s):
    """Budget labels as analysis names them ('4x default', '500 (A_P stand-in)') made safe for LaTeX."""
    return str(s).replace("4x", r"4$\times$").replace("_", r"\_")
