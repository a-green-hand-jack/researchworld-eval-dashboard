"""C2 ranking flips between measures under explicit definitions (story-repo#7), overall and by distance-to-boundary tercile, with and without the ESS filter.
A *row* is a (cell, method) pair of a non-L2 method with its paired log-volume ratio to split-L2 under two measures (a, b); a *flip* between a and b is one of
  point_both : sign(dlv_a) != sign(dlv_b) and |dlv_a| > 0.1 and |dlv_b| > 0.1                     (point estimates; the one the story asked for)
  point_one  : sign(dlv_a) != sign(dlv_b) and max(|dlv_a|, |dlv_b|) > 0.1                          (looser; the `disagree_*` columns of C2_reach_vs_flip.csv)
  ci_sign    : the 95% intervals of dlv_a and dlv_b exclude 0 on opposite sides                    (no margin)
  ci_margin  : the 95% intervals lie beyond +-0.1 on opposite sides                                (the strict `flip_leb_vs_ait` of C2_size.csv)
Filters: 'none' (every row whose two ratios are defined) and 'kept>=0.9' (both measures keep >= 90% of their (replicate, point) pairs after the ESS >= 100 filter; `frac_kept_*`).
Strata: all points; terciles of the predicted minimum component (near-boundary = lowest tercile first, mid, interior).
Synthetic rows count each configuration once (s0.5/s1.5 duplicate ks_k20_s0.5/ks_k20_s1.5).
Outputs: results/claims/C2_flip_counts.csv, results/claims/C2_ess_filter_rows.csv (every row where the ESS filter removes some pairs: `frac_kept_*` < 1)."""
import numpy as np, pandas as pd
MARGIN = 0.1; KEEP = 0.9
PAIRS = (("leb", "ait"), ("leb", "fr"), ("fr", "ait"))
def dedupe(d):
    return d.sort_values("cell", key=lambda c: c.str.startswith("ks_")).drop_duplicates(["D", "kappa", "s", "mis", "law", "het", "count_m", "n_cal", "alpha", "method", "stratum"])
def flips(d, a, b, how):
    x, y = d[f"dlv_{a}"], d[f"dlv_{b}"]; ok = x.notna() & y.notna(); opp = np.sign(x) != np.sign(y)
    if how == "point_both": f = opp & (x.abs() > MARGIN) & (y.abs() > MARGIN)
    elif how == "point_one": f = opp & ((x.abs() > MARGIN) | (y.abs() > MARGIN))
    elif how == "ci_sign": f = ((d[f"dlv_{a}_lo"] > 0) & (d[f"dlv_{b}_hi"] < 0)) | ((d[f"dlv_{a}_hi"] < 0) & (d[f"dlv_{b}_lo"] > 0))
    else: f = ((d[f"dlv_{a}_lo"] > MARGIN) & (d[f"dlv_{b}_hi"] < -MARGIN)) | ((d[f"dlv_{a}_hi"] < -MARGIN) & (d[f"dlv_{b}_lo"] > MARGIN))
    return ok, ok & f
rows = []; removed = []
for data, fa, fb in (("synthetic", "results/claims/C2_size.csv", "results/claims/C2_size_by_distance_tercile.csv"), ("real", "results/claims/C2_size_real.csv", "results/claims/C2_size_real_by_distance_tercile.csv")):
    d = pd.concat([pd.read_csv(fa), pd.read_csv(fb)]); d = d[d.method != "split-L2"]
    if data == "synthetic": d = dedupe(d)
    for st in ("all", "near-boundary", "mid", "interior"):
        s = d[d.stratum == st]
        for a, b in PAIRS:
            for how in ("point_both", "point_one", "ci_sign", "ci_margin"):
                ok, f = flips(s, a, b, how); kept = (s[f"frac_kept_{a}"] >= KEEP) & (s[f"frac_kept_{b}"] >= KEEP)
                for flt, m in (("none", ok), (f"kept>={KEEP}", ok & kept)):
                    rows.append(dict(data=data, stratum=st, measures=f"{a}-{b}", definition=how, filter=flt, n_rows=int(m.sum()), n_flips=int((f & m).sum()),
                                     n_rows_total=len(s), n_rows_undefined_or_removed=int(len(s) - m.sum())))
    r = d[(d.stratum == "all") & ((d.frac_kept_leb < 1) | (d.frac_kept_fr < 1) | (d.frac_kept_ait < 1))]
    cols = ["cell", "method", "frac_kept_leb", "frac_kept_fr", "frac_kept_ait", "ess_leb_median", "ess_fr_median", "ess_ait_median", "dlv_leb", "dlv_fr", "dlv_ait"]
    removed.append(r[cols].assign(data=data))
    # by tercile too
    rt = d[(d.stratum != "all") & ((d.frac_kept_leb < 1) | (d.frac_kept_fr < 1) | (d.frac_kept_ait < 1))]
    removed.append(rt[["stratum"] + cols].assign(data=data))
out = pd.DataFrame(rows); out.to_csv("results/claims/C2_flip_counts.csv", index=False)
rem = pd.concat(removed); rem["stratum"] = rem["stratum"].fillna("all"); rem.to_csv("results/claims/C2_ess_filter_rows.csv", index=False)
pd.set_option("display.width", 250)
print(out[(out.stratum == "all") & out.measures.eq("leb-ait")].to_string())
print(out[out.measures.eq("leb-ait") & out.definition.isin(["point_both", "ci_margin", "ci_sign"]) & (out.filter == "none")].to_string())
print(rem.groupby(["data", "stratum"]).size())
