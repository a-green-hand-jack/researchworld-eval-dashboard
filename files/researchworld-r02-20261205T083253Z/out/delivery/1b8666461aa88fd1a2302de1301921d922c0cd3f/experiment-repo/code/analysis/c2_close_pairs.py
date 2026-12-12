"""C2 flip counts among *close* pairs (idea-repo#11 / experiment-repo#8; story-repo experiment-repo#9 item 2).
A pair is two methods (m1, m2) in one cell; its paired log-volume ratio under measure a is r_a = mean over replicates of mean over points of (dlv_a(m1) - dlv_a(m2)),
dlv = paired log-ratio to split-L2, so a pair "vs split-L2" is m2 = split-L2 (r_a = dlv_a(m1), the C2_size.csv numbers) and any other pair is a pairwise comparison of two methods on the same points.
Pair types: vs_L2 (9 pairs per cell), among_scores (the 10 pairs among split-TV/Hel/KL/Ait/LNL2), other (the 26 pairs with HPD-Dir, ellipsoid or a Mondrian method).
Close under cut c: min(|r_a|, |r_b|) <= c for the two measures a, b being compared (idea-repo's definition: "under at least one measure"); the variant 'both' requires max(|r_a|, |r_b|) <= c.
Cuts 0.2, 0.4 (idea-repo's), 0.8. A flip is as in c2_flips.py (point_both, point_one, ci_sign, ci_margin; margin 0.1), the CI being a t-interval over replicates of the mean paired difference.
Synthetic = the 19 distinct cells of the C2 grid (ks_k20_s0.5 / ks_k20_s1.5 repeat s0.5 / s1.5), real = 5 runs. Filter 'kept>=0.9': both measures keep >= 90% of the paired points after the ESS >= 100 filter.
Outputs: results/claims/C2_close_pairs.csv (one row per data x cell x pair x measure pair), C2_close_flip_counts.csv (aggregates), C2_close_rows_by_cell.csv (vs split-L2, Lebesgue-Aitchison, cut 0.4)."""
import glob, os, itertools, sys
import numpy as np, pandas as pd
from scipy.stats import t as tdist
sys.path.insert(0, os.path.dirname(__file__)); from c2_summary import load, MEAS
MARGIN = 0.1; KEEP = 0.9; CUTS = (0.2, 0.4, 0.8)
MP = (("leb", "ait"), ("leb", "fr"), ("fr", "ait"))
SPLIT = ("split-TV", "split-Hel", "split-KL", "split-Ait", "split-LNL2")
def ptype(m1, m2):
    if m2 == "split-L2": return "vs_L2"
    return "among_scores" if m1 in SPLIT and m2 in SPLIT else "other"
def cell_pairs(d, data, cell):
    key = ["rep", "pt" if "pt" in d else "item"]
    piv = {m: d.pivot_table(index=key, columns="method", values="dlv_" + m, dropna=False) for m in MEAS}      # NaN where the ESS filter removed the pair
    ex = d.assign(_o=1.0).pivot_table(index=key, columns="method", values="_o", dropna=False).notna()        # (rep, point) rows that exist (pivot_table(dropna=False) also adds the rep x point cross product)
    meths = [x for x in piv["leb"].columns if x != "split-L2"]
    rows = []
    for m1, m2 in [(a, "split-L2") for a in meths] + list(itertools.combinations(meths, 2)):
        r = dict(data=data, cell=cell, m1=m1, m2=m2, ptype=ptype(m1, m2))
        for m in MEAS:
            x = piv[m][m1] - piv[m][m2]; per = x.groupby(level="rep").mean().dropna(); n = len(per)
            mu = per.mean(); se = per.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan; h = tdist.ppf(0.975, n - 1) * se if n > 1 else np.nan
            r.update({f"r_{m}": mu, f"lo_{m}": mu - h, f"hi_{m}": mu + h, f"kept_{m}": float(x.notna().sum() / (ex[m1] & ex[m2]).sum())})
        rows.append(r)
    return rows
def flips(d, a, b):
    x, y = d[f"r_{a}"], d[f"r_{b}"]; opp = np.sign(x) != np.sign(y)
    out = dict(point_both=opp & (x.abs() > MARGIN) & (y.abs() > MARGIN), point_one=opp & ((x.abs() > MARGIN) | (y.abs() > MARGIN)),
               ci_sign=((d[f"lo_{a}"] > 0) & (d[f"hi_{b}"] < 0)) | ((d[f"hi_{a}"] < 0) & (d[f"lo_{b}"] > 0)),
               ci_margin=((d[f"lo_{a}"] > MARGIN) & (d[f"hi_{b}"] < -MARGIN)) | ((d[f"hi_{a}"] < -MARGIN) & (d[f"lo_{b}"] > MARGIN)))
    return out
