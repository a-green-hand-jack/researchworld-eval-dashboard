"""H9 at cluster level (idea-repo Brief rev. 6; registration: docs/prereg.md "H9C, H10 and H11").

Reads H9C.part*.parquet (or the cache with --partial) and H9C_errors.csv (python -m analysis.a_grid H9C fam v k_nom rho_nom design shape sigma).
Tables (results/tables):
  H9C_spread.csv     per design and graph: measured rho, K, exact design sd of g (s_rms), measured sd of g, share of units with g <= .1 / >= .9,
                     and the closed form sd(g) = sqrt(rho^2 Var_F(p) + E[p(1-p)]/dbar)
  H9C_vs_bern.csv   per cell and estimator: |bias|, sd, nrmse of the design relative to Bernoulli(.5) in the same cell
  H9C_frontier.csv   REG-L |bias|, sd, rmse (in scale units) by design over (rho, K) (class A, medians over d, shapes, sigma)
  H9C_reject.csv     the registered rejection rule: share of cells (rho >= .8, K >= 30, Bernoulli |bias|/sd > 2, REG-L) where the design has lower RMSE
  H9C_projection.csv |measured bias - exact projection| / scale (REG-L) by design
  H9C_plateau.csv    leverage L_pop of REG-L against 1/(rho^2 Var_F(p)) and against Z^2 = 1/s_rms^2
  H9C_interval.csv   coverage and half-width/scale of the registered curvature interval, three variances (hac registered; blk and hc post hoc),
                     plug-in M_hat x1 and the fixed-M oracle, by family x design x class and by (rho, K, design)
Class A = concave, sig_in (threshold inside the support); class B = hop2 (omitted 2-hop).
"""
import os
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, graph_bootstrap
from analysis.a7c_checks import m_true

OUT = "results/tables"
GRID = os.environ.get("GRID", "H9C")        # H9C (first run, K in {10,30,100}) or H9D (rev. 7: oracle-p Bernoulli, community-heterogeneous shapes, g1-g2 correlation)
CLASS_A = ["concave", "sig_in", "comm_concave", "comm_sig_in"]
LEVELS = {"U9": np.arange(1, 10) / 10, "U3": np.array([.3, .5, .7]), "Uext": np.array([0, .25, .5, .75, 1.0]), "bern": np.array([.5]),
          "gcr": np.array([0., 1.]), "unit_U9": np.arange(1, 10) / 10}
KEYS = ["fam", "v", "k_nom", "rho_nom"]


def m_shape(shape, het=0.5):
    """sup |h''| of the population-mean exposure response; for the community-heterogeneous shapes the mean response has kappa_bar = mean of clip(kappa (1 -+ het))."""
    if not shape.startswith("comm_"):
        return m_true(shape)
    from experiments.grids import SHAPES7
    from netsim.outcomes import Mech, shape_map
    sh = dict(SHAPES7[shape[5:]])
    kb = (min(sh["kappa"] * (1 + het), 1.0) + min(sh["kappa"] * (1 - het), 1.0)) / 2
    m = Mech(**dict(sh, kappa=kb))
    g = np.linspace(0, 1, 40001)
    h = (1 - m.kappa) * g + m.kappa * shape_map(g, m)
    return float(np.abs(np.diff(h, 2) / (g[1] - g[0]) ** 2).max())


def design_kind(name):
    if name.startswith("bern_p"):
        return "bernp"
    for k in ("U9", "U3", "Uext"):
        if name.endswith(k):
            return k
    return name


def prep(df):
    df = df.copy()
    df["class"] = np.where(df["shape"].isin(CLASS_A), "A", "B")
    df["Z"] = 1 / df.s_rms
    df["kind"] = df.design.map(design_kind)
    LV = dict(LEVELS, bernp=np.array([.5]))
    lv = df.kind.map(LV)
    df["varF"] = lv.map(np.var)
    df["EpIq"] = lv.map(lambda x: float((x * (1 - x)).mean()))
    bp = df.design.str.startswith("bern_p")
    if bp.any():
        q = df.loc[bp, "design"].str.replace("bern_p", "").astype(float) / 10
        df.loc[bp, "EpIq"] = q * (1 - q)
    df["unitlevel"] = df.design == "unit_U9"
    return df


