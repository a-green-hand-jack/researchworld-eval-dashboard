"""P3 test: across-measure spread of the paired log-ratio to split-L2 against kappa. The decision rule is fixed in docs/P3_PREREGISTRATION.md (committed before the D=3 / D=10 kappa-family size runs); this script implements it.
Spread of a score in a cell = max - min over (Lebesgue, Fisher-Rao, Aitchison) of the mean paired log-ratio to split-L2 (ESS >= 100 filter in both regions, as in c2_summary.py).
Families (all use results/size/<cell>.parquet; kappa = 20 is the cell named D3 / D10 / base):
  D=3, D=10 (n_cal=500, s=1): kappa 5, 10, 20, 50, 100, 300 -> held-out (except the kappa=20 end, already read);   D=5 base (s=1): the same six kappas -> read, descriptive;
  D=5 s=0.5 / s=1.5 and D=5 misspecified (mis 0.5, 1.0): kappa 5/20/100 or 20/100 only -> descriptive (kappa=300 not run), ratio of the largest kappa to 20.
Unrestricted: ratio = spread(kappa=300) / spread(kappa=20); 'falls' if ratio <= 0.5 and the upper end of the 95% replicate-bootstrap interval < 1; 'does not fall' if ratio > 0.5; 'undecided' if ratio <= 0.5 and upper end >= 1; 'negligible' if spread(20) < 0.1.
Restricted: points with min_yhat >= m0 = 0.5/D, kappa range with kappa*m0 >= 5, ratio = spread(kappa_max)/spread(kappa_min) against 1.25*sqrt(kappa_min/kappa_max); 'undecided (too few points / ESS)' if < 200 qualifying pairs or kept < 0.5 anywhere in the range.
Outputs: results/claims/P3_spread.csv (every family x score x kappa x restriction), results/claims/P3_outcomes.csv (the rule applied)."""
import os, sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from c2_summary import load, MEAS
B = 2000; NEG = 0.1; MIN_PAIRS = 200; MIN_KEPT = 0.5
FAM = {}
for D, nm in ((3, "D3"), (10, "D10"), (5, "base")):
    FAM[f"D={D}, s=1"] = dict(D=D, cells={5: f"{nm}_n500_k5" if D != 5 else "kappa5", 10: f"{nm}_n500_k10" if D != 5 else "kappa10", 20: nm, 50: f"{nm}_n500_k50" if D != 5 else "kappa50",
                                           100: f"{nm}_n500_k100" if D != 5 else "kappa100", 300: f"{nm}_n500_k300" if D != 5 else "kappa300"}, held_out=(D != 5))
for D in (5,):
    FAM["D=5, s=0.5"] = dict(D=5, cells={5: "ks_k5_s0.5", 20: "s0.5", 100: "ks_k100_s0.5"}, held_out=False)
    FAM["D=5, s=1.5"] = dict(D=5, cells={5: "ks_k5_s1.5", 20: "s1.5", 100: "ks_k100_s1.5"}, held_out=False)
    FAM["D=5, mis=0.5"] = dict(D=5, cells={20: "mis0.5_kappa20", 100: "mis0.5_kappa100"}, held_out=False)
    FAM["D=5, mis=1.0"] = dict(D=5, cells={20: "mis1.0_kappa20", 100: "mis1.0_kappa100"}, held_out=False)
def rep_means(d, mask):
    out = {}
    for me in d.method.unique():
        g = d[(d.method == me) & mask.loc[d.index[d.method == me]]] if mask is not None else d[d.method == me]
        out[me] = {m: g.groupby("rep")["dlv_" + m].mean().dropna() for m in MEAS}
        out[me]["kept"] = {m: float(g["ok_" + m].mean()) if len(g) else np.nan for m in MEAS}; out[me]["n"] = int(len(g)); out[me]["nrep"] = g.rep.nunique()
    return out
def spread_of(per, rng=None):
    if rng is None: v = [per[m].mean() for m in MEAS]
    else: v = [per[m].iloc[rng.integers(0, len(per[m]), len(per[m]))].mean() for m in MEAS]
    return max(v) - min(v)
def boot_ratio(pa, pb, rng):           # ratio = spread(a) / spread(b); a, b: per-measure replicate means; independent resampling
    r = []
    for _ in range(B):
        sb = spread_of(pb, rng); r.append(spread_of(pa, rng) / sb if sb > 0 else np.nan)
    r = np.array(r); return np.nanpercentile(r, [2.5, 97.5])
