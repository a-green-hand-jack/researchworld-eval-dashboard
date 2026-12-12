"""Assemble the result files that `figtab-repo` / `paper-repo` read (data contract in figtab-repo/docs/data_contract.md, amended in
experiment-repo#2) from the raw estimate tables and the analysis outputs.

usage: python -m bp.build_release RAW CELLS TABLES OUT

Files (OUT/): data_inventory.csv, per_draw_predictions/<benchmark>.parquet (n in 50,100), cell_metrics.parquet,
bootstrap_summary.csv, rho2_table.csv, rho2_by_cell.csv, diagnostic_folds.csv, pairwise_ranking.csv, pairwise_by_gap.csv, rank_metrics.csv,
ablation_grid.csv, coverage.csv, bias_variance.csv, margin_curve.csv, ceiling.csv. Each CSV is preceded by `#` header lines (see `write_csv`).
"""
import sys, os, glob, subprocess
import numpy as np
import pandas as pd
from . import data
from .cells import intervals
from .analyze_primary import NICE
from .run import seed_of

COVARIATE = {
    "rand_mean": "none", "ppi_s": "all-source solve rate (uncalibrated)", "reg_s": "all-source solve rate", "reg_sf": "solve rate + frontier solve rate (strongest 20% of sources)",
    "reg_pca5": "5 principal components of the source matrix", "post_s": "all-source solve rate", "post_iso_s": "all-source solve rate",
    "pre_s": "all-source solve rate", "pre_iso_s": "all-source solve rate", "pre_sf": "frontier solve rate (strongest 20% of sources)",
    "pre_iso_sf": "frontier solve rate (strongest 20% of sources)", "anchor": "source response vectors (k-means anchors)",
    "irt_rand": "source-fitted 2PL IRT", "irt_aipw": "source-fitted 2PL IRT", "tiny": "source response vectors + source-fitted 2PL IRT",
}


def regime_cols(fold):
    """(regime, k_pct, block, control) for a fold name."""
    if fold.startswith("r0_"): return "R0", np.nan, np.nan, ""
    if fold.startswith("r1_"): return "R1", float(fold[3:]), np.nan, ""
    if fold.startswith("r2_"): return "R2", 10.0, int(fold[3:]), ""
    if fold.startswith("r3_"): return "R3", np.nan, np.nan, ""
    if fold == "thin_top": return "control", 10.0, np.nan, "thin_top"
    if fold.startswith("thin_rand"): return "control", np.nan, np.nan, "thin_rand"
    raise ValueError(fold)