def spread(df):
    c = df.groupby(KEYS + ["design"], dropna=False).agg(
        rho=("rho", "mean"), K=("n_clusters", "mean"), dbar=("dbar", "mean"), s_rms=("s_rms", "mean"), g1_sd=("g1_sd", "mean"),
        g1_ge90=("g1_ge90", "mean"), g1_le10=("g1_le10", "mean"), g1_range=("g1_range", "mean"), varF=("varF", "first"), EpIq=("EpIq", "first"),
        Lpop_L=("Lpop_L", "mean"), g12_corr=("g12_corr", "mean") if "g12_corr" in df else ("g1_sd", "size"), unitlevel=("unitlevel", "first")).reset_index()
    rho = np.where(c.unitlevel, 1.0 / np.maximum(c.K, 1), c.rho)
    c["sd_closed"] = np.sqrt(rho ** 2 * c.varF + c.EpIq / c.dbar)
    c["closed_over_exact"] = c.sd_closed / c.s_rms
    # idea-repo's finite-K form: sd(g) = sqrt(rho^2 Var_F(p) (K-1)/K + E[p(1-p)]/d)   (the variance of K cluster saturations, drawn with replacement, about their mean)
    c["sd_closed_K"] = np.sqrt(rho ** 2 * c.varF * np.where(c.unitlevel, 1.0, (c.K - 1) / np.maximum(c.K, 1)) + c.EpIq / c.dbar)
    c["closed_K_over_exact"] = c.sd_closed_K / c.s_rms
    c["share_extreme"] = c.g1_ge90 + c.g1_le10
    c.to_csv(f"{OUT}/{GRID}_spread.csv", index=False)
    return c


def plateau(sp):
    t = sp[sp.design.str.endswith(("U9", "U3", "Uext")) & ~sp.unitlevel].copy()
    t["plateau_pred"] = 1 / (t.rho ** 2 * t.varF)
    t["Z2"] = 1 / t.s_rms ** 2
    t["Lpop_over_Z2"] = t.Lpop_L / t.Z2
    t["Lpop_over_plateau"] = t.Lpop_L / t.plateau_pred
    t.to_csv(f"{OUT}/{GRID}_plateau.csv", index=False)
    return t


def add_oracle(err):
    """H9D: oracle-p Bernoulli control = the Bernoulli(p) design, p in {.1..9}, with the smallest |exact projection bias| of REG-L in the cell (uses the truth; labelled oracle)."""
    cand = err[err.design.str.startswith("bern") & (err.est == "L")].copy()
    cand["ab"] = cand.proj_bias.abs()
    k = KEYS + ["shape", "sigma"]
    pick = cand.loc[cand.groupby(k).ab.idxmin(), k + ["design"]].rename(columns={"design": "oracle_of"})
    o = err.merge(pick, on=k)
    o = o[o.design == o.oracle_of].assign(design="bern_oracle")
    o.to_csv(f"{OUT}/{GRID}_oracle_p.csv", index=False)
    return pd.concat([err, o.drop(columns="oracle_of")], ignore_index=True)


def vs_bern(err, base="bern", suffix=""):
    key = KEYS + ["shape", "sigma", "est"]
    b = err[err.design == base].set_index(key)[["nrmse", "bias", "sd", "rmse"]].rename(columns=lambda c: c + "_bern")
    m = err[(err.design != base) & ~err.design.str.startswith("bern_p")].join(b, on=key)
    m["bias_n"] = m.bias * m.nrmse / m.rmse
    m["bias_bern_n"] = m.bias_bern * m.nrmse_bern / m.rmse_bern
    m["abias_ratio"] = m.bias.abs() / m.bias_bern.abs().clip(lower=1e-6)
    m["nrmse_ratio"] = m.nrmse / m.nrmse_bern
    m["sd_ratio"] = m.sd / m.sd_bern
    m["class"] = np.where(m["shape"].isin(CLASS_A), "A", "B")
    m["bern_bias_over_sd"] = m.bias_bern.abs() / m.sd_bern
    m.to_csv(f"{OUT}/{GRID}_vs_bern{suffix}.csv", index=False)
    return m


