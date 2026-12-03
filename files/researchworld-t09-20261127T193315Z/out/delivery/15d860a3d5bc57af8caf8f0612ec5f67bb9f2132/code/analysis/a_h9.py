"""H9 (idea-repo Brief rev. 5, request 1): mixed-saturation designs against Bernoulli(.5) at the same n.

Reads H9.part*.parquet (or the cache with --partial) and H9_errors.csv (analysis.a_grid H9 fam v design shape sigma).
Tables (results/tables):
  H9_spread.csv      exposure-range actually reached by each design (sd, 5/95% quantiles, share of units with g >= .9 / <= .1)
  H9_vs_bern.csv     per cell and estimator: nrmse / |bias| of the design relative to Bernoulli(.5) in the same cell
  H9_pooled.csv      the same, pooled over cells by family x design x class x estimator (median ratio, share of cells improved)
  H9_decision.csv    the pre-declared support test per family x graph parameter x design (bias halved? interval informative?)
  H9_interval.csv    coverage and half-width/scale of the registered curvature rule (plug-in x .5/1/2, fixed-M oracle) and of the
                     Q- and Qp-centred HAC intervals, by family x design x class (and by Z tercile)
Class A = shapes in the assumed class (concave, sig_in, linear); class B = violating (sig_out, hop2).
"""
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, graph_bootstrap
from analysis.a7c_checks import m_true

OUT = "results/tables"
CLASS_A = ["concave", "sig_in", "linear"]
ESTS = ["DM", "L", "Q", "C", "O", "G", "Lp", "Qp", "Cp", "STAG_5_3"]


def prep(df):
    df = df.copy()
    df["class"] = np.where(df["shape"].isin(CLASS_A), "A", "B")
    df["dtype"] = np.where(df.design == "bern", "bernoulli", "mixed")
    df["Z"] = 1 / df.s_rms
    df["neff"] = df.n / (1 + df.dbar + df.dbar ** 2)
    return df


def spread(df):
    t = df.groupby(["fam", "v", "design"]).agg(g1_sd=("g1_sd", "mean"), g1_q05=("g1_q05", "mean"), g1_q95=("g1_q95", "mean"),
                                              g1_range=("g1_range", "mean"), g1_ge90=("g1_ge90", "mean"), g1_le10=("g1_le10", "mean"),
                                              s_rms=("s_rms", "mean"), Z=("Z", "mean")).reset_index()
    t.to_csv(f"{OUT}/H9_spread.csv", index=False)
    return t


def vs_bern(err):
    key = ["fam", "v", "shape", "sigma", "est"]
    b = err[err.design == "bern"].set_index(key)[["nrmse", "bias", "sd"]].rename(columns=lambda c: c + "_bern")
    m = err[err.design != "bern"].join(b, on=key)
    m["bias_n"] = m.bias * m.nrmse / m.rmse                   # bias in units of the normalising scale
    m["abias_ratio"] = m.bias.abs() / m.bias_bern.abs().clip(lower=1e-6)
    m["nrmse_ratio"] = m.nrmse / m.nrmse_bern
    m["sd_ratio"] = m.sd / m.sd_bern
    m["class"] = np.where(m["shape"].isin(CLASS_A), "A", "B")
    m.to_csv(f"{OUT}/H9_vs_bern.csv", index=False)
    pooled = m.groupby(["fam", "design", "class", "est"]).agg(
        n_cells=("nrmse_ratio", "size"), median_nrmse_ratio=("nrmse_ratio", "median"), share_improved=("nrmse_ratio", lambda x: float((x < 1).mean())),
        median_sd_ratio=("sd_ratio", "median"), median_abs_bias_over_scale=("bias_n", lambda x: float(x.abs().median())),
        median_nrmse=("nrmse", "median"), median_nrmse_bern=("nrmse_bern", "median")).reset_index()
    pooled.to_csv(f"{OUT}/H9_pooled.csv", index=False)
    return m, pooled


def best_of(err):
    """oracle-best regression (min nrmse over L,Q,C,O,G,Lp,Qp,Cp in the cell) and the declared single estimators, per design."""
    reg = err[err.est.isin(["L", "Q", "C", "O", "G", "Lp", "Qp", "Cp"])]
    idx = reg.groupby(["fam", "v", "design", "shape", "sigma"]).nrmse.idxmin()
    b = reg.loc[idx][["fam", "v", "design", "shape", "sigma", "est", "nrmse", "bias"]].rename(columns={"est": "best_est"})
    b["class"] = np.where(b["shape"].isin(CLASS_A), "A", "B")
    t = b.groupby(["fam", "design", "class"]).agg(median_best_nrmse=("nrmse", "median"), n_cells=("nrmse", "size")).reset_index()
    t.to_csv(f"{OUT}/H9_best_of.csv", index=False)
    return t


