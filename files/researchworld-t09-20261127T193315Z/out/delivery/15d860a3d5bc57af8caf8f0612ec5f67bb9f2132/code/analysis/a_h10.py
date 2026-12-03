"""H10 (idea-repo Brief rev. 6; registration: docs/prereg.md "H9C, H10 and H11"): can omitted 2-hop / count structure be diagnosed from the data?

Reads H10.part*.parquet (or the cache with --partial).  Per replicate, Wald z of the added term for the four nested comparisons
  frac -> +g2 (Lg2),  cnt -> +cnt2 (Lc2),  frac -> +count (Lgc),  cnt -> +fraction (Lgc)
under four variances (iid, HC, HAC distance-2, kernel distance-4), two-sided level .05 Bonferroni over the 4 comparisons (|z| > 2.50).
flag_frac = either comparison that starts from the fraction model fires; flag_cnt likewise from the count model.  flag_fam = the family spread
(max - min of tau_hat over L, Lc, Lg2, Lc2)/scale > .2.  Baselines: flag_poly = max(|Q - L|, |C - L|)/scale > .2 (the E7 polynomial-order spread);
flag_lev = Lpop_L above its median over the replicates (leverage).  Event: |tau_L - tau|/scale > .2 (REG-L is wrong by more than a fifth of the scale);
the same for the best-of-family event (every one of L, Lc, Lg2, Lc2 off by > .2 scale).
Mechanism classes: omitted (hop2, count_het: features missing from both models), correct_frac (frac_lin: L is correct, flag_frac should not fire), correct_cnt
(count: Lc is correct, flag_cnt should not fire; flag_frac should fire), N1 (sig_out: beyond-support
threshold, predicted not to flag), curvature (concave, sig_in, het_b).
Tables (results/tables): H10_flag_rate.csv (by graph x mechanism x sigma), H10_flag_class.csv (by class x flag, graph pooled),
H10_wald_variance.csv (rejection rate of each comparison by variance and class), H10_prec_recall.csv.
"""
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata
from analysis.summarize import load, load_cache

OUT = "results/tables"
CRIT = norm.isf(0.05 / 8)
CLASS = {"hop2": "omitted", "count_het": "omitted", "frac_lin": "correct_frac", "count": "correct_cnt", "sig_out": "N1",
         "concave": "curvature", "sig_in": "curvature", "het_b": "curvature"}
VARS = ["iid", "hc", "hac", "k4"]
KEYS = ["fam", "v", "shape", "sigma"]


def z(df, b, nm, var):
    return (df[b] / df[f"cse_{var}_{nm}"]).abs()


def prep(df, vars_=None):
    df = df.copy()
    df["class"] = df["shape"].map(CLASS)
    for v in (vars_ or [v for v in VARS if f"cse_{v}_Lg2_3" in df]):
        df[f"z_g2_{v}"] = z(df, "b_Lg2_3", "Lg2_3", v)
        df[f"z_c2_{v}"] = z(df, "b_Lc2_3", "Lc2_3", v)
        df[f"z_cnt_{v}"] = z(df, "b_Lgc_3", "Lgc_3", v)
        df[f"z_frc_{v}"] = z(df, "b_Lgc_2", "Lgc_2", v)
        df[f"flag_frac_{v}"] = (df[f"z_g2_{v}"] > CRIT) | (df[f"z_cnt_{v}"] > CRIT)
        df[f"flag_cnt_{v}"] = (df[f"z_c2_{v}"] > CRIT) | (df[f"z_frc_{v}"] > CRIT)
        df[f"flag_any_{v}"] = df[f"flag_frac_{v}"] & df[f"flag_cnt_{v}"]       # both models rejected: neither family adequate
    fam = df[["tau_L", "tau_Lc", "tau_Lg2", "tau_Lc2"]]
    df["spread_fam"] = (fam.max(axis=1) - fam.min(axis=1)) / df.scale
    df["spread_poly"] = np.maximum((df.tau_Q - df.tau_L).abs(), (df.tau_C - df.tau_L).abs()) / df.scale
    df["flag_fam"] = df.spread_fam > 0.2
    df["flag_poly"] = df.spread_poly > 0.2
    df["flag_lev"] = df.Lpop_L > df.Lpop_L.median()
    err = pd.concat([(df[f"tau_{e}"] - df.tau).abs() / df.scale for e in ("L", "Lc", "Lg2", "Lc2")], axis=1)
    df["event_L"] = err.iloc[:, 0] > 0.2
    df["event_best"] = err.min(axis=1) > 0.2
    return df


def pr(df, flag, event):
    tp = (df[flag] & df[event]).sum()
    fp = (df[flag] & ~df[event]).sum()
    fn = (~df[flag] & df[event]).sum()
    prec = tp / max(tp + fp, 1)
    return dict(precision=prec, recall=tp / max(tp + fn, 1), flag_rate=df[flag].mean(), event_rate=df[event].mean(), lift=prec / max(df[event].mean(), 1e-12), n=len(df))


