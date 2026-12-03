"""E7 (idea-repo `Preregistration` page): curvature-rule bias-aware interval and data-only diagnostic scores.

Rules fixed on that page:
  M_hat = |c_hat| + 2 SE(c_hat) with c_hat = 2 x (quadratic coefficient of REG-Q), SE by network-HAC;
  B(M, p) = M (p^2 + (1-p)^2) / 2;  interval tau_L +- (1.96 se_hac_L + B(M_hat, p)); sensitivities M x 0.5, x 2.
  primary score diagI_0.75 (REG-L fitted below the 0.75 g-quantile, error scaled to the corner); sensitivities 0.6, 0.9.
  flag threshold theta = 3 x median of the primary score over correctly specified cells (linear response, no 2-hop);
  event |tau_hat - tau| > 0.2 scale; precision / recall at theta, theta/2, 2 theta.
  Spearman (cell level) of each score with |error|, and partial Spearman given the leverage L.
  Coverage / width reported for (A) shapes inside the assumed class and (B) violating it.
Own additions (declared in docs/prereg.md): range of tau_hat over {REG-L, REG-Q, REG-C}.
"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, rankdata
from analysis.summarize import load, graph_bootstrap

OUT = "results/tables"
IN_CLASS = ["concave", "convex", "sig_in", "linear"]
CORRECT = ["linear"]


def prep(df):
    df = df.copy()
    df["err"] = df.tau_L - df.tau
    df["aerr"] = df.err.abs()
    df["se"] = df.se_hac_L
    df["Mhat"] = df.curv_Q.abs() + 2 * df.se_curv_Q
    df["Bfac"] = (df.p ** 2 + (1 - df.p) ** 2) / 2
    df["range"] = df[["tau_L", "tau_Q", "tau_C"]].max(1) - df[["tau_L", "tau_Q", "tau_C"]].min(1)
    df["class"] = np.where(df["shape"].isin(IN_CLASS), "A in-class", "B out-of-class")
    return df


def partial_spearman(x, y, z):
    rx, ry, rz = (rankdata(v) for v in (x, y, z))
    def res(a, b):
        A = np.c_[np.ones(len(b)), b]
        return a - A @ np.linalg.lstsq(A, a, rcond=None)[0]
    return float(np.corrcoef(res(rx, rz), res(ry, rz))[0, 1])


def main():
    df = prep(load("E7"))
    keys = ["fam", "v", "p_", "shape", "sigma"]
    # --- interval: coverage and mean half-width by class x shape x sigma, graph-bootstrap CIs
    def cov_fn(mult):
        def fn(s):
            half = 1.96 * s.se + mult * s.Mhat * s.Bfac
            return dict(cov=float((s.aerr <= half + 1e-9 * s.scale).mean()), half_over_scale=float((half / s.scale).mean()))
        return fn
    rows = []
    for nm, mult in (("standard", 0.0), ("curv_x0.5", 0.5), ("curv_x1", 1.0), ("curv_x2", 2.0)):
        t = graph_bootstrap(df, cov_fn(mult), ["class", "shape", "sigma"], B=200)
        t["interval"] = nm
        rows.append(t)
    pd.concat(rows).to_csv(f"{OUT}/E7_idea_coverage.csv", index=False)
    pooled = []
    for nm, mult in (("standard", 0.0), ("curv_x0.5", 0.5), ("curv_x1", 1.0), ("curv_x2", 2.0)):
        t = graph_bootstrap(df, cov_fn(mult), ["class"], B=200)
        t["interval"] = nm
        pooled.append(t)
    pooled = pd.concat(pooled)
    pooled.to_csv(f"{OUT}/E7_idea_coverage_pooled.csv", index=False)
    print(pooled.round(3).to_string())
    # --- cell-level scores
    cs = df.groupby(keys).agg(aerr=("aerr", "mean"), se=("se", "mean"), scale=("scale", "mean"), L=("Lpop_L", "mean"),
                              dbar=("dbar", "mean"), I60=("diagI_0.6", "mean"), I75=("diagI_0.75", "mean"),
                              I90=("diagI_0.9", "mean"), D1=("diag_B_0.2", lambda x: x.abs().mean()),
                              rng=("range", "mean"), Mhat=("Mhat", "mean"), n=("err", "size")).reset_index()
    cs["curvB"] = cs.Mhat * ((cs.p_ ** 2 + (1 - cs.p_) ** 2) / 2)
    rk = []
    for nm in ("I75", "I60", "I90", "D1", "rng", "curvB", "L", "dbar"):
        rk.append(dict(score=nm, spearman=spearmanr(cs[nm], cs.aerr)[0],
                       partial_given_L=partial_spearman(cs[nm].to_numpy(), cs.aerr.to_numpy(), cs.L.to_numpy()) if nm != "L" else np.nan))
    rk = pd.DataFrame(rk)
    rk.to_csv(f"{OUT}/E7_idea_rank.csv", index=False)
    print(rk.round(3).to_string())
    # --- flags: replicate level, event |err| > 0.2 scale
    theta = 3 * df[df["shape"].isin(CORRECT)]["diagI_0.75"].median()
    ev = df.aerr > 0.2 * df.scale
    out = []
    for mult in (0.5, 1, 2):
        flag = df["diagI_0.75"] > mult * theta
        tp = (flag & ev).sum()
        out.append(dict(theta_mult=mult, theta=mult * theta, precision=tp / max(flag.sum(), 1), recall=tp / max(ev.sum(), 1),
                        n_event=int(ev.sum()), n=len(df), flagged=int(flag.sum())))
    fl = pd.DataFrame(out)
    fl.to_csv(f"{OUT}/E7_idea_flag.csv", index=False)
    print(fl.round(3).to_string())
    return rk, fl, pooled


if __name__ == "__main__":
    main()
