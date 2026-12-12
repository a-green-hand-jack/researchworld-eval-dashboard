"""P3 follow-up test (rule fixed in docs/P3_PREREGISTRATION_2.md, committed before the runs): absolute across-measure spread at the largest kappa on the restricted set.
Data: results/size/P3R_D{3,5,10}_k{kappa}.parquet from code/experiments/run_p3r.py (restricted-set test points only, replicates 1000-1099, proposal version 2, N = 100,000).
Spread of a score in a cell = max - min over (Lebesgue, Fisher-Rao, Aitchison) of the mean paired log-ratio to split-L2 (pairs with ESS < 100 in either region dropped). Interval: 95% percentile bootstrap, 2000 resamples of
the replicates (the same resampled replicates for the three measures; the two cells of a difference are resampled independently).
'D=10 ext' = docs/P3_PREREGISTRATION_3.md (kappa 300 -> 3000). Primary outcome at kappa_max: 'small' if the upper end of the interval <= 0.1 (the flip margin); 'not small' if the lower end > 0.1; otherwise 'undecided (interval contains 0.1)'; 'undecided (too few points or ESS filter)' if
< 200 pairs or a kept fraction < 0.5 under any measure in either cell. Secondary: 'falls' if the interval of spread(kappa_min) - spread(kappa_max) is above 0; 'rises' if below 0; otherwise 'no change detected'.
The ratio spread(kappa_max)/spread(kappa_min) and the old threshold 1.25 sqrt(kappa_min/kappa_max) are reported, not used for an outcome.
usage: python code/analysis/p3_abs.py [--dir results/size] -> results/claims/P3_abs.csv (cell x score), results/claims/P3_abs_outcomes.csv (rule applied)"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); from c2_summary import load, MEAS
B = 2000; SMALL = 0.1; MIN_PAIRS = 200; MIN_KEPT = 0.5
FAM = {"D=3": (3, (50, 100, 300)), "D=5": (5, (50, 100, 300)), "D=10": (10, (100, 300)), "D=10 ext": (10, (300, 1000, 3000))}   # kappa range = kappa * 0.5/D >= 5, as in docs/P3_PREREGISTRATION.md
def cell_name(D, k): return f"P3R_D{D}_k{k}"
def rep_matrix(g):
    """(replicates x 3) matrix of per-replicate means of the paired log-ratio (NaN where a replicate has no kept pair under that measure)"""
    return np.column_stack([g.groupby("rep")["dlv_" + m].mean().reindex(sorted(g.rep.unique())).values for m in MEAS])
def spread(M, idx=None):
    X = M if idx is None else M[idx]; v = np.nanmean(X, 0); return np.nanmax(v) - np.nanmin(v)
def boot(M, rng): return np.array([spread(M, rng.integers(0, len(M), len(M))) for _ in range(B)])
if __name__ == "__main__":
    d_ = "results/size"; rng = np.random.default_rng(20261207); rows = []; outs = []; mats = {}
    for fam, (D, ks) in FAM.items():
        for k in ks:
            f = f"{d_}/{cell_name(D, k)}.parquet"
            if not os.path.exists(f): continue
            d = load(f)
            for me, g in d.groupby("method"):
                if me == "split-L2": continue
                M = rep_matrix(g); mats[(fam, k, me)] = (M, int(len(g)), {m: float(g["ok_" + m].mean()) for m in MEAS})
                bs = boot(M, rng); lo, hi = np.percentile(bs, [2.5, 97.5]); mats[(fam, k, me)] += (bs,)
                rows.append(dict(family=fam, kappa=k, method=me, spread=spread(M), ci_lo=lo, ci_hi=hi, **{f"dlv_{m}": float(np.nanmean(M[:, j])) for j, m in enumerate(MEAS)},
                                 **{f"frac_kept_{m}": mats[(fam, k, me)][2][m] for m in MEAS}, n_pairs=mats[(fam, k, me)][1], n_reps=len(M)))
    S = pd.DataFrame(rows); S.to_csv("results/claims/P3_abs.csv", index=False)
    for fam, (D, ks) in FAM.items():
        klo, khi = min(ks), max(ks)
        for me in sorted({m for (fa, k, m) in mats if fa == fam}):
            if (fam, klo, me) not in mats or (fam, khi, me) not in mats: continue
            Ml, nl, kl, bl = mats[(fam, klo, me)]; Mh, nh, kh, bh = mats[(fam, khi, me)]; sl, sh = spread(Ml), spread(Mh)
            lo, hi = np.percentile(bh, [2.5, 97.5]); dlo, dhi = np.percentile(bl - rng.permutation(bh), [2.5, 97.5])   # independent cells: pair the two bootstrap distributions in random order
            kept = min(list(kl.values()) + list(kh.values()))
            if min(nl, nh) < MIN_PAIRS or kept < MIN_KEPT: out = "undecided (too few points or ESS filter)"
            elif hi <= SMALL: out = "small"
            elif lo > SMALL: out = "not small"
            else: out = "undecided (interval contains 0.1)"
            trend = "undetermined (too few points or ESS filter)" if min(nl, nh) < MIN_PAIRS or kept < MIN_KEPT else ("falls" if dlo > 0 else "rises" if dhi < 0 else "no change detected")
            outs.append(dict(family=fam, method=me, kappa_lo=klo, kappa_hi=khi, spread_lo=sl, spread_hi=sh, ci_hi_lo=np.percentile(bl, 2.5), ci_hi_hi=np.percentile(bl, 97.5), ci_lo=lo, ci_up=hi, outcome=out,
                             diff=sl - sh, diff_lo=dlo, diff_hi=dhi, trend=trend, ratio=sh / sl if sl > 0 else np.nan, old_threshold=1.25 * np.sqrt(klo / khi), n_pairs_lo=nl, n_pairs_hi=nh, min_frac_kept=kept, flag_kept_below_0_9=bool(kept < 0.9)))
    O = pd.DataFrame(outs); O.to_csv("results/claims/P3_abs_outcomes.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); print(O.drop(columns=["ci_hi_lo", "ci_hi_hi"]).round(3).to_string())