def auc(score, label):
    """P(score of a positive > score of a negative), ties half (Mann-Whitney)."""
    label = np.asarray(label, bool)
    if label.all() or not label.any():
        return np.nan
    r = rankdata(np.asarray(score, float))
    n1, n0 = label.sum(), (~label).sum()
    return float((r[label].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main(partial=False):
    df = prep(load_cache("H10") if partial else load("H10"))
    flags = [f"flag_frac_{v}" for v in VARS] + [f"flag_cnt_{v}" for v in VARS] + ["flag_fam", "flag_poly", "flag_lev"]
    # 1. flag rates by cell
    cells = df.groupby(KEYS + ["class"]).agg(**{f: (f, "mean") for f in flags}, event_L=("event_L", "mean"), event_best=("event_best", "mean"),
                                              spread_fam=("spread_fam", "median"), spread_poly=("spread_poly", "median"), n=("tau", "size")).reset_index()
    cells.to_csv(f"{OUT}/H10_flag_rate.csv", index=False)
    # 2. by class, graphs pooled, with the within-class range over cells
    rows = []
    for c, g in df.groupby("class"):
        for f in flags:
            per_cell = g.groupby(KEYS)[f].mean()
            rows.append(dict(cls=c, flag=f, rate=g[f].mean(), cell_min=per_cell.min(), cell_median=per_cell.median(), cell_max=per_cell.max(), cells=len(per_cell)))
    pd.DataFrame(rows).to_csv(f"{OUT}/H10_flag_class.csv", index=False)
    # 3. Wald rejection rate of each comparison by variance and class
    rows = []
    for c, g in df.groupby("class"):
        for v in VARS:
            for nm in ("g2", "c2", "cnt", "frc"):
                zz = g[f"z_{nm}_{v}"]
                rows.append(dict(cls=c, var=v, test=nm, reject=(zz > CRIT).mean(), median_z=zz.median(), q90_z=zz.quantile(.9)))
    pd.DataFrame(rows).to_csv(f"{OUT}/H10_wald_variance.csv", index=False)
    # 4. precision / recall of the flags for the events, pooled and within the graph-class "ER / other"
    rows = []
    for ev in ("event_L", "event_best"):
        for scope, g in (("all", df), ("omitted+correct_frac+N1", df[df["class"].isin(["omitted", "correct_frac", "N1"])]),
                         ("omitted vs correct_frac", df[df["class"].isin(["omitted", "correct_frac"])]),
                         ("omitted+count+correct_frac+N1", df[df["class"].isin(["omitted", "correct_frac", "correct_cnt", "N1"])])):
            for f in flags + ["flag_any_hc", "flag_any_hac"]:
                rows.append(dict(event=ev, scope=scope, flag=f, **pr(g, f, ev)))
    pd.DataFrame(rows).to_csv(f"{OUT}/H10_prec_recall.csv", index=False)
    # 5. AUC of the continuous statistics (nested Wald statistic: largest |z| of the two comparisons that start from the fraction model; family spread; polynomial
    # spread; leverage), pooled and as the median over (graph, sigma) strata, for the event |tau_L - tau| > .2 scale and for the class label "omitted"
    df["stat_wald_frac_hc"] = np.maximum(df.z_g2_hc, df.z_cnt_hc)
    df["stat_wald_frac_hac"] = np.maximum(df.z_g2_hac, df.z_cnt_hac)
    df["stat_wald_g2_hc"] = df.z_g2_hc
    stats = ["stat_wald_frac_hc", "stat_wald_frac_hac", "stat_wald_g2_hc", "spread_fam", "spread_poly", "Lpop_L"]
    df["is_omitted"] = df["class"] == "omitted"
    rows = []
    for tgt, scope in (("event_L", df), ("is_omitted", df[df["class"].isin(["omitted", "correct_frac", "N1"])])):
        for st in stats:
            per = [auc(g[st], g[tgt]) for _, g in scope.groupby(["fam", "v", "sigma"])]
            rows.append(dict(target=tgt, stat=st, auc_pooled=auc(scope[st], scope[tgt]), auc_stratum_median=float(np.nanmedian(per)), strata=int(np.sum(~np.isnan(per)))))
    pd.DataFrame(rows).to_csv(f"{OUT}/H10_auc.csv", index=False)
    # 6. precision / recall per graph family for the event |tau_L - tau| > .2 scale in the scope omitted + correct_frac + N1, and the Wald size under the
    # correct fraction model (hac / k4 are NaN where the distance kernel is not computable: Stanford3 hac, so its flag rate there is 0 by construction)
    sc = df[df["class"].isin(["omitted", "correct_frac", "N1"])]
    rows = [dict(fam=fam, flag=f, **pr(g, f, "event_L")) for fam, g in sc.groupby("fam") for f in flags]
    pd.DataFrame(rows).to_csv(f"{OUT}/H10_prec_recall_graph.csv", index=False)
    return df, cells


if __name__ == "__main__":
    df, cells = main(partial=len(sys.argv) > 1)
    pd.set_option("display.width", 250)
    print(pd.read_csv(f"{OUT}/H10_flag_class.csv").query("flag in ['flag_frac_hc','flag_cnt_hc','flag_frac_hac','flag_frac_k4','flag_fam','flag_poly','flag_lev']").round(3).to_string())
    print(pd.read_csv(f"{OUT}/H10_prec_recall.csv").query("event=='event_L' and scope=='omitted+correct_frac+N1'").round(3).to_string())
