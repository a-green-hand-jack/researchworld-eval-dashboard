"""Tables for the paper and the figures: writes results/tables/*.csv from the sweep, B*, robustness and
calibration outputs. Point estimates are medians over targets; intervals are 95% percentile bootstraps
over targets (2,000 resamples, seed 20261129). Targets are not clustered by family here; this is stated in
the paper as a limit (the cluster bootstrap by incumbent and family is not run yet). Plurality rows come from
the plurality sweep and B* outputs; the robustness tables (T4) cover every rule of the robustness designs, with
the full-board reference taken from the same sweep files (plurality from its own sweep).
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "tables")
SEED = 20261129
B_RESAMPLES = 2000


def ci(x, stat=np.median):
    """95% percentile bootstrap of a statistic over targets: the median by default, the mean for shares.
    Each call draws from its own seeded generator, so one row's interval does not depend on other rows."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(x), size=(B_RESAMPLES, len(x)))
    est = stat(x[idx], axis=1)
    return float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))


def read_sweeps(path, extra=None):
    """A sweep CSV, with the plurality sweep appended when given (plurality is solved by its own script)."""
    df = pd.read_csv(path, dtype={"u": str})
    if extra is not None:
        df = pd.concat([df, pd.read_csv(extra, dtype={"u": str})], ignore_index=True)
    return df


def per_rule_table(board, path, m, extra=None):
    df = read_sweeps(path, extra)
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["breadth"] = pd.to_numeric(df["breadth"], errors="coerce")
    rows = []
    for (u, rule), sub in df.groupby(["u", "rule"], sort=False):
        feas = sub[sub["feasible"] == 1]
        lo, hi = ci(feas["cost"])
        blo, bhi = ci(feas["breadth"])
        rows.append({"board": board, "rule": rule, "u": u, "targets": len(sub), "feasible": len(feas),
                     "cost_median": feas["cost"].median(), "cost_median_ci_lo": lo, "cost_median_ci_hi": hi,
                     "breadth_median": feas["breadth"].median(), "breadth_median_ci_lo": blo,
                     "breadth_median_ci_hi": bhi, "breadth_frac_median": feas["breadth"].median() / m,
                     "verified_all": bool((feas["verified"] == 1).all()) if len(feas) else True})
    return pd.DataFrame(rows)


def bstar_table(board, path, m, extra=None):
    df = pd.read_csv(path)
    if extra is not None:
        df = pd.concat([df, pd.read_csv(extra)], ignore_index=True)
    rows = []
    for rule, sub in df.groupby("rule", sort=False):
        b = pd.to_numeric(sub["bstar"], errors="coerce")
        lo, hi = ci(b)
        rows.append({"board": board, "rule": rule, "targets": len(sub), "bstar_finite": int(b.notna().sum()),
                     "bstar_median": b.median(), "bstar_median_ci_lo": lo, "bstar_median_ci_hi": hi,
                     "bstar_q25": b.quantile(0.25), "bstar_q75": b.quantile(0.75),
                     "cost_at_bstar_median": pd.to_numeric(sub["cost_at_bstar"], errors="coerce").median(),
                     "breadth_at_bstar_median": pd.to_numeric(sub["breadth_at_bstar"], errors="coerce").median(),
                     "breadth_frac_at_bstar_median": pd.to_numeric(sub["breadth_at_bstar"], errors="coerce").median() / m})
    return pd.DataFrame(rows)


def paired_table(board, path, u_list, extra=None):
    df = read_sweeps(path, extra)
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    rows = []
    rules = list(dict.fromkeys(df["rule"]))
    for u in u_list:
        sub = df[df["u"] == u].pivot(index="target", columns="rule", values="cost")
        for a in rules:
            for b in rules:
                if a >= b:
                    continue
                both = sub[[a, b]].dropna()
                if len(both) == 0:
                    continue
                fa = (both[a] < both[b]).astype(float)
                lr = np.log(both[a].clip(lower=1e-12) / both[b].clip(lower=1e-12))
                lo, hi = ci(fa, stat=np.mean)
                rows.append({"board": board, "u": u, "A": a, "B": b, "n_both": len(both),
                             "frac_A_cheaper": float(fa.mean()), "frac_A_cheaper_ci_lo": lo,
                             "frac_A_cheaper_ci_hi": hi, "median_log_ratio": float(lr.median())})
    return pd.DataFrame(rows)