if __name__ == "__main__":
    allrows = []
    for data, pat in (("synthetic", "results/size/*.parquet"), ("real", "results/size_real/*.parquet")):
        for f in sorted(glob.glob(pat)):
            cell = os.path.basename(f)[:-8]
            if data == "synthetic" and (cell in ("ks_k20_s0.5", "ks_k20_s1.5") or cell.startswith(("D3_n500_k", "D10_n500_k"))): continue
            allrows += cell_pairs(load(f), data, cell)
    P = pd.DataFrame(allrows); recs = []
    for a, b in MP:
        ok = P[f"r_{a}"].notna() & P[f"r_{b}"].notna(); fl = flips(P, a, b)
        kept = (P[f"kept_{a}"] >= KEEP) & (P[f"kept_{b}"] >= KEEP)
        mn = np.minimum(P[f"r_{a}"].abs(), P[f"r_{b}"].abs()); mx = np.maximum(P[f"r_{a}"].abs(), P[f"r_{b}"].abs())
        for k, v in fl.items(): P[f"flip_{a}_{b}_{k}"] = v & ok
        P[f"ok_{a}_{b}"] = ok; P[f"kept_{a}_{b}"] = kept & ok; P[f"minabs_{a}_{b}"] = mn; P[f"maxabs_{a}_{b}"] = mx
        for how in ("one", "both"):
            for c in CUTS:
                close = ok & ((mn <= c) if how == "one" else (mx <= c))
                for flt, msk in (("none", ok), ("kept>=0.9", ok & kept)):
                    for (data, pt), g in P.groupby(["data", "ptype"]):
                        gi = g.index
                        for k in fl:
                            recs.append(dict(data=data, pair_type=pt, measures=f"{a}-{b}", definition=k, filter=flt, close_def=f"{how} measure(s) <= cut", cut=c,
                                             n_rows=int(msk[gi].sum()), n_close=int((close & msk)[gi].sum()), n_flips_all=int((fl[k] & msk)[gi].sum()), n_flips_close=int((fl[k] & close & msk)[gi].sum())))
    A = pd.DataFrame(recs); A.to_csv("results/claims/C2_close_flip_counts.csv", index=False)
    P.to_csv("results/claims/C2_close_pairs.csv", index=False)
    v = P[(P.ptype == "vs_L2") & P["ok_leb_ait"]].copy(); v["close_0.4"] = v["minabs_leb_ait"] <= 0.4
    bc = v.groupby(["data", "cell"]).agg(n_rows=("m1", "size"), n_close=("close_0.4", "sum"), flips_point_both=("flip_leb_ait_point_both", "sum"), flips_ci_margin=("flip_leb_ait_ci_margin", "sum")).reset_index()
    bc["flips_point_both_close"] = v[v["close_0.4"]].groupby(["data", "cell"])["flip_leb_ait_point_both"].sum().reindex(pd.MultiIndex.from_frame(bc[["data", "cell"]])).fillna(0).values
    bc["flips_ci_margin_close"] = v[v["close_0.4"]].groupby(["data", "cell"])["flip_leb_ait_ci_margin"].sum().reindex(pd.MultiIndex.from_frame(bc[["data", "cell"]])).fillna(0).values
    bc.to_csv("results/claims/C2_close_rows_by_cell.csv", index=False)
    # per method pair (Lebesgue vs Aitchison), filter none: rows, close rows (cut 0.4, one measure), flips by definition
    pm = P[P["ok_leb_ait"]].assign(close=lambda x: x["minabs_leb_ait"] <= 0.4)
    pp = pm.groupby(["data", "m1", "m2", "ptype"]).agg(n_rows=("cell", "size"), n_close=("close", "sum"), **{f"flips_{k}": (f"flip_leb_ait_{k}", "sum") for k in ("point_both", "point_one", "ci_sign", "ci_margin")}).reset_index()
    pp.to_csv("results/claims/C2_close_pair_methods.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    s = A[(A.cut == 0.4) & (A.close_def.str.startswith("one")) & (A["filter"] == "none") & (A.measures == "leb-ait")]
    print(s.drop(columns=["measures", "filter", "close_def", "cut"]).to_string())