def code_commit():
    try:
        return subprocess.check_output(["git", "-C", os.path.dirname(__file__), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def write_csv(df, path, header):
    with open(path, "w") as f:
        for line in header.strip().splitlines():
            f.write("# " + line + "\n")
        f.write("# code commit: " + code_commit() + "\n")
        df.to_csv(f, index=False)


def label_folds(df):
    rc = {f: regime_cols(f) for f in df.fold.unique()}
    for i, k in enumerate(("regime", "k_pct", "rank_block", "control")):
        df[k] = df.fold.map(lambda f: rc[f][i])
    return df


def main(raw, cells_dir, tables, out):
    os.makedirs(f"{out}/per_draw_predictions", exist_ok=True)
    # --- inventory -------------------------------------------------------------------------
    folds = pd.read_parquet(f"{cells_dir}/folds.parquet")
    folds = label_folds(folds)
    inv = []
    for b in data.OPENLLM:
        Y, names, fam = data.load(b)
        r = dict(benchmark=b, n_items=Y.shape[1], n_models=Y.shape[0], n_families=len(set(fam)), mean_accuracy=float(Y.mean() * 100),
                 n_models_below_5pct=int((Y.mean(1) < .05).sum()), n_models_above_95pct=int((Y.mean(1) > .95).sum()))
        f = folds[folds.bench == b]
        for key, g in f.groupby(["regime", "k_pct", "control"], dropna=False):
            lab = "_".join(str(x) for x in key if str(x) not in ("", "nan"))
            r[f"sources_{lab}"] = float(g.n_sources.mean()); r[f"test_{lab}"] = float(g.n_test.mean())
        inv.append(r)
    write_csv(pd.DataFrame(inv), f"{out}/data_inventory.csv",
              "Open LLM Leaderboard v2 score matrices (socialfoundations/benchmark-prediction data files, commit 55faff4), models de-duplicated by name.\n"
              "sources_*/test_*: mean number of source / test models per fold of that regime (k_pct in the key).")
    # --- per-draw predictions (n in 50,100) -----------------------------------------------------
    for b in data.OPENLLM:
        files = [p for p in (f"{raw}/{b}.parquet", f"{raw}/{b}_a.parquet", f"{raw}/{b}_b.parquet", f"{raw}/thin_{b}.parquet", f"{raw}/thin_{b}_a.parquet", f"{raw}/thin_{b}_b.parquet") if os.path.exists(p)]
        parts = []
        for p in files:
            d = pd.read_parquet(p)
            mp = p.replace(".parquet", "_models.parquet")
            meta = pd.read_parquet(mp) if os.path.exists(mp) else None
            if meta is None:
                Y, names, fam = data.load(b); meta = pd.DataFrame({"model": np.arange(len(names)), "name": names, "family": fam, "N": Y.shape[1]})
            N = int(meta.N.iloc[0])
            d = d[d.n.isin([50, 100])].reset_index(drop=True)
            iv, use_w = intervals(d, N)
            e = pd.DataFrame({"benchmark": b, "fold": d.fold.astype("category"), "n": d.n.astype("int16"),
                              "method": d.method.map(NICE).astype("category"), "method_id": d.method.astype("category"),
                              "test_model": d.model.astype("int32"), "draw": d.draw.astype("int16"),
                              "pred_score": (d.est * 100).astype("float32"), "true_score": (d.truth * 100).astype("float32"),
                              "ci_lo90": (iv["90"][0] * 100).astype("float32"), "ci_hi90": (iv["90"][1] * 100).astype("float32"),
                              "ci_lo95": (iv["95"][0] * 100).astype("float32"), "ci_hi95": (iv["95"][1] * 100).astype("float32"),
                              "interval_type": np.where(use_w, "Wilson (fpc)", "estimate +/- z*SE").astype("U20")})
            e["interval_type"] = e.interval_type.astype("category")
            e = e.merge(meta[["model", "name", "family"]].rename(columns={"model": "test_model", "name": "test_model_name"}), on="test_model", how="left")
            parts.append(e)
        e = pd.concat(parts)
        e["method_covariate"] = e.method_id.astype(str).map(COVARIATE).astype("category")
        e = label_folds(e)
        e["seed"] = e.fold.astype(str).map(lambda f: seed_of(b, f)).astype("int64")
        e.to_parquet(f"{out}/per_draw_predictions/{b}.parquet", compression="zstd", index=False)
        print("per-draw", b, len(e), flush=True)
    # --- cell metrics (per fold x test model x n x method, over the 100 draws) --------------------------
    c = pd.read_parquet(f"{cells_dir}/cells.parquet")
    c = label_folds(c)
    c["method_name"] = c.method.map(NICE)
    c["method_covariate"] = c.method.map(COVARIATE)
    for k in ("mae", "bias"):
        c[k + "_pts"] = c[k] * 100
    c["var_pts2"] = c["var"] * 1e4
    c["truth_pts"] = c.truth * 100
    c["degenerate"] = (c.truth < .05) | (c.truth > .95)
    fi = pd.read_parquet(f"{cells_dir}/folds.parquet")[["bench", "fold", "src_max_acc", "n_sources"]]
    c = c.merge(fi, on=["bench", "fold"], how="left")
    c["margin_pts"] = (c.truth - c.src_max_acc) * 100
    c = c.drop(columns=["truth", "mae", "bias", "var", "mse"]).rename(columns={"bench": "benchmark", "model": "test_model", "acc": "model_accuracy"})
    c.to_parquet(f"{out}/cell_metrics.parquet", index=False)
    # --- bootstrap summary ----------------------------------------------------------------------
    pv = pd.read_csv(f"{tables}/paired_vs_random.csv")
    pv["method_id"] = pv.method
    pv = pv.assign(method=pv.method.map(NICE), method_covariate=pv.method_id.map(COVARIATE))
    pv["benchmark"] = pv.bench.replace({"ALL (equal weight)": "pooled (equal weight per benchmark)"})
    pv = pv.rename(columns={"mae_lo": "mae_ci_lo", "mae_hi": "mae_ci_hi", "ratio": "ratio_to_random", "ratio_lo": "ratio_ci_lo", "ratio_hi": "ratio_ci_hi",
                            "diff": "diff_to_random", "diff_lo": "diff_ci_lo", "diff_hi": "diff_ci_hi", "n_models": "n_test_models", "subset": "models_subset"})
    # decision rule of PREREG (amendment 3): relevant gain iff the 95% CI of the ratio r is wholly below 0.95; no gain of 5% or more iff wholly above 0.95; else not resolved
    pv["verdict_margin_0.95"] = np.where(pv.ratio_ci_hi < 0.95, "relevant gain", np.where(pv.ratio_ci_lo > 0.95, "no gain of 5% or more", "not resolved"))
    pv.loc[pv.method_id == "rand_mean", "verdict_margin_0.95"] = "reference (the ratio is 1 by definition)"
    pv["deployable"] = True
    pv["ratio_se"] = (pv.ratio_ci_hi - pv.ratio_ci_lo) / (2 * 1.96)
    pv["min_detectable_r_50pct_power"] = 0.95 - 1.96 * pv.ratio_se
    pv["min_detectable_r_80pct_power"] = 0.95 - (1.96 + 0.8416) * pv.ratio_se
    pv.loc[pv.method_id == "rand_mean", ["ratio_se", "min_detectable_r_50pct_power", "min_detectable_r_80pct_power"]] = np.nan
    pv = add_ceiling(pv, tables)
    pv = pv[["benchmark", "models_subset", "regime", "n", "method", "method_id", "method_covariate", "mae", "mae_ci_lo", "mae_ci_hi", "ratio_to_random", "ratio_ci_lo", "ratio_ci_hi",
             "diff_to_random", "diff_ci_lo", "diff_ci_hi", "n_test_models", "n_orgs", "n_boot",
             "n_eff_over_n", "n_eff_over_n_lo", "n_eff_over_n_hi", "items_saved_frac", "items_saved_frac_lo", "items_saved_frac_hi", "deployable",
             "verdict_margin_0.95", "ratio_se", "min_detectable_r_50pct_power", "min_detectable_r_80pct_power"]]
    hdr = ("MAE (score points), ratio to the random-sample-mean MAE and paired difference (method - random mean, points), per benchmark and pooled with equal weight per benchmark.\n"
           "CI: 95% percentile interval of a nested bootstrap, B=2000: organisations of the test models resampled once per replicate (the same resample for every benchmark and regime) and the 100 subset-draw indices\n"
           "resampled once per replicate (the same for every model, method, fold). The draws are common random numbers, so their Monte-Carlo error does not average out over models and is included.\n"
           "regime = hold-out of whole models, sources = all other models (PREREG.md). Draws: 100 common subsets per (fold, model, n); MAE is the mean over models and draws.\n"
           "verdict_margin_0.95: relevant gain iff the 95% CI of the ratio is wholly below 0.95; no gain of 5% or more iff wholly above 0.95; otherwise not resolved. ratio_se = CI width / 3.92;\n"
           "min_detectable_r_*: the true ratio r below which the CI (width as observed) would lie wholly below 0.95 with 50% / 80% probability (0.95 - 1.96 SE; 0.95 - 2.80 SE), per row.\n"
           "models_subset: test models with true accuracy in [5%, 95%] ('non-degenerate', the headline of PREREG), outside it ('degenerate'), or all.")
    write_csv(pv[pv.models_subset == "non-degenerate"], f"{out}/bootstrap_summary.csv", "Headline subset: test models with true accuracy in [5%, 95%] (models_subset = non-degenerate); the file with all three subsets is bootstrap_summary_by_subset.csv.\n" + hdr)
    write_csv(pv, f"{out}/bootstrap_summary_by_subset.csv", hdr)
    rest(raw, cells_dir, tables, out, c)
    nested_extras(tables, out)
    print("done", flush=True)


def add_ceiling(pv, tables):
    """Rows of the K9 reference 'best fixed item subset' (non-deployable, deployable=False) in the layout of bootstrap_summary. Its CI is organisation-only (the
    ceiling has one deterministic error per test model, no subset draws); selected on one half of the fold's test models and evaluated on the other half."""
    f = f"{tables}/k9_ceiling_fixed_subset.csv"
    if not os.path.exists(f):
        return pv
    k = pd.read_csv(f)
    k = k[k.subset != "degenerate"]
    r = pd.DataFrame(dict(benchmark=k.bench.replace({"pooled": "pooled (equal weight per benchmark)"}), models_subset=k.subset, regime=k.regime, n=k.n,
                          method="Best fixed item subset (oracle, non-deployable)", method_id="ceiling_fixed_subset", method_covariate="none (labels of the test models)",
                          mae=k.mae, mae_ci_lo=k.mae_lo, mae_ci_hi=k.mae_hi, ratio_to_random=k.ratio, ratio_ci_lo=k.ratio_lo, ratio_ci_hi=k.ratio_hi,
                          diff_to_random=k.mae - k.rand_mae, diff_ci_lo=np.nan, diff_ci_hi=np.nan, n_test_models=k.models, n_orgs=k.n_orgs, n_boot=2000,
                          deployable=False))
    r["verdict_margin_0.95"] = "not applicable (non-deployable reference; CI organisation-only)"
    return pd.concat([pv, r], ignore_index=True)


def by_subset(df, name, col, header):
    """Headline file (non-degenerate test models) and `<name>_by_subset.csv` with all three subsets."""
    write_csv(df[df[col] == "non-degenerate"], f"{out_dir[0]}/{name}.csv", "Headline subset: test models with true accuracy in [5%, 95%]; all subsets in " + name + "_by_subset.csv. " + header)
    write_csv(df, f"{out_dir[0]}/{name}_by_subset.csv", header)


out_dir = [None]


def nested_extras(tables, out):
    """Contrasts between regimes, coverage and signed bias with the nested bootstrap (analyze_nested.py)."""
    out_dir[0] = out
    have = lambda f: os.path.exists(f"{tables}/{f}")
    note = "CI: nested bootstrap (organisations x subset-draw indices), B=2000, 95% percentile; see bootstrap_summary.csv."
    if have("contrasts.csv"):
        x = pd.read_csv(f"{tables}/contrasts.csv")
        x = x.rename(columns={"subset": "models_subset"})
        x.insert(x.columns.get_loc("method") + 1, "method_name", x.method.map(NICE))
        x = x.rename(columns={"bench": "benchmark", "group_a": "regime_a", "group_b": "regime_b", "lo": "ci_lo", "hi": "ci_hi"})
        x["benchmark"] = x.benchmark.replace({"ALL (equal weight)": "pooled (equal weight per benchmark)"})
        by_subset(x, "regime_contrasts", "models_subset",
                  "diff_of_ratios = (MAE of the method / MAE of the random sample mean) in regime_a minus the same ratio in regime_b, per benchmark and pooled (equal weight per benchmark).\n"
                  "Negative: the method's relative gain is larger in regime_a. " + note)
    if have("family_contrasts.csv"):
        x = pd.read_csv(f"{tables}/family_contrasts.csv").rename(columns={"subset": "models_subset", "bench": "benchmark", "lo": "ci_lo", "hi": "ci_hi", "regime_b": "regime_b"})
        x["benchmark"] = x.benchmark.replace({"ALL (equal weight)": "pooled (equal weight per benchmark)"})
        x["regime_b"] = x.regime_b.fillna("")
        by_subset(x, "family_contrasts", "models_subset",
                  "Estimator families fixed by what the estimator does (Outline 2b): corrected = ppi_s, reg_s, reg_sf, reg_pca5, post_s, pre_s, pre_sf, irt_aipw; prediction-only = anchor, irt_rand, tiny\n"
                  "(the isotonic variants duplicate their unsmoothed designs and are left out). quantity: r_* = mean over the family's members of (method MAE / random-mean MAE); delta_family = prediction-only minus corrected;\n"
                  "delta_matched_IRT = irt_rand minus irt_aipw (same IRT predictor without / with the unbiased correction). Rows with regime_b non-empty: the quantity in regime minus the same quantity in regime_b. " + note)
    if have("k5_coverage.csv") and have("k5_coverage_width.csv"):
        cv = pd.read_csv(f"{tables}/k5_coverage.csv")
        w = pd.read_csv(f"{tables}/k5_coverage_width.csv")[["regime", "n", "method", "width95", "width95_lo", "width95_hi"]].assign(subset="all")
        cv = cv.merge(w, on=["subset", "regime", "n", "method"], how="left")
        cv.insert(cv.columns.get_loc("method") + 1, "method_name", cv.method.map(NICE))
        cv = cv.rename(columns={"subset": "models_subset"})
        by_subset(cv, "coverage", "models_subset",
                  "Empirical coverage of the nominal 95% and 90% intervals over (test models x 100 draws), pooled with equal weight per benchmark; interval = Wilson with finite-population correction\n"
                  "(rand_mean, anchor, irt_rand, tiny) or estimate +/- z*SE (the other methods). width95 = mean full width in score points (given for subset 'all' only; organisation-only CI). " + note)
    if have("k3_signed_bias.csv"):
        bs = pd.read_csv(f"{tables}/k3_signed_bias.csv")
        bs.insert(bs.columns.get_loc("method") + 1, "method_name", bs.method.map(NICE))
        bs = bs.rename(columns={"subset": "models_subset"})
        by_subset(bs, "signed_bias", "models_subset", "Mean signed error (estimate - truth, score points) over test models and draws, equal weight per benchmark. " + note)


def rest(raw, cells_dir, tables, out, c):
    """Tables that come from the account / pairs / ablation analyses (each skipped if its input does not exist yet)."""
    have = lambda f: os.path.exists(f"{tables}/{f}")
    if have("k1_units.parquet"):
        u = pd.read_parquet(f"{tables}/k1_units.parquet")
        u = label_folds(u)
        u["method_name"] = u.method.map(NICE)
        # leave-one-benchmark-out log-log recalibration of the predicted ratio (fit on the other benchmarks, per estimator)
        u["pred_ratio_lobo"] = np.nan
        for m in u.method.unique():
            for b in u.bench.unique():
                tr = u[(u.method == m) & (u.bench != b)]
                x, y = np.log(tr.pred_ratio), np.log(tr.real_ratio)
                ok = np.isfinite(x) & np.isfinite(y)
                bb, aa = np.polyfit(x[ok], y[ok], 1)
                msk = (u.method == m) & (u.bench == b)
                u.loc[msk, "pred_ratio_lobo"] = np.exp(aa + bb * np.log(u.loc[msk, "pred_ratio"]))
        bias = c[["benchmark", "fold", "test_model", "n", "method", "bias_pts", "margin_pts"]].rename(columns={"benchmark": "bench", "test_model": "model"})
        u = u.merge(bias, on=["bench", "fold", "model", "n", "method"], how="left")
        u["degenerate"] = (u.truth < .05) | (u.truth > .95)
        u["truth_pts"] = u.truth * 100
        u["fold_group"] = u.fold.str.replace(r"_\d+$", "", regex=True).where(~u.fold.str.startswith(("r1_", "r2_", "thin_top")), u.fold)
        if have("k2_folds.csv"):
            k2 = pd.read_csv(f"{tables}/k2_folds.csv")
            keep = ["bench", "fold"] + [x for x in k2.columns if x.startswith("pseudo_")]
            ren = {"reg_s": "pseudo_top_s", "reg_sf": "pseudo_top_sf", "reg_pca5": "pseudo_top_pca5"}
            u = u.merge(k2[keep], on=["bench", "fold"], how="left")
            u["rho2_pseudo_top"] = [r[ren[m]] for m, r in zip(u.method, u.to_dict("records"))]
            u["rho2_pseudo_random"] = [r[ren[m].replace("top", "rand")] for m, r in zip(u.method, u.to_dict("records"))]
            u = u.drop(columns=[k for k in u.columns if k.startswith("pseudo_")])
        u = u.rename(columns={"bench": "benchmark", "model": "test_model", "real_ratio": "error_ratio_realised", "pred_ratio": "error_ratio_predicted",
                              "pred_ratio_lobo": "error_ratio_predicted_lobo_recalibrated"}).drop(columns=["lg_err"])
        u["fit_fold"] = u.benchmark  # the benchmark held out when the recalibration was fitted
        write_csv(u, f"{out}/rho2_table.csv",
                  "One row per (benchmark, fold, test model, regression estimator, n >= 25). rho2 = squared correlation between the test model's item outcomes and the OLS-calibrated\n"
                  "source features (all N items). error_ratio_predicted = sqrt((1-rho2) n/(n-p-1)) (p = slope parameters), fixed before fitting; error_ratio_realised = MAE / random-mean MAE\n"
                  "over the 100 draws. *_lobo_recalibrated: log-log line fitted on the other benchmarks (leave-one-benchmark-out, 7 folds), fit_fold = held-out benchmark.\n"
                  "rho2_pseudo_*: source-only diagnostic of the fold (strongest 10% of sources as pseudo-test, or a random 10% as control), mean rho2 over pseudo-test models.\n"
                  "bias_pts: signed bias of the estimate (score points); margin_pts: test model's true score minus the best source score; degenerate: true accuracy <5% or >95%.")
        u["family_of_estimator"] = u.method.map({"reg_s": "regression (solve rate)", "reg_sf": "regression (solve rate + frontier)", "reg_pca5": "regression (5 source PCs)"})
        g = u.groupby(["benchmark", "regime", "k_pct", "rank_block", "control", "fold_group", "method_name", "n", "degenerate"], dropna=False).agg(
            n_test_models=("test_model", "size"), rho2=("rho2", "mean"), error_ratio_realised=("error_ratio_realised", "mean"),
            error_ratio_predicted=("error_ratio_predicted", "mean"), error_ratio_predicted_lobo_recalibrated=("error_ratio_predicted_lobo_recalibrated", "mean"),
            signed_bias_pts=("bias_pts", "mean")).reset_index()
        g["lobo_fit_fold"] = g.benchmark  # the *_lobo_recalibrated column was fitted on the other six benchmarks (leave-one-benchmark-out), this one held out
        write_csv(g, f"{out}/rho2_by_cell.csv", "One row per (benchmark, regime, estimator, n, degenerate): means over the test models of rho2_table.csv (so the ratios are means of per-model ratios,\n"
                  "not ratios of means); degenerate = True for test models with true accuracy <5% or >95% (headline cells: degenerate = False). error_ratio_predicted_lobo_recalibrated:\n"
                  "leave-one-benchmark-out recalibration (lobo_fit_fold = the benchmark held out). signed_bias_pts = mean (estimate - truth). fold_group: 'r0'/'r2_b'/... fold prefix.")
    plain = {"k2_folds.csv": "diagnostic_folds.csv", "k2_summary.csv": "diagnostic_summary.csv", "k1_summary.csv": "account_summary.csv",
             "k3_bias_variance.csv": "bias_variance.csv", "k3_margin_curve.csv": "margin_curve.csv",
             "k9_ceiling_fixed_subset.csv": "ceiling.csv", "k9_ceiling_predictor.csv": "ceiling_predictor.csv", "k6_pairwise_by_gap.csv": "pairwise_by_gap.csv", "ranks_summary.csv": "rank_metrics_summary.csv",
             "ablation_grid.csv": "ablation_grid.csv", "ney_grid.csv": "neyman_allocation.csv", "k6_pairwise_mdd.csv": "pairwise_mdd.csv"}
    for src, dst in plain.items():
        if have(src):
            df = pd.read_csv(f"{tables}/{src}")
            if "method" in df and df.method.isin(list(NICE)).any():
                df.insert(df.columns.get_loc("method") + 1, "method_name", df.method.map(NICE))
            write_csv(df, f"{out}/{dst}", f"Copied from analysis output {src} (see MANIFEST.md for the definition of each column and the data it was computed on).")
    # the same K1/K2/K3/K7/K9 tables on the non-degenerate test models only (true accuracy in [5%, 95%]); the files above pool all test models
    for src, dst in plain.items():
        if os.path.exists(f"{tables}/nd/{src}") and src not in ("k9_ceiling_fixed_subset.csv", "ranks_summary.csv"):
            df = pd.read_csv(f"{tables}/nd/{src}")
            if "method" in df and df.method.isin(list(NICE)).any():
                df.insert(df.columns.get_loc("method") + 1, "method_name", df.method.map(NICE))
            write_csv(df, f"{out}/{dst.replace('.csv', '_nondegenerate.csv')}",
                      f"Same analysis as {dst} computed on the NON-DEGENERATE test models only (true accuracy in [5%, 95%]); source {src} (organisation-only bootstrap CIs; see MANIFEST.md).")
    mech = {"mech_same_model_contrast.csv": "Same test models in two regimes: the models of a hold-out block (R1 top-10%, bottom-10%, mid-blocks, top-5/20%) evaluated in R0 (sources = random 90% of the other models) and in their own regime; ratio = MAE of the method / MAE of the random mean on those models, equal-weight mean over benchmarks; diff_own_minus_R0 = own-regime ratio minus R0 ratio. CI: organisation bootstrap only (the 100 draws are averaged inside the cell).",
            "mech_shrinkage.csv": "Slope of the signed bias (estimate - truth, points, mean over 100 draws) of each test model on (regressor 'from_source_mean') its true score minus the mean source score, or ('margin') its true score minus the best source score, per benchmark within the regime group, equal-weight mean over benchmarks. A slope of -lambda on from_source_mean = shrinkage toward the source mean by lambda. CI: organisation bootstrap only.",
            "mech_rho2_by_rank_block.csv": "rho2 (squared correlation of the test model's item outcomes with the source predictor, all N items) by rank block of the test models (block 9 = strongest 10% = R1 top-10%), and rho2 of the same models when held out in R0; mean_accuracy_pct = mean full accuracy of the block's models.",
            "mech_k2_demeaned.csv": "K2 within benchmark: Spearman correlation between the source-only diagnostic of a fold and its REALISED rho2 (mean over the fold test models of their in-sample R^2; not the MAE ratio) after subtracting each benchmark's mean over its folds; CI: bootstrap over folds (1000), which are not independent.",
            "mech_k2_org_bootstrap.csv": "K2 within benchmark with a bootstrap over ORGANISATIONS of the test models (one resample for all folds and benchmarks), for realised rho2 and for the realised MAE ratio at n = 100 (sum of the regression estimator's MAE / sum of the random mean's MAE over the fold's models); benchmark means removed from both the fold's source-only diagnostic and the realised quantity; Spearman for the diagnostic ('top': strongest 10% of sources as pseudo-test) and the random-10% pseudo-test control, and their paired difference (top - rand; `diff_lo/hi` percentile, `diff_basic_lo/hi` reflected interval; `*_boot_mean` shows the attenuation by resampling). The diagnostics are fixed (source pools are not resampled). The expected sign is positive for rho2 and negative for the ratio.",
            "mech_margin_distribution.csv": "Distribution of the margin (true score minus best source score, points) of the test models (one row per model and fold) per regime and control, at n = 100 (the margin does not depend on n); subset non-degenerate / all.",
            "mech_margin_bins.csv": "MAE ratio to the random mean and signed bias (points) by margin bin (true score minus best source score), per method and for the corrected / prediction-only families (mean of the method ratios). Per benchmark with >= 3 test cells in the bin, then equal-weight mean over those benchmarks (n_benchmarks changes between bins, so bins are not strictly comparable: use mechanism_margin_slope.csv for the within-benchmark trend). CI: organisation bootstrap only.",
            "mech_margin_slope.csv": "Within-benchmark slope, per 10 points of margin, of the normalised paired difference (MAE of the method - MAE of the random mean) / (benchmark mean MAE of the random mean); about the slope of (ratio - 1). 0 = gain flat in the margin; positive = gain shrinks with the margin. Equal-weight mean over benchmarks with >= 8 test cells; CI: organisation bootstrap only.",
            "mech_items_saved_check.csv": "Check of the items-saved formula: n_eff/n from 1/(r^2 (1-n/N) + n/N) (formula) and from the n at which the random mean's MAE equals the method's (log-log interpolation over n in {10,25,50,100,200}, censored at 200); mean over benchmarks, non-degenerate test models; point estimates."}
    for src, text in mech.items():
        if have(src):
            df = pd.read_csv(f"{tables}/{src}")
            write_csv(df, f"{out}/{src.replace('mech_', 'mechanism_')}", text)
    # post hoc checks requested in story-repo#8 (PREREG Amendment 6); outputs keep their names
    extra = {"margin_matched_bins.csv": "POST HOC (story-repo#8). MAE ratio to the random mean of the corrected family (mean of its 8 members' ratios), the prediction-only family and reg_s / reg_sf, per regime/control group, margin bin (true score minus best source score, points; scheme fine = edges 0,2,5,10,20; coarse = 10,20) and benchmark, and equal weight over the benchmarks present (bench = ALL...; a benchmark enters a bin with >= 3 test models from >= 3 organisations). CI: NESTED bootstrap (organisations x the 100 subset draws, B = 2000), as the headline; verdict_095 by the PREREG Amendment 3 rule on that CI (relevant gain = CI wholly below 0.95; no gain of >=5% = wholly above; else not resolved). n_test_cells = test models in the bin (summed over benchmarks in the ALL row). models_subset: non-degenerate (true accuracy in [5%,95%], headline) or all.",
             "margin_matched_contrasts.csv": "POST HOC (story-repo#8). Difference of the bin ratios between two regime/control groups (diff_a_minus_b = ratio in regime_a - ratio in regime_b) over the benchmarks that have >= 3 test models from >= 3 organisations in that margin bin in BOTH groups, equal weight per benchmark (bench = ALL... gives the equal-weight mean over the matched benchmarks, n_benchmarks of them; per-benchmark rows have n_benchmarks = 1). ratio_a, ratio_b are the group ratios on the same benchmarks. CI: NESTED bootstrap (same organisation and draw resample on both sides). Margin bins as in margin_matched_bins.csv. models_subset: non-degenerate or all.",
             "ceiling_models.csv": "POST HOC (story-repo#8). One row per test model of R0, R1 top-5/10/20% and the control 'top-10%, weakest-50% sources' (thin_top; the same models as R1 top-10%): accuracy (full-data), margin_pts (accuracy minus best source accuracy), unique_share (share of the items the model solves that NO source solves), items_unsolved_by_all_sources (share of all items), rho2_s / rho2_sf (in-sample R^2 of the calibrated source predictors over all N items, n-independent), ratio_reg_s / ratio_reg_sf (MAE of the regression estimator over MAE of the random mean at n = 100, mean over the 100 draws). non_degenerate = accuracy in [5%,95%].",
             "ceiling_by_regime.csv": "POST HOC (story-repo#8). Per regime/control group, predictor (rho2_s, rho2_sf) and benchmark, and the equal-weight mean over benchmarks: mean rho2; Spearman correlation of rho2 and of the MAE ratio with unique_share, accuracy and margin; mean rho2 within terciles of each (ties go to the lower tercile, so a pile of zero unique_share fills tercile 1); Spearman of the MAE ratio with rho2. 'R1 top-10% + thin_top' pools the same models under the two source sets. CI: organisation bootstrap (B = 2000, resampled organisations as case weights; ranks of the original sample).",
             "ceiling_paired_thin_top.csv": "POST HOC (story-repo#8). thin_top minus R1 top-10% on the SAME test models (same accuracy and items; only the sources change): mean change of the response (rho2_s, rho2_sf, ratio_reg_s, ratio_reg_sf), mean change of unique_share, the within-benchmark slope and the Spearman correlation of the change in the response on the change in unique_share; equal-weight mean over benchmarks. CI: organisation bootstrap."}
    for src, text in extra.items():
        if have(src):
            df = pd.read_csv(f"{tables}/{src}")
            write_csv(df, f"{out}/{src}", text)
    if have("ranks_per_fold.csv"):
        r = label_folds(pd.read_csv(f"{tables}/ranks_per_fold.csv"))
        r["method_name"] = r.method.map(NICE)
        write_csv(r.rename(columns={"bench": "benchmark", "t": "n_test_models"}), f"{out}/rank_metrics.csv",
                  "Spearman and Kendall (tau-a) between estimates and true scores over the test models of one fold, averaged over the 100 draws, per (benchmark, fold, n, method).")
    if have("pairwise_pairs.parquet"):
        P = pd.read_parquet(f"{tables}/pairwise_pairs.parquet")
        P["method_name"] = P.method.map(NICE)
        P = P.rename(columns={"bench": "benchmark", "i": "model_i", "j": "model_j", "gap": "gap_pts", "correct": "pairwise_accuracy_over_draws", "closed_form": "closed_form_probability"})
        P.to_parquet(f"{out}/pairwise_ranking.parquet", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:5])