def decision(df, iv):
    """Pre-declared test (docs/prereg.md, H9): class A, (i) median |projection bias of REG-L| / scale at most half the Bernoulli value of the
    same family/graph parameter, (ii) plug-in interval coverage >= .90 with mean half-width <= .3 scale."""
    d = df.copy()
    d["pb"] = (d.proj_L - d.tau) / d.scale
    cell = d.groupby(["fam", "v", "design", "shape", "sigma", "class"]).pb.mean().abs().rename("abs_proj_bias_L").reset_index()
    a = cell[cell["class"] == "A"].groupby(["fam", "v", "design"]).abs_proj_bias_L.median().reset_index()
    b = a[a.design == "bern"].set_index(["fam", "v"]).abs_proj_bias_L.rename("bern")
    a = a.join(b, on=["fam", "v"])
    a["bias_ratio_to_bern"] = a.abs_proj_bias_L / a.bern
    cond1 = a.bias_ratio_to_bern <= 0.5
    i = iv[(iv.by == "fam+v+design+class") & (iv["class"] == "A")][["fam", "v", "design", "cov_plug1", "half_plug1", "cov_plug1_hc", "half_plug1_hc"]]
    a = a.merge(i, on=["fam", "v", "design"], how="left")
    a["cond_bias_half"] = cond1
    a["cond_interval"] = (a.cov_plug1 >= 0.90) & (a.half_plug1 <= 0.3)
    a["supports_thesis"] = a.cond_bias_half & a.cond_interval
    a["cond_interval_hc_posthoc"] = (a.cov_plug1_hc >= 0.90) & (a.half_plug1_hc <= 0.3)    # HC sampling term instead of the cluster HAC
    for c in ("cond_bias_half", "cond_interval", "supports_thesis", "cond_interval_hc_posthoc"):
        a[c] = a[c].astype(object).where(a.design != "bern", None)
    a.to_csv(f"{OUT}/H9_decision.csv", index=False)
    return a


def interval(df):
    d = df.copy()
    d["aerr"] = (d.tau_L - d.tau).abs()
    d["Mhat"] = d.curv_Q.abs() + 2 * d.se_curv_Q
    d["Bfac"] = (d.p ** 2 + (1 - d.p) ** 2) / 2        # registered bound at the nominal mean saturation p = .5
    d["Mtrue"] = d["shape"].map({s: m_true(s) for s in set(d["shape"])})
    d["Z_bin"] = pd.qcut(d.Z, 3, labels=["Z low", "Z mid", "Z high"])
    tol = 1e-9 * d.scale

    def fn(s):
        out = {}
        for nm, M in (("standard", 0 * s.Mhat), ("plug0.5", 0.5 * s.Mhat), ("plug1", s.Mhat), ("plug2", 2 * s.Mhat), ("oracleM", s.Mtrue)):
            half = 1.96 * s.se_hac_L + M * s.Bfac
            out[f"cov_{nm}"] = float((s.aerr <= half + 1e-9 * s.scale).mean())
            out[f"half_{nm}"] = float((half / s.scale).mean())
        for nm, M in (("standard", 0 * s.Mhat), ("plug1", s.Mhat), ("oracleM", s.Mtrue)):     # post hoc: HC (design-free) sampling term
            half = 1.96 * s.se_hc_L + M * s.Bfac
            out[f"cov_{nm}_hc"] = float((s.aerr <= half + 1e-9 * s.scale).mean())
            out[f"half_{nm}_hc"] = float((half / s.scale).mean())
        for e in ("Q", "Qp"):
            if f"tau_{e}" in s and s[f"tau_{e}"].notna().any():
                half = 1.96 * s[f"se_hac_{e}"]
                out[f"cov_{e}"] = float(((s[f"tau_{e}"] - s.tau).abs() <= half + 1e-9 * s.scale).mean())
                out[f"half_{e}"] = float((half / s.scale).mean())
        return out
    pieces = []
    for by in (["fam", "design", "class"], ["fam", "v", "design", "class"], ["dtype", "class", "Z_bin"], ["fam", "design", "shape", "sigma"]):
        t = graph_bootstrap(d, fn, by, B=150)
        t["by"] = "+".join(by)
        pieces.append(t)
    out = pd.concat(pieces, ignore_index=True)
    out.to_csv(f"{OUT}/H9_interval.csv", index=False)
    return out


def main(partial=False):
    df = prep(load_cache("H9") if partial else load("H9"))
    sp = spread(df)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(sp.round(3).to_string())
    try:
        err = pd.read_csv(f"{OUT}/H9_errors.csv")
    except FileNotFoundError:
        err = None
    if err is not None:
        m, pooled = vs_bern(err)
        print(pooled[pooled.est.isin(["L", "Q", "Lp", "Qp", "O", "G", "STAG_5_3"])].round(3).to_string())
        print(best_of(err).round(3).to_string())
    iv = interval(df)
    print(decision(df, iv).round(3).to_string())
    cols = ["fam", "design", "class"] + [c for c in iv if c.startswith(("cov_", "half_")) and not c.endswith(("_lo", "_hi"))]
    print(iv[iv.by == "fam+design+class"][cols].round(3).to_string())


if __name__ == "__main__":
    main(partial="--partial" in sys.argv)
