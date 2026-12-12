"""Write the tidy CSVs that figtab-repo reads (schema: figtab-repo docs/data_contract.md) to results/figtab/.
Inputs: results/tables/*.csv (from analyze*.py), results/theory/*.csv, results/figtab/theory_*.csv (from theory_paper.py).
Board ids are the run ids (mteb_eng, mteb_wide, olb_mmlu57, olb_head6, olb_all62, olb2_head6).   python3 src/export_figtab.py
"""
import os
import numpy as np, pandas as pd

T, FT = "results/tables", "results/figtab"
os.makedirs(FT, exist_ok=True)
BOUND_SELS = {"oracle": "hindsight_oracle", "exh_hist": "exhaustive_best", "exh_test": "exhaustive_best_test", "floor": "floor_kN", "floor_same": "floor_same_targets"}


def rd(name):
    p = f"{T}/{name}"
    return pd.read_csv(p) if os.path.exists(p) else None


def rank_curve():
    cv, fit, nul = rd("structure_cv.csv"), rd("structure_fit.csv"), rd("structure_cvnull.csv")
    if cv is None:
        return
    d = cv.assign(cv_rmse_z=np.sqrt(cv.cv_mse), n_models=cv.n_rows, n_tasks=cv.N)
    if nul is not None:
        nl = nul.assign(null_lo=np.sqrt(nul.null_lo), null_hi=np.sqrt(nul.null_hi))
        d = d.merge(nl, on=["board", "rank"], how="left")
        d.loc[d["transform"] != "z", ["null_lo", "null_hi"]] = np.nan          # the permutation null is computed for the z transform only
    else:
        d["null_lo"] = d["null_hi"] = np.nan
    if fit is not None:
        d = d.merge(fit[["board", "r_eff", "r_cv", "r_parallel"]], on="board", how="left")
    d[["board", "transform", "rank", "cv_rmse_z", "null_lo", "null_hi", "r_eff", "r_cv", "r_parallel", "n_models", "n_tasks"]].to_csv(f"{FT}/rank_curve.csv", index=False)


def err_vs_k():
    sk, dec = rd("skill.csv"), rd("decision.csv")
    if sk is None:
        return
    sk = sk[sk.tag == "z"]
    main = sk[~sk.sel.isin(BOUND_SELS)]
    rows = []
    for _, r in main.iterrows():
        sel = "metadata" if r.sel == "none" else r.sel
        rows.append(dict(board=r.board, split=r.split, imputer=r.imp, selector=sel, k=r.k, metric="skill", mean=r.skill, ci_lo=r.lo, ci_hi=r.hi,
                         n_units=r.n_rows, n_families=r.n_fam))
        rows.append(dict(board=r.board, split=r.split, imputer=r.imp, selector=sel, k=r.k, metric="rmse_z", mean=r.rmse, ci_lo=r.rmse_lo,
                         ci_hi=r.rmse_hi, n_units=r.n_rows, n_families=r.n_fam))
        rows.append(dict(board=r.board, split=r.split, imputer=r.imp, selector=sel, k=r.k, metric="rmse_native", mean=r.rmse_nat, ci_lo=r.rmse_nat_lo,
                         ci_hi=r.rmse_nat_hi, n_units=r.n_rows, n_families=r.n_fam))
    if dec is not None:
        for _, r in dec[~dec.sel.isin(BOUND_SELS)].iterrows():
            for m, name in (("spearman", "spearman"), ("recall10", "top10_recall"), ("macro_skill", "macro_skill")):
                rows.append(dict(board=r.board, split=r.split, imputer=r.imp, selector=r.sel, k=r.k, metric=name, mean=r[m], ci_lo=r[m + "_lo"],
                                 ci_hi=r[m + "_hi"], n_units=r.n_rows, n_families=r.n_fam))
    pd.DataFrame(rows).to_csv(f"{FT}/err_vs_k.csv", index=False)
    bs = sk[sk.sel.isin(BOUND_SELS) & (sk.imp == "fa")]
    rows = []
    for _, r in bs.iterrows():
        for m, (a, lo, hi) in (("skill", ("skill", "lo", "hi")), ("rmse_z", ("rmse", "rmse_lo", "rmse_hi")), ("rmse_native", ("rmse_nat", "rmse_nat_lo", "rmse_nat_hi"))):
            rows.append(dict(board=r.board, split=r.split, bound=BOUND_SELS[r.sel], k=r.k, metric=m, mean=r[a], ci_lo=r[lo], ci_hi=r[hi],
                             n_units=r.n_rows, n_families=r.n_fam))
    pd.DataFrame(rows).to_csv(f"{FT}/bounds.csv", index=False)


HEAD = {  # canonical contrast -> (detailed name in contrasts.csv, a, b, text)
    "design_vs_random": ("C1_design_vs_random", "Aout|fa", "random|fa", "Aout design minus random subset, both with the factor-model imputer (skill difference; > 0 favours the design)"),
    "factor_vs_1factor": ("C2_fa_vs_fa1", "Aout|fa", "Aout|fa1", "factor model (CV rank) minus one-factor imputer, same Aout selection (skill difference)"),
    "best_vs_practitioner": ("C4_Aout_ens_vs_practitioner_BEST", None, None, "Aout selection with the ensemble imputer minus the practitioner subset with its best imputer (skill difference)"),
}


