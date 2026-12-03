"""E7 interval and score checks added by idea-repo (Brief rev. 5, request 3).

 (a) coverage and half-width side by side for: standard HAC interval, registered curvature rule (plug-in M_hat x 1),
     fixed-M oracle interval (M = sup |h''| of the true exposure response; 0 for linear and omitted-2-hop shapes), by class
     A (in-class) / B (violating) and by bins of Z_rms = 1/s_rms and n_eff = n / (1 + dbar + dbar^2);
 (b) SE(c_hat) of the network-HAC estimator against the measured sd of c_hat at sigma = 0 (design variance only);
 (c) quadratic-scaling variant of the primary score |e_tail| (dist/gap)^2 against the registered |e_tail| dist/gap, with
     calibration of |tau_L - tau| / scale on score / scale (slope, intercept, R^2, Spearman), by class.
     (c) needs the columns diagE/G/D_{q}_{hi,lo} written by the current bench.py (E7 rerun).
"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from analysis.summarize import load, graph_bootstrap
from netsim.outcomes import Mech, shape_map

OUT = "results/tables"
IN_CLASS = ["concave", "convex", "sig_in", "linear"]
SHAPES = {"concave": dict(kappa=0.8, shape="sat", lam=4.0), "convex": dict(kappa=0.8, shape="sat", lam=-4.0),
          "sig_in": dict(kappa=1.0, shape="sig", theta=0.5, width=0.10), "sig_out": dict(kappa=1.0, shape="sig", theta=0.85, width=0.05),
          "hop2": dict(kappa=0.0), "linear": dict(kappa=0.0)}


def m_true(shape, gamma=1.0):
    """sup over g in [0,1] of |h''(g)| of the exposure response h = gamma[(1-kappa) g + kappa s(g)] (numerical)."""
    sh = SHAPES[shape]
    if sh["kappa"] == 0:
        return 0.0
    m = Mech(**sh)
    g = np.linspace(0, 1, 40001)
    h = (1 - m.kappa) * g + m.kappa * shape_map(g, m)
    d2 = np.diff(h, 2) / (g[1] - g[0]) ** 2
    return float(gamma * np.abs(d2).max())


def prep(df):
    df = df.copy()
    df["aerr"] = (df.tau_L - df.tau).abs()
    df["Mhat"] = df.curv_Q.abs() + 2 * df.se_curv_Q
    df["Bfac"] = (df.p ** 2 + (1 - df.p) ** 2) / 2
    df["Mtrue"] = df["shape"].map({s: m_true(s) for s in SHAPES})
    df["Z"] = 1 / df.s_rms
    df["neff"] = df.n / (1 + df.dbar + df.dbar ** 2)
    df["class"] = np.where(df["shape"].isin(IN_CLASS), "A in-class", "B out-of-class")
    return df


def interval_table(df):
    def fn(s):
        out = {}
        for nm, M in (("standard", 0 * s.Mhat), ("plugin_x1", s.Mhat), ("oracle_M", s.Mtrue)):
            half = 1.96 * s.se_hac_L + M * s.Bfac
            out[f"cov_{nm}"] = float((s.aerr <= half + 1e-9 * s.scale).mean())
            out[f"half_{nm}"] = float((half / s.scale).mean())
        return out
    pieces = []
    for by in (["class"], ["class", "shape", "sigma"]):
        t = graph_bootstrap(df, fn, by, B=200)
        t["by"] = "+".join(by)
        pieces.append(t)
    # bins of Z and n_eff (cell-level covariates, terciles over the grid)
    d = df.copy()
    d["Z_bin"] = pd.qcut(d.Z, 3, labels=["Z low", "Z mid", "Z high"])
    d["neff_bin"] = pd.qcut(d.neff, 3, labels=["neff low", "neff mid", "neff high"])
    for by in (["class", "Z_bin"], ["class", "neff_bin"]):
        t = graph_bootstrap(d, fn, by, B=200)
        t["by"] = "+".join(by)
        pieces.append(t)
    out = pd.concat(pieces, ignore_index=True)
    out.to_csv(f"{OUT}/E7_checks_interval.csv", index=False)
    return out


def se_curv_table(df):
    d = df[df.sigma == 0]
    rows = []
    for key, s in d.groupby(["fam", "v", "p_", "shape"]):
        sd_tot = float(s.curv_Q.std(ddof=0))
        sd_w = float(np.sqrt(s.groupby("g").curv_Q.var(ddof=0).mean()))
        se = float(s.se_curv_Q.mean())
        rows.append(dict(zip(["fam", "v", "p_", "shape"], key), se_mean=se, sd_total=sd_tot, sd_within_graph=sd_w,
                         ratio_se_over_sd_within=se / sd_w if sd_w > 0 else np.nan, ratio_se_over_sd_total=se / sd_tot if sd_tot > 0 else np.nan,
                         c_hat_mean=float(s.curv_Q.mean()), Z=float((1 / s.s_rms).mean()), neff=float(s.neff.mean())))
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/E7_checks_se_curv.csv", index=False)
    return t


def score_table(df):
    if "diagE_0.75_hi" not in df:
        return None
    rows = []
    for q in (0.6, 0.75, 0.9):
        lin = sum(df[f"diagE_{q}_{s}"].abs() * df[f"diagD_{q}_{s}"] / df[f"diagG_{q}_{s}"] for s in ("hi", "lo"))
        quad = sum(df[f"diagE_{q}_{s}"].abs() * (df[f"diagD_{q}_{s}"] / df[f"diagG_{q}_{s}"]) ** 2 for s in ("hi", "lo"))
        df[f"S_lin_{q}"], df[f"S_quad_{q}"] = lin, quad
    # the registered score as stored (diagI) must equal the recomputed linear score
    chk = float((df["diagI_0.75"] - df["S_lin_0.75"]).abs().max())
    keys = ["fam", "v", "p_", "shape", "sigma"]
    cols = ["scale", "aerr"] + [f"S_{nm}_{q}" for nm in ("lin", "quad") for q in (0.6, 0.75, 0.9)]
    cell = df.groupby(keys + ["class"])[cols].mean().reset_index()      # cell means: the unit the registered score is judged on
    for level, d0 in (("replicate", df), ("cell", cell)):
        for cls, s0 in list(d0.groupby("class")) + [("all", d0)]:
            for q in (0.6, 0.75, 0.9):
                for nm in ("lin", "quad"):
                    x = (s0[f"S_{nm}_{q}"] / s0.scale).to_numpy()
                    y = (s0.aerr / s0.scale).to_numpy()
                    A = np.c_[np.ones(len(x)), x]
                    (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
                    r2 = 1 - ((y - A @ [a, b]) ** 2).sum() / ((y - y.mean()) ** 2).sum()
                    rows.append(dict(level=level, cls=cls, q=q, score=nm, intercept=a, slope=b, r2=r2, spearman=spearmanr(x, y)[0],
                                     n=len(x), recompute_check=chk))
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/E7_checks_score.csv", index=False)
    return t


def main():
    df = prep(load("E7"))
    it = interval_table(df)
    st = se_curv_table(df)
    sc = score_table(df)
    pd.set_option("display.width", 250)
    print(it[it.by == "class"].round(3).to_string())
    print(it[it.by.str.contains("Z_bin|neff_bin")].round(3).to_string())
    print(st.groupby("shape")[["ratio_se_over_sd_within", "ratio_se_over_sd_total"]].median().round(2).to_string())
    if sc is not None:
        print(sc.round(3).to_string())


if __name__ == "__main__":
    main()
