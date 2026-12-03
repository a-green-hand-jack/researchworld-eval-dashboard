"""Aggregate the per-experiment raw outputs under results/raw/<exp>/ into the delivered tidy files and results/SUMMARY.md.

Usage: python scripts/make_results.py [RESULTS_DIR]   (default: <repo>/results)

Inputs  results/raw/{e1b,e2,e2a,e3,e4,e6,e7}/*.csv   (written by the scripts in scripts/; copy them there with scripts/collect_raw.sh)
        results/headroom_screen.csv                    (E1)
Outputs coverage_width.csv, matched_coverage.csv, diagnostic.csv, synthetic_formula.csv, crossover.csv,
        construction.csv, shift.csv, ablation.csv, headroom_screen_secondary.csv, SUMMARY.md
Verdict rule (column `verdict`, any method vs `ppipp` with the same interval_type on identical draws): the method must be `cov_ok`
(its coverage MC interval contains 0.95); then `narrower` if the upper end of the paired width-ratio CI is below 1-MARGIN, `wider` if the
lower end is above 1+MARGIN, `equivalent` if the whole CI lies within 1±MARGIN, else `inconclusive`; a method that does not hold
nominal coverage is `no_coverage` (its width is not ranked). MARGIN = 0.02.
Finite-population rule: cells are drawn without replacement from a pool of M rows, truth = pool value, and Wald SEs carry no finite-population correction, so
cells with (n+N)/M > FPC_MAX (0.05) over-cover. Every file with a real pool gets `pool_size`, `fpc_frac` = (n+N)/M, `fp_demo` = fpc_frac > FPC_MAX and
`se_over_sd` = mean_se / est_sd; fp_demo cells keep their coverage and ratios but are labelled `finite_pop_demo` (not ranked) in `verdict`. Under-coverage
claims are not affected (the omitted correction can only inflate coverage). Simulated scenarios (superpopulation draws) have no pool: fp_demo = False.
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

MARGIN = 0.02
FPC_MAX = 0.05
HERE = os.path.dirname(os.path.abspath(__file__))
R = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "results")
RAW = os.path.join(R, "raw")


def read(exp, pat):
    fs = sorted(glob.glob(os.path.join(RAW, exp, pat)))
    return [pd.read_csv(f) for f in fs], fs


def is_aux(f):
    return f.endswith("_matched.csv") or f.endswith("_diagnostic.csv")


def collect(exp, kind):
    """kind: main | matched | diagnostic"""
    fs = sorted(glob.glob(os.path.join(RAW, exp, "*.csv")))
    if kind == "matched":
        fs = [f for f in fs if f.endswith("_matched.csv")]
    elif kind == "diagnostic":
        fs = [f for f in fs if f.endswith("_diagnostic.csv")]
    else:
        fs = [f for f in fs if not is_aux(f)]
    return [pd.read_csv(f) for f in fs]


def verdict(d, lo="width_ratio_lo", hi="width_ratio_hi", ref="ppipp"):
    out = []
    for r in d.to_dict("records"):
        if r["method"] == ref:
            out.append("reference")
        elif r.get("fp_demo", False) is True:
            out.append("finite_pop_demo")
        elif not r["cov_ok"]:
            out.append("no_coverage")
        elif r[hi] < 1 - MARGIN:
            out.append("narrower")
        elif r[lo] > 1 + MARGIN:
            out.append("wider")
        elif r[lo] >= 1 - MARGIN and r[hi] <= 1 + MARGIN:
            out.append("equivalent")
        else:
            out.append("inconclusive")
    return out


def pool_sizes():
    """dataset -> pool size M (from the E1 screen; same pools as every real-data experiment)"""
    h = pd.read_csv(os.path.join(R, "headroom_screen.csv"))
    return h.groupby("dataset").n_pool.first().to_dict()


def add_fpc(z, sizes=None):
    """pool_size, fpc_frac, fp_demo, se_over_sd (see the module docstring)"""
    sizes = sizes or pool_sizes()
    z = z.copy()
    z["pool_size"] = z["dataset"].map(sizes)
    z["fpc_frac"] = (z["n"] + z["N"]) / z["pool_size"]
    z["fp_demo"] = (z["fpc_frac"] > FPC_MAX).astype(bool)
    if "mean_se" in z and "est_sd" in z:
        z["se_over_sd"] = z["mean_se"] / z["est_sd"]
    return z


def rd_atoms(R):
    p = os.path.join(R, "quantile_atoms.csv")
    return pd.read_csv(p) if os.path.exists(p) else None


def rd_sec(R):
    p = os.path.join(R, "headroom_screen_secondary.csv")
    return pd.read_csv(p) if os.path.exists(p) else None


def main():
    os.makedirs(R, exist_ok=True)
    hs = pd.read_csv(os.path.join(R, "headroom_screen.csv"))
    iso = hs[(hs.calibrator == "isotonic") & (hs.info_set == "f")].drop_duplicates("dataset").set_index("dataset")
    d_rel_pool = iso["ratio_D_over_EVar"].to_dict()

    # ---- coverage_width.csv -------------------------------------------------
    e3 = collect("e3", "main")
    e2 = collect("e2", "main")
    parts = []
    if e3:
        a = pd.concat(e3, ignore_index=True)
        a["experiment"] = "E3"
        a["scenario"] = np.nan
        a["D_rel"] = a.dataset.map(d_rel_pool)       # pool-level D/E Var(Y|S), isotonic (lower bound), f-only
        a.loc[a.info_set != "f", "D_rel"] = np.nan
        parts.append(a)
    if e2:
        b = pd.concat(e2, ignore_index=True)
        b["experiment"] = "E2"
        b["dataset"] = b["scenario"]
        b["truth_source"] = "known (synthetic)"
        parts.append(b)
    cw = pd.concat(parts, ignore_index=True)
    cw["N_over_n"] = cw["N_over_n"].astype(int)
    cw = cw.drop(columns=[c for c in ("pool_size",) if c in cw])
    cw = add_fpc(cw)
    key = ["experiment", "dataset", "info_set", "n", "N", "interval_type"]
    ref = cw[cw.method == "ppipp"][key + ["cov_ok", "coverage"]].rename(columns={"cov_ok": "ref_cov_ok", "coverage": "ref_coverage"})
    cw = cw.merge(ref, on=key, how="left")
    cw["verdict"] = verdict(cw)
    # coverage-fair secondary view: ratio of the oracle-level widths (width_matched95; MC noise of an empirical 95% quantile is a few %)
    mref = cw[(cw.method == "ppipp") & (cw.interval_type == "wald")][["experiment", "dataset", "info_set", "n", "N", "width_matched95"]].rename(columns={"width_matched95": "_mref"})
    cw = cw.merge(mref, on=["experiment", "dataset", "info_set", "n", "N"], how="left")
    cw["matched_ratio_vs_ppipp"] = cw.width_matched95 / cw._mref
    cw = cw.drop(columns="_mref")
    lead = ["experiment", "source", "dataset", "scenario", "estimand", "info_set", "method", "interval_type", "n", "N", "N_over_n", "n_draws",
            "coverage", "coverage_lo", "coverage_hi", "coverage_mcse", "cov_ok", "under_covers", "mean_width", "width_ratio_vs_ppipp",
            "width_ratio_lo", "width_ratio_hi", "verdict", "pool_size", "fpc_frac", "fp_demo", "se_over_sd", "mean_se", "est_sd",
            "matched_ratio_vs_ppipp", "ref_cov_ok", "ref_coverage", "D_rel", "D_true", "EVar", "ceiling_width_ratio"]
    cw = cw[lead + [c for c in cw.columns if c not in lead]]
    cw.to_csv(os.path.join(R, "coverage_width.csv"), index=False, float_format="%.6g")

    # ---- matched_coverage.csv, diagnostic.csv ---------------------------------
    mm = []
    for exp, nm in (("e3", "E3"), ("e2", "E2")):
        for x in collect(exp, "matched"):
            x["experiment"] = nm
            if "scenario" in x:
                x["dataset"] = x["scenario"]
            mm.append(x)
    if mm:
        mc = pd.concat(mm, ignore_index=True)
        mc = mc[mc.method.isin(["classical", "ppi", "ppipp", "ppipp_oracle", "isotonic_xfit", "poststrat_ppi"])]
        mc = mc.drop(columns=[c for c in ("source", "scenario", "ytype", "D_true", "EVar", "ceiling_width_ratio", "estimand") if c in mc])
        mc.to_csv(os.path.join(R, "matched_coverage.csv"), index=False, float_format="%.6g")
    dg = []
    for exp, nm in (("e3", "E3"), ("e2", "E2")):
        for x in collect(exp, "diagnostic"):
            x["experiment"] = nm
            if "source" not in x:
                x["source"] = "dataset"
            dg.append(x)
    diag = pd.concat(dg, ignore_index=True)
    diag.to_csv(os.path.join(R, "diagnostic.csv"), index=False, float_format="%.6g")

    # ---- synthetic_formula.csv (E2a, long) -----------------------------------
    f2, _ = read("e2a", "*.csv")
    sf = None
    if f2:
        a = pd.concat(f2, ignore_index=True)
        rows = []
        for est, col in (("ppipp_oracle", "ppipp_oracle"), ("ppipp", "ppipp")):
            t = a[["scenario", "ytype", "D_true", "EVar", "D_rel", "n", "N", "N_over_n", "n_draws", "V_eff_formula", "V_ppi_formula",
                   "predicted_excess", "seed", "computed_on"]].copy()
            t["estimator"] = est
            t["measured_excess"] = a[f"measured_excess_{col}"]
            t["measured_excess_lo"] = a[f"measured_excess_{col}_lo"]
            t["measured_excess_hi"] = a[f"measured_excess_{col}_hi"]
            t["measured_var"] = a[f"var_{col}"]
            rows.append(t)
        sf = pd.concat(rows, ignore_index=True)
        sf["predicted_excess_rel"] = sf.predicted_excess / sf.V_eff_formula
        sf["measured_excess_rel"] = sf.measured_excess / sf.V_eff_formula
        sf["covers_prediction"] = (sf.predicted_excess >= sf.measured_excess_lo) & (sf.predicted_excess <= sf.measured_excess_hi)
        sf.to_csv(os.path.join(R, "synthetic_formula.csv"), index=False, float_format="%.6g")

    # ---- crossover.csv -------------------------------------------------------
    cr = []
    for (ex, ds, inf, meth, it, rat), g in cw[(cw.method != "ppipp") & ~cw.fp_demo].groupby(["experiment", "dataset", "info_set", "method", "interval_type", "N_over_n"]):
        if it != "wald":
            continue
        g = g.sort_values("n")
        v = g.verdict.tolist()
        ns = g.n.tolist()
        nstar = np.nan
        for i in range(len(v)):
            if all(x == "narrower" for x in v[i:]):
                nstar = ns[i]
                break
        cr.append(dict(experiment=ex, dataset=ds, info_set=inf, method=meth, N_over_n=rat, n_min=min(ns), n_max=max(ns),
                       n_cells=len(ns), n_narrower=v.count("narrower"), n_equivalent=v.count("equivalent"), n_wider=v.count("wider"),
                       n_no_coverage=v.count("no_coverage"), n_inconclusive=v.count("inconclusive"),
                       min_ratio=g.width_ratio_vs_ppipp.min(), max_ratio=g.width_ratio_vs_ppipp.max(),
                       n_star_narrower_from=nstar))
    pd.DataFrame(cr).to_csv(os.path.join(R, "crossover.csv"), index=False, float_format="%.6g")

    # ---- other experiments ---------------------------------------------------
    for exp, name in (("e4", "construction"), ("e7", "shift"), ("e6", "ablation"), ("e1b", "headroom_screen_secondary")):
        xs, _ = read(exp, "*.csv")
        if xs:
            z = pd.concat(xs, ignore_index=True)
            if "scenario" in z:
                z["dataset"] = z["dataset"].fillna(z["scenario"]) if "dataset" in z else z["scenario"]
            if name != "headroom_screen_secondary":
                z = add_fpc(z)
            if name == "ablation":
                k6 = ["dataset", "info_set", "n", "N", "interval_type"]
                z = z.merge(z[z.method == "ppipp"][k6 + ["cov_ok"]].rename(columns={"cov_ok": "ref_cov_ok"}), on=k6, how="left")
                z["verdict"] = verdict(z)
            if name == "headroom_screen_secondary":
                atoms = rd_atoms(R)
                if atoms is not None:
                    z = z.merge(atoms[["dataset", "estimand", "atom_gap", "atom_flag"]], on=["dataset", "estimand"], how="left")
                    z["atom_flag"] = z["atom_flag"].fillna(False).astype(bool)
            z.to_csv(os.path.join(R, f"{name}.csv"), index=False, float_format="%.6g")

    # ---- E8: OLS / quantile coverage and width ------------------------------
    xs, _ = read("e8", "e8_*.csv")
    xs = [x for x, f in zip(xs, _) if not f.endswith(".partial.csv")]
    if xs:
        z = pd.concat(xs, ignore_index=True)
        z["experiment"] = "E8"
        z = add_fpc(z)
        k8 = ["dataset", "estimand", "n", "N"]
        refc = z[z.method == "ppipp"][k8 + ["cov_ok"]].rename(columns={"cov_ok": "ref_cov_ok"})
        z = z.merge(refc, on=k8, how="left")
        z["verdict"] = verdict(z)
        atoms = rd_atoms(R)
        if atoms is not None:
            z = z.merge(atoms[["dataset", "estimand", "atom_gap", "atom_flag"]], on=["dataset", "estimand"], how="left")
            z["atom_flag"] = z["atom_flag"].fillna(False).astype(bool)
            z.loc[z.atom_flag, "verdict"] = "estimand_at_atom"       # pool quantile at an atom of Y: normal inversion interval / influence-function bound not defined
        if "width_ratio_coord_lo" in z:                     # OLS: also against the strongest shipped variant (lambda tuned per coefficient)
            z["verdict_vs_ppipp_coord"] = verdict(z, "width_ratio_coord_lo", "width_ratio_coord_hi", "ppipp_coord")
            z.loc[~z.estimand.str.startswith("ols"), "verdict_vs_ppipp_coord"] = ""
        sec = rd_sec(R)
        cx = os.path.join(R, "raw", "e8n", "ceiling_ols_n3000.csv")      # OLS ceilings of census_income at N/n = 3 (the n = 3000 cells); N/n = 1 repeats E1b
        if sec is not None and os.path.exists(cx):
            sec = pd.concat([sec, pd.read_csv(cx)], ignore_index=True)
        if sec is not None:
            # E1b ceiling of the step that matches the method's calibrator (NaN for classical / ppi / ppipp / ppipp_coord), and the lowest ceiling over the steps
            step_of = {"isotonic_f_xfit": "1d_calibration_f", "linear_fx_xfit": "linear_fX", "gbm_fx_xfit": "full_fX", "isotonic_xfit": "1d_calibration_f", "linear_f_xfit": "linear_f", "linear_xfit": "linear_f"}
            cc = sec[["dataset", "estimand", "N_over_n", "step", "width_ratio_ceiling", "width_ratio_ceiling_lo", "width_ratio_ceiling_hi"]]
            cc = cc.drop_duplicates(["dataset", "estimand", "N_over_n", "step"])      # the ceiling is a function of N/n only: the (n, N) pairs of one ratio repeat it
            best = cc.groupby(["dataset", "estimand", "N_over_n"]).width_ratio_ceiling.min().rename("ceiling_best_step").reset_index()
            z["ceiling_step"] = z.method.map(step_of)
            z = z.merge(cc.rename(columns={"step": "ceiling_step", "width_ratio_ceiling": "ceiling_width_ratio", "width_ratio_ceiling_lo": "ceiling_lo", "width_ratio_ceiling_hi": "ceiling_hi"}),
                        on=["dataset", "estimand", "N_over_n", "ceiling_step"], how="left")
            z = z.merge(best, on=["dataset", "estimand", "N_over_n"], how="left")
        col = {"linear_f_xfit": "a: linear f-slope (1-d), X in the score", "isotonic_f_xfit": "a: 1-d calibration of f, X in the score", "linear_fx_xfit": "b: linear (f,X) calibration", "gbm_fx_xfit": "b: full flexible (f,X) calibration"}
        z["ols_column"] = z.method.map(col).where(z.estimand.str.startswith("ols"))
        z["reference_definition"] = np.where(z.estimand.str.startswith("ols"),
                                             "ppipp = ppi_ols_ci(lam=None) as shipped (one scalar lambda for all coefficients); ppipp_coord = lambda tuned for the reported coefficient",
                                             "ppipp = the PPI++ mean rule (lambda-hat(theta), ppi-python calc_lam) applied to the indicators 1{Y<=theta} and inverted; ppi-python ships PPI (lambda=1) only")
        z["computed_on"] = (z.dataset + " pool (M=" + z.pool_size.astype(int).astype(str) + "), " + np.where(z.estimand.str.startswith("ols"), "info set f+X, truth = pool OLS coefficient", "info set f, truth = pool quantile")
                            + "; n=" + z.n.astype(str) + ", N=" + z.N.astype(str) + ", " + z.n_draws.astype(str) + " draws without replacement, identical draws for all methods; Wald (OLS) / test inversion (quantile) 95% intervals")
        # coverage-matched width of the quantile rows (isotonic_xfit and ppipp at the z giving coverage 0.95; scripts/e8_matched_quantile.py, same draws)
        ms, _m = read("e8m", "e8m_*.csv")
        ms = [m for m, f in zip(ms, _m) if not f.endswith(".partial.csv")]
        if ms:
            m8 = pd.concat(ms, ignore_index=True)
            m8 = m8.rename(columns={"width_matched95": "_wm", "n_draws_matched": "matched_n_draws", "z95": "matched_z95", "cannot_match": "matched_cannot_match",
                                    "matched_ratio_lo": "matched_ratio_vs_ppipp_lo", "matched_ratio_hi": "matched_ratio_vs_ppipp_hi", "mean_width_196": "_mw196"})
            kk = ["dataset", "estimand", "n", "N", "method"]
            z = z.merge(m8[kk + ["_wm", "matched_n_draws", "matched_z95", "matched_cannot_match", "matched_ratio_vs_ppipp", "matched_ratio_vs_ppipp_lo", "matched_ratio_vs_ppipp_hi"]], on=kk, how="left")
            if "width_matched95" not in z:
                z["width_matched95"] = np.nan
            z["width_matched95"] = z.width_matched95.fillna(z._wm)
            z = z.drop(columns="_wm")
        z.to_csv(os.path.join(R, "coverage_secondary.csv"), index=False, float_format="%.6g")
        # ratio of the isotonic quantile interval to the E1b ceiling, per non-atom non-demonstration cell (nominal and matched)
        qc = z[(z.method == "isotonic_xfit") & z.estimand.str.startswith("quantile") & ~z.fp_demo & ~z.atom_flag & z.ceiling_width_ratio.notna()].copy()
        qc["nominal_below_ceiling"] = qc.width_ratio_vs_ppipp < qc.ceiling_width_ratio
        qc["nominal_separated"] = qc.width_ratio_hi < qc.ceiling_lo
        if "matched_ratio_vs_ppipp" in qc:
            qc["matched_below_ceiling"] = qc.matched_ratio_vs_ppipp < qc.ceiling_width_ratio
            qc["matched_separated"] = qc.matched_ratio_vs_ppipp_hi < qc.ceiling_lo
        keep = [c for c in ("dataset", "estimand", "n", "N", "coverage", "cov_ok", "width_ratio_vs_ppipp", "width_ratio_lo", "width_ratio_hi", "ceiling_width_ratio", "ceiling_lo", "ceiling_hi",
                            "matched_ratio_vs_ppipp", "matched_ratio_vs_ppipp_lo", "matched_ratio_vs_ppipp_hi", "nominal_below_ceiling", "nominal_separated", "matched_below_ceiling", "matched_separated") if c in qc]
        qc[keep].to_csv(os.path.join(R, "quantile_ceiling.csv"), index=False, float_format="%.6g")
        # label-only plug-in of the quantile gain against the measured ratio (scripts/e8_diag_quantile.py)
        ds, _d = read("e8d", "e8d_*.csv")
        if ds:
            d8 = pd.concat(ds, ignore_index=True)
            iso = z[(z.method == "isotonic_xfit") & z.estimand.str.startswith("quantile") & ~z.fp_demo]
            keep = ["dataset", "estimand", "n", "N", "coverage", "cov_ok", "width_ratio_vs_ppipp", "width_ratio_lo", "width_ratio_hi", "verdict", "ceiling_width_ratio"]
            keep += [c for c in ("matched_ratio_vs_ppipp", "matched_ratio_vs_ppipp_lo", "matched_ratio_vs_ppipp_hi") if c in iso]
            dq = d8.merge(iso[keep].rename(columns={"coverage": "iso_coverage", "cov_ok": "iso_cov_ok", "width_ratio_vs_ppipp": "measured_ratio", "width_ratio_lo": "measured_ratio_lo",
                                                    "width_ratio_hi": "measured_ratio_hi", "verdict": "measured_verdict"}), on=["dataset", "estimand", "n", "N"], how="left")
            dq.to_csv(os.path.join(R, "diagnostic_quantile.csv"), index=False, float_format="%.6g")

    if not xs and os.path.exists(os.path.join(R, "coverage_secondary.csv")):
        os.remove(os.path.join(R, "coverage_secondary.csv"))      # no finished E8 run: do not leave a stale file

    import summary_md
    summary_md.write(R)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    main()