def frontier_reject_projection(err, m, suffix=""):
    L = err[err.est == "L"].copy()
    L["class"] = np.where(L["shape"].isin(CLASS_A), "A", "B")
    L["abias_n"] = (L.bias * L.nrmse / L.rmse).abs()
    L["sd_n"] = L.sd * L.nrmse / L.rmse
    L["proj_gap_n"] = ((L.bias - L.proj_bias) * L.nrmse / L.rmse).abs()
    f = L.groupby(["fam", "k_nom", "rho_nom", "design", "class"], dropna=False).agg(
        abs_bias=("abias_n", "median"), sd=("sd_n", "median"), nrmse=("nrmse", "median"), cells=("nrmse", "size")).reset_index()
    if not suffix:
        f.to_csv(f"{OUT}/{GRID}_frontier.csv", index=False)
    pr = L.groupby(["fam", "design", "class"]).proj_gap_n.agg(median="median", q90=lambda x: x.quantile(.9), max="max").reset_index()
    if not suffix:
        pr.to_csv(f"{OUT}/{GRID}_projection.csv", index=False)
    # registered rejection rule: rho >= .8, K >= 30, Bernoulli bias/sd > 2
    r = m[(m.est == "L") & (m.fam == "sbm") & (m.rho_nom >= 0.8) & (m.k_nom >= 30) & (m.bern_bias_over_sd > 2)]
    rows = []
    for (kind, cls), s in r.groupby([r.design.map(design_kind), "class"]):
        rows.append(dict(design=kind, cls=cls, cells=len(s), share_better_rmse=float((s.nrmse_ratio < 1).mean()),
                         median_nrmse_ratio=float(s.nrmse_ratio.median()), median_abias_ratio=float(s.abias_ratio.median()),
                         share_bias_halved=float((s.abias_ratio <= 0.5).mean())))
    rj = pd.DataFrame(rows)
    rj.to_csv(f"{OUT}/{GRID}_reject{suffix}.csv", index=False)
    return f, pr, rj


def interval(df):
    d = df.copy()
    d["aerr"] = (d.tau_L - d.tau).abs()
    d["Mhat_hac"] = d.curv_Q.abs() + 2 * d.se_curv_Q
    d["Mhat_blk"] = d.curv_Q.abs() + 2 * d.get("se_curv_blk_Q", np.nan)
    d["Bfac"] = (d.p ** 2 + (1 - d.p) ** 2) / 2
    d["Mtrue"] = d["shape"].map({s: m_shape(s) for s in set(d["shape"])})
    d["Z_bin"] = pd.qcut(d.Z, 3, labels=["Z low", "Z mid", "Z high"])

    def fn(s):
        out = {}
        for vn, se, M in (("hac", s.se_hac_L, s.Mhat_hac), ("blk", s.get("se_blk_L", np.nan * s.aerr), s.Mhat_blk), ("hc", s.se_hc_L, s.Mhat_hac)):
            for nm, Mv in (("standard", 0.0 * s.Mtrue), ("plug1", M), ("oracle", s.Mtrue)):  # plug1 is NaN where no curvature SE was computed (Bernoulli rows)
                half = 1.96 * se + Mv * s.Bfac
                ok = half.notna()
                out[f"cov_{nm}_{vn}"] = float((s.aerr <= half + 1e-9 * s.scale)[ok].mean()) if ok.any() else np.nan
                out[f"half_{nm}_{vn}"] = float((half / s.scale).mean())
        return out
    pieces = []
    for by in (["fam", "design", "class"], ["fam", "v", "k_nom", "rho_nom", "design", "class"], ["class", "Z_bin"]):
        t = graph_bootstrap(d, fn, by, B=100)
        t["by"] = "+".join(by)
        pieces.append(t)
    out = pd.concat(pieces, ignore_index=True)
    out.to_csv(f"{OUT}/{GRID}_interval.csv", index=False)
    return out


def main(partial=False):
    df = prep(load_cache(GRID) if partial else load(GRID))
    sp = spread(df)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(sp[sp.fam == "sbm"].groupby(["rho_nom", "k_nom", "design"])[["rho", "K", "s_rms", "g1_sd", "sd_closed", "closed_over_exact", "closed_K_over_exact", "share_extreme"]].mean().round(3).to_string())
    plateau(sp)
    try:
        err = pd.read_csv(f"{OUT}/{GRID}_errors.csv")
    except FileNotFoundError:
        err = None
    if err is not None:
        if GRID == "H9D":
            err = add_oracle(err)
            m2 = vs_bern(err, "bern_oracle", "_oracle")
            print(frontier_reject_projection(err, m2, "_oracle")[2].round(3).to_string())
        m = vs_bern(err)
        f, pr, rj = frontier_reject_projection(err, m)
        print(rj.round(3).to_string())
        print(pr.round(4).to_string())
    iv = interval(df)
    cols = ["fam", "design", "class"] + [c for c in iv if c.startswith(("cov_", "half_")) and not c.endswith(("_lo", "_hi"))]
    print(iv[iv.by == "fam+design+class"][cols].round(3).to_string())


if __name__ == "__main__":
    main(partial="--partial" in sys.argv)