def robust_table(name, path, baseline_sweep, targets_top, extra=None):
    df = pd.read_csv(path, dtype={"u": str})
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["breadth"] = pd.to_numeric(df["breadth"], errors="coerce")
    base = read_sweeps(baseline_sweep, extra)
    base["cost"] = pd.to_numeric(base["cost"], errors="coerce")
    base = base[base["target"].isin(targets_top)]
    rows = []
    for (m_label, rule, u), sub in df.groupby(["m", "rule", "u"], sort=False):
        feas = sub[sub["feasible"] == 1]
        ref = base[(base["rule"] == rule) & (base["u"] == u)]
        rows.append({"design": name, "m": m_label, "rule": rule, "u": u, "draws_targets": len(sub),
                     "feasible_share": sub["feasible"].mean(),
                     "feasible_share_fullboard_same_targets": ref["feasible"].mean(),
                     "cost_median": feas["cost"].median(), "breadth_median": feas["breadth"].median()})
    return pd.DataFrame(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    helm_m = 57
    ollb_m = 6
    plur_helm = os.path.join(RES, "helm_plurality_sweep.csv")
    plur_ollb = os.path.join(RES, "ollb_plurality_sweep.csv")
    t = pd.concat([per_rule_table("helm", os.path.join(RES, "helm_mmlu_sweep.csv"), helm_m, plur_helm),
                   per_rule_table("ollb_main_top30", os.path.join(RES, "ollb_m6_sweep.csv"), ollb_m, plur_ollb)])
    t.to_csv(os.path.join(OUT, "T1_per_rule_per_ceiling.csv"), index=False)
    b = pd.concat([bstar_table("helm", os.path.join(RES, "helm_bstar.csv"), helm_m,
                               os.path.join(RES, "helm_bstar_plurality.csv")),
                   bstar_table("ollb_main_top30", os.path.join(RES, "ollb_bstar.csv"), ollb_m,
                               os.path.join(RES, "ollb_bstar_plurality.csv"))])
    b.to_csv(os.path.join(OUT, "T2_minimal_boost_bstar.csv"), index=False)
    p = pd.concat([paired_table("helm", os.path.join(RES, "helm_mmlu_sweep.csv"), ["none", "0.2", "0.1", "0.05"],
                                plur_helm),
                   paired_table("ollb_main_top30", os.path.join(RES, "ollb_m6_sweep.csv"), ["none", "20.0", "10.0", "5.0"],
                                plur_ollb)])
    p.to_csv(os.path.join(OUT, "T3_paired_rules.csv"), index=False)
    sweep = pd.read_csv(os.path.join(RES, "helm_mmlu_sweep.csv"))
    # The HELM sweep has no official_rank column; the mean rule's current_rank is the official macro rank.
    mean_rows = sweep[(sweep["rule"] == "mean") & (sweep["u"] == "none")].sort_values("current_rank")
    top30 = list(mean_rows["target"].head(30))
    top10_names = list(mean_rows["target"].head(10))
    helm_sweep = os.path.join(RES, "helm_mmlu_sweep.csv")
    r = pd.concat([
        robust_table("subsets", os.path.join(RES, "helm_robust_subsets.csv"), helm_sweep, top30, plur_helm),
        robust_table("loo", os.path.join(RES, "helm_robust_loo.csv"), helm_sweep, top10_names, plur_helm),
        robust_table("boot", os.path.join(RES, "helm_robust_boot.csv"), helm_sweep, top10_names, plur_helm),
    ])
    r.to_csv(os.path.join(OUT, "T4_robustness_helm.csv"), index=False)
    print("wrote tables to", OUT)


if __name__ == "__main__":
    main()