def contrasts():
    c = rd("contrasts.csv")
    if c is None:
        return
    c = c[c.tag == "z"]
    c.assign(a_minus_b="a minus b; skill difference").to_csv(f"{FT}/contrasts_all.csv", index=False)
    rows = []
    for name, (det, a, b, text) in HEAD.items():
        g = c[c.contrast == det] if name != "best_vs_practitioner" else c[c.contrast.str.startswith("C4_Aout_ens_vs_practitioner_BEST")]
        if a is not None:
            g = g[(g.a == a) & (g.b == b)]
        for _, r in g.iterrows():
            rows.append(dict(board=r.board, split=r.split, contrast=name, k=r.k, diff=r["diff"], ci_lo=r.lo, ci_hi=r.hi, n_units=r.n_rows,
                             n_families=r.n_fam, a=r.a, b=r.b, a_minus_b=text))
    pd.DataFrame(rows).to_csv(f"{FT}/contrasts.csv", index=False)


def protocol_gap():
    g = rd("protocol_gap.csv")
    if g is None:
        return
    d = pd.DataFrame(dict(board=g.board, method=g.sel + "|" + g.imp, k=g.k, split_a=g.split_a, split_b=g.split_b, diff=g.rmse_gap,
                          ci_lo=g.rmse_lo, ci_hi=g.rmse_hi, n_families=g.n_fam, n_units=g.n_rows, skill_diff=g.skill_gap,
                          skill_lo=g.lo, skill_hi=g.hi))
    d[d.split_a == "lomo"].to_csv(f"{FT}/protocol_gap.csv", index=False)                  # Fig 3: LOMO against LOFO / temporal
    d[d.split_a == "lofo"].to_csv(f"{FT}/protocol_gap_lofo_temporal.csv", index=False)     # LOFO against temporal (all boards)


def stopping():
    rows, cov = [], []
    for al in (10, 20, 30):
        s = rd(f"stopping_Aout_fa_a{al}.csv")
        if s is None:
            continue
        for _, r in s.iterrows():
            if al == 20:
                rows.append(dict(board=r.board, split=r.split, rule=r.rule, target_err=r.tau2, realised_err=r.err_over_tau2 * r.tau2 if pd.notna(r.get("err_over_tau2")) else np.nan,
                                 ci_lo=r.err_lo * r.tau2 if pd.notna(r.get("err_lo")) else np.nan, ci_hi=r.err_hi * r.tau2 if pd.notna(r.get("err_hi")) else np.nan,
                                 early_stop_rate=r.stop_rate, n_units=r.get("n_rows", np.nan), mean_k=r.mean_k, hindsight_k=r.hindsight_k))
            cov.append(dict(board=r.board, split=r.split, rule=r.rule, nominal=(1 - al / 100) if r.rule == "conformal" else np.nan, alpha=al / 100,
                            target_err=r.tau2, empirical=r.get("coverage", np.nan), ci_lo=r.get("cov_lo", np.nan), ci_hi=r.get("cov_hi", np.nan)))
    if rows:
        pd.DataFrame(rows).to_csv(f"{FT}/stopping.csv", index=False)
        pd.DataFrame(cov).to_csv(f"{FT}/coverage.csv", index=False)


def theory_real():
    s = rd("theory_real.csv")
    if s is not None:                                  # Fig 4d: the Aout design under LOFO; the other splits stay in theory_real_all.csv
        s.to_csv(f"{FT}/theory_real_all.csv", index=False)
        s[(s.sel == "Aout") & (s.split == "lofo")].to_csv(f"{FT}/theory_real.csv", index=False)


def shift_tables():
    """Brief rev. 3 tests (experiment-repo#7): copied as they are (columns are documented in SCHEMA.md and the producing scripts)"""
    for src, dst in [("needed_k.csv", "needed_k.csv"), ("two_scale.csv", "two_scale.csv"), ("two_scale_across.csv", "two_scale_across.csv"),
                     ("rho_rank.csv", "rho_rank.csv"), ("selection_cost.csv", "selection_cost.csv"),
                     ("stopping_shift_summary.csv", "stopping_shift_summary.csv"),
                     ("partition.csv", "partition.csv"), ("commoncells.csv", "commoncells.csv"),      # experiment-repo#11 finding 1
                     ("target_confound.csv", "target_confound.csv"), ("window_confirmation.csv", "window_confirmation.csv"),   # findings 1, 4
                     ("greedy_raw_contrast.csv", "greedy_raw_contrast.csv"), ("greedy_raw_tabC.csv", "greedy_raw_tabC.csv"),     # experiment-repo#13, #14
                     ("greedy_raw_vs_completed.csv", "greedy_raw_vs_completed.csv"), ("practitioner_order.csv", "practitioner_order.csv"), ("pairwise_overlap.csv", "pairwise_overlap.csv")]:
        s = rd(src)
        if s is not None:
            s.to_csv(f"{FT}/{dst}", index=False)
    p = "results/theory/P5_rho_synthetic.csv"
    if os.path.exists(p):
        pd.read_csv(p).to_csv(f"{FT}/rho_synthetic.csv", index=False)


if __name__ == "__main__":
    rank_curve(); err_vs_k(); contrasts(); protocol_gap(); stopping(); theory_real(); shift_tables()
    print(sorted(os.listdir(FT)))
