"""E7: data-only diagnostic and bias-aware interval (H6/H7).  w is calibrated on CAL, frozen, evaluated on E7."""
import os
import sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from analysis.summarize import load, load_cache

OUT = "results/tables"
Q_PRIMARY = 0.2
IN_CLASS = ["concave", "convex", "sig_in", "linear"]      # shapes the diagnostics can in principle see
OUT_CLASS = ["sig_out", "hop2"]                           # beyond-support threshold, omitted 2-hop


def prep(df):
    df = df.copy()
    df["err"] = df.tau_L - df.tau
    df["se"] = df.se_hac_L
    df["D1"] = df[f"diag_B_{Q_PRIMARY}"]                  # estimates tau - tau_hat_L
    df["D2"] = df.tau_C - df.tau_L
    df["D3"] = df.tau_Q - df.tau_L
    df["Dmax"] = np.maximum(df.D1.abs(), df.D2.abs())
    return df


def coverage(df, w, col="Dmax"):
    half = 1.96 * df.se + w * df[col]
    return (df.err.abs() <= half + 1e-6 * df.scale)      # tolerance: exact-fit cells (sigma=0, in-model) have err ~ 1e-16


def calibrate(cal, col="Dmax", target=0.95):
    lo, hi = 0.0, 20.0
    for _ in range(40):
        w = (lo + hi) / 2
        if coverage(cal, w, col).mean() < target:
            lo = w
        else:
            hi = w
    return hi


def cellsummary(df, keys):
    rows = []
    for k, s in df.groupby(keys):
        k = k if isinstance(k, tuple) else (k,)
        row = dict(zip(keys, k))
        row.update(bias=s.err.mean(), sd=s.err.std(ddof=0), se=np.sqrt((s.se ** 2).mean()),
                   D1=s.D1.mean(), D2=s.D2.mean(), D3=s.D3.mean(), Dmax=s.Dmax.mean(), Lpop=s.Lpop_L.mean(),
                   dbar=s.dbar.mean(), cov_std=float((s.err.abs() <= 1.96 * s.se).mean()), n_rep=len(s))
        rows.append(row)
    return pd.DataFrame(rows)


def main(partial=False):
    cal = prep(load("CAL"))
    ev = prep(load_cache("E7") if partial else load("E7"))
    res = {}
    for col in ("Dmax", "D1", "D2"):
        d = cal[col].abs() if col != "Dmax" else cal[col]
        c2 = cal.assign(_d=d)
        res[col] = calibrate(c2, "_d")
    print("calibrated w (CAL, 95% pooled coverage):", {k: round(v, 3) for k, v in res.items()})
    w = res["Dmax"]
    # post hoc (deviation log): conservative calibrations -- the weight every CAL cell needs for 95% coverage within the cell
    keys_cal = ["fam", "v", "p_", "shape", "sigma"]
    wc = np.array([calibrate(s.assign(_d=s.Dmax), "_d") for _, s in cal.groupby(keys_cal)])
    wcal = {"pooled (registered)": w, "cell-90th-pct (post hoc)": float(np.quantile(wc, 0.9)), "cell-max (post hoc)": float(wc.max())}
    print("calibrated w:", {k: round(v, 3) for k, v in wcal.items()})
    keys = ["fam", "v", "p_", "shape", "sigma"]
    cs = cellsummary(ev, keys)
    cs["abs_bias"] = cs.bias.abs()
    # coverage of the standard and the bias-aware interval, pooled by shape class
    ev["cov_std"] = ev.err.abs() <= 1.96 * ev.se + 1e-6 * ev.scale
    ev["half_std"] = 1.96 * ev.se
    ev["half_std_over_scale"] = ev.half_std / ev.scale      # scale is 2 or 2.5 by shape
    ev["class"] = np.where(ev["shape"].isin(IN_CLASS), "in-class", "out-of-class")
    rows = []
    for nm, wv in wcal.items():
        e2 = ev.assign(cov_ba=coverage(ev, wv), half_ba=1.96 * ev.se + wv * ev.Dmax)
        e2["half_ba_over_scale"] = e2.half_ba / e2.scale
        t = e2.groupby(["class", "shape", "sigma"]).agg(cov_std=("cov_std", "mean"), cov_ba=("cov_ba", "mean"),
                                                         half_std=("half_std", "mean"), half_ba=("half_ba", "mean"),
                                                         half_std_over_scale=("half_std_over_scale", "mean"), half_ba_over_scale=("half_ba_over_scale", "mean"),
                                                         n=("err", "size")).reset_index()
        t["calibration"], t["w"] = nm, wv
        rows.append(t)
    covtab = pd.concat(rows, ignore_index=True)
    cs.to_csv(f"{OUT}/E7_cells.csv", index=False)
    covtab.to_csv(f"{OUT}/E7_coverage.csv", index=False)
    # cell-level rank correlation of each diagnostic with |bias|
    rk = {}
    for nm, col in (("D1 extrapolation validation", "D1"), ("D2 |C-L|", "D2"), ("D3 |Q-L|", "D3"), ("Dmax", "Dmax"),
                    ("leverage Lpop", "Lpop"), ("dbar (graph only)", "dbar")):
        x = cs[col].abs() if col not in ("Lpop", "dbar", "Dmax") else cs[col]
        rk[nm] = spearmanr(x, cs.abs_bias)[0]
    rk = pd.Series(rk, name="spearman")
    rk.index.name = "score"
    rk.to_csv(f"{OUT}/E7_rank.csv")
    print(rk.round(3))
    # flag precision/recall (declared rule: flag if |D| > 0.25 se; event: |bias| > 0.5 se)
    cs["event"] = cs.abs_bias > 0.5 * cs.se
    for nm, col in (("Dmax", "Dmax"), ("D1", "D1"), ("D2", "D2")):
        flag = (cs[col].abs() > 0.25 * cs.se)
        tp = (flag & cs.event).sum()
        print(nm, "flag precision", round(tp / max(flag.sum(), 1), 3), "recall", round(tp / max(cs.event.sum(), 1), 3),
              "n_event", int(cs.event.sum()), "n_cells", len(cs))
    pd.set_option("display.width", 200)
    print(covtab.round(3).to_string())
    return cs, covtab


if __name__ == "__main__":
    main(partial=len(sys.argv) > 1)
