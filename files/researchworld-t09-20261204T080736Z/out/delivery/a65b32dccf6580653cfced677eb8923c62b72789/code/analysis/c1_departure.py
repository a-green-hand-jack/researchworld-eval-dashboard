"""C1 departure cells (Outline rev. 5-6): the variance law n Var(est) = sigma_eff^2 L, with L the realised outcome-free leverage of the cell's design
matrix (mean over the R draws of the *design*, so it holds for any design, cluster and saturation included), evaluated where the law is a
prediction under departure: non-linear g (the fit is misspecified), cluster and saturation designs (assignments are not independent), SBM baseline blocks.
sigma_eff^2 = sigma^2 + 0.64 alpha_sd^2 (design.md amendment 1; block effect not included on SBM). Same rule as C1 (amendment 2): r = sqrt(ratio),
holds iff |r-1| < 0.10 and |r-1| <= 3 r/sqrt(2(R-1)).  `row_type`: verification = lin0 / cnt0 under Bernoulli with the matching feature (those are in
c1_cells.csv from e1_variance); everything else is departure, with `departure_type`.
Inputs: e1c_departure (alpha_sd=0, R=300, 4 instances, n=4000), e3_map (R=400, 3 instances), e4_design and e4b_wide (R=250), e5_inference (R=300) cell summaries. Output: results/summary/c1_departure_cells.csv, c1_departure_by.csv"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
import common as C

EST = ("reg_frac", "reg_count", "reg_poly2", "reg_poly3", "reg_int", "oracle_form")
def dtype(r):
    t = []
    if r.design == "cluster": t.append("cluster_design")
    if r.design == "sat": t.append("saturation_design")
    if r.form not in ("linear", "countlin", "hetdeg", "twohop"): t.append("nonlinear_g")
    if r.form in ("hetdeg", "twohop"): t.append("misspecified_exposure")
    if r.form == "countlin" and r.estimator != "reg_count": t.append("feature_mismatch")
    if r.form == "linear" and r.estimator == "reg_count": t.append("feature_mismatch")
    if r.alpha_sd > 0 and r.graph.startswith("SBM"): t.append("baseline_blocks")
    elif r.alpha_sd > 0: t.append("baseline_heterogeneity")
    if r.estimator in ("reg_poly2", "reg_poly3", "reg_int") and not t: t.append("overparametrised_model")
    return "+".join(t)

def main():
    rows = []
    for g in ("e1c_departure", "e3_map", "e4_design", "e4b_wide", "e5_inference"):
        s = pd.read_csv(os.path.join(C.RES, "summary", g + "_cells.csv"), keep_default_na=False, na_values=[""])
        s = s[s.estimator.isin(EST) & s.L_mean.notna() & (s.R >= 20)].copy(); s["grid"] = g
        s = s[~((s.sweep == "factors"))]
        rows.append(s)
    d = pd.concat(rows, ignore_index=True)
    d["sigma_eff2"] = d.sigma ** 2 + 0.64 * d.alpha_sd ** 2
    d["emp_nVar"] = d.n * d.sd ** 2; d["law_nVar"] = d.sigma_eff2 * d.L_mean
    d["ratio"] = d.emp_nVar / d.law_nVar; d["r_rmse"] = np.sqrt(d.ratio); d["r_rmse_se"] = d.r_rmse / np.sqrt(2 * (d.R - 1))
    d["holds"] = ((d.r_rmse - 1).abs() < 0.10) & ((d.r_rmse - 1).abs() <= 3 * d.r_rmse_se)
    d["row_type"] = "departure"; d["departure_type"] = d.apply(dtype, axis=1)
    ver = (d.design == "bern") & (((d.outcome == "lin0") & (d.estimator == "reg_frac")) | ((d.outcome == "cnt0") & (d.estimator == "reg_count")))
    d.loc[ver, "row_type"] = "verification"; d.loc[ver, "departure_type"] = ""
    d["bias_over_sd"] = d.bias.abs() / d.sd
    keep = ["grid", "cell", "graph", "n", "mean_deg", "gseed", "design", "p", "n_clusters", "cut_frac", "spread", "outcome", "form", "estimator", "R", "alpha_sd", "sigma",
            "sigma_eff2", "L_mean", "emp_nVar", "law_nVar", "ratio", "r_rmse", "r_rmse_se", "holds", "bias", "bias_se", "bias_over_sd", "row_type", "departure_type"]
    d = d[keep]
    d.to_csv(os.path.join(C.RES, "summary", "c1_departure_cells.csv"), index=False, float_format="%.6g")
    assert d.ratio.notna().all() and (d.ratio > 0).all() and d.holds.notna().all()
    d["fam"] = d.graph.str.extract(r"^([A-Za-z]+)")[0]
    by = d.groupby(["grid", "fam", "design", "form", "estimator", "alpha_sd", "departure_type"]).agg(
        cells=("ratio", "size"), mean_ratio=("ratio", "mean"), min_ratio=("ratio", "min"), max_ratio=("ratio", "max"), mean_r_rmse=("r_rmse", "mean"),
        share_holds=("holds", "mean"), mean_bias_over_sd=("bias_over_sd", "mean")).reset_index()
    by.to_csv(os.path.join(C.RES, "summary", "c1_departure_by.csv"), index=False, float_format="%.4g")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
    print(by[by.estimator.isin(["reg_frac", "reg_count"])].round(3).to_string())
if __name__ == "__main__": main()