if __name__ == "__main__":
    rng = np.random.default_rng(20261206); rows = []; outs = []
    data = {}
    for fam, f in FAM.items():
        D = f["D"]; m0 = 0.5 / D
        for k, c in f["cells"].items():
            if not os.path.exists(f"results/size/{c}.parquet"): continue
            if c not in data: data[c] = load(f"results/size/{c}.parquet")
            d = data[c]; rad = float(np.exp(np.log(np.clip(d[d.method == "split-L2"].vol_leb, 1e-300, None)).mean() / (D - 1)))
            for restr, mask in (("unrestricted", None), ("restricted", d.min_yhat >= m0)):
                rm = rep_means(d, mask)
                for me, per in rm.items():
                    if me == "split-L2": continue
                    ok = all(len(per[m]) > 1 for m in MEAS)
                    rows.append(dict(family=fam, cell=c, kappa=k, restriction=restr, method=me, spread=spread_of(per) if ok else np.nan, **{f"dlv_{m}": per[m].mean() for m in MEAS},
                                     **{f"frac_kept_{m}": per["kept"][m] for m in MEAS}, n_pairs=per["n"], n_reps=per["nrep"], radius_proxy_split_L2=rad, m0=m0 if restr == "restricted" else np.nan))
    S = pd.DataFrame(rows); S.to_csv("results/claims/P3_spread.csv", index=False)
    for fam, f in FAM.items():
        D = f["D"]; m0 = 0.5 / D; ks = sorted(f["cells"]); 
        for restr in ("unrestricted", "restricted"):
            if restr == "unrestricted": klo, khi = 20, (300 if 300 in ks else max(ks)); rule = 0.5; formal = (khi == 300)
            else:
                rng_k = [k for k in ks if k * m0 >= 5]
                if len(rng_k) < 2 or 300 not in ks: continue
                klo, khi = min(rng_k), max(rng_k); rule = 1.25 * np.sqrt(klo / khi); formal = True
            dlo, dhi = data.get(f["cells"].get(klo)), data.get(f["cells"].get(khi))
            if dlo is None or dhi is None: continue
            mlo = rep_means(dlo, None if restr == "unrestricted" else dlo.min_yhat >= m0); mhi = rep_means(dhi, None if restr == "unrestricted" else dhi.min_yhat >= m0)
            for me in mlo:
                if me == "split-L2": continue
                a, b = mhi[me], mlo[me]
                if not all(len(a[m]) > 1 and len(b[m]) > 1 for m in MEAS): out = "undefined (too few paired points)"; sa = sb = ratio = lo = hi = np.nan
                else:
                    sa, sb = spread_of(a), spread_of(b); ratio = sa / sb if sb > 0 else np.nan; lo, hi = boot_ratio(a, b, rng)
                    if restr == "restricted" and (min(mlo[me]["n"], mhi[me]["n"]) < MIN_PAIRS or np.nanmin(list(a["kept"].values()) + list(b["kept"].values())) < MIN_KEPT): out = "undecided (too few points or ESS filter)"
                    elif restr == "unrestricted" and sb < NEG: out = "negligible (spread at kappa=20 < 0.1)"
                    elif not formal: out = "descriptive (kappa=300 not run)"
                    elif ratio > rule: out = "does not fall"
                    elif hi < 1: out = "falls"
                    else: out = "undecided (interval reaches 1)"
                outs.append(dict(family=fam, restriction=restr, method=me, kappa_lo=klo, kappa_hi=khi, spread_lo=sb, spread_hi=sa, ratio=ratio, ci_lo=lo, ci_hi=hi, threshold=rule, outcome=out,
                                 held_out_family=f["held_out"], n_pairs_lo=mlo[me]["n"], n_pairs_hi=mhi[me]["n"], min_frac_kept=np.nanmin(list(a["kept"].values()) + list(b["kept"].values())), flag_kept_below_0_9=bool(np.nanmin(list(a["kept"].values()) + list(b["kept"].values())) < 0.9), m0=m0 if restr == "restricted" else np.nan))
    O = pd.DataFrame(outs); O.to_csv("results/claims/P3_outcomes.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); print(O.round(3).to_string())
