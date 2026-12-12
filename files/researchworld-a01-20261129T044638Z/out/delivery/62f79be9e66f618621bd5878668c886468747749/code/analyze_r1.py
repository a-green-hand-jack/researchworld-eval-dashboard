"""R1 (pre-registered): do median / plurality / Copeland need strictly more breadth than the mean family at B = median B* of the mean family?
Usage: analyze_r1.py R1DIR OUTDIR.  p = share of top-30 targets with K_rule > K_ref (strict, inf counts as larger); CI of the paired
difference in breadth fraction (K_rule - K_ref)/m by cluster bootstrap over families.  Verdict: supported p>=.8 & CI>0; partial .6<=p<.8 & CI>0; else failed."""
import sys, os, glob
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of

r1dir, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
M = {"helm": 57, "olb_norm": 6, "olb_sub": 40, "olb_raw": 6}
FAM = ["mean", "zmean", "geo"]
rows = []
for f in sorted(glob.glob(f"{r1dir}/r1_*.csv")):
    mode = "common" if f.endswith("_common.csv") else "own"
    D = pd.read_csv(f); b = D.board.iloc[0]; m = M[b]
    D = D[(D.official_rank >= 2)]
    D["family"] = [family_of(b, t) for t in D.target]
    for mult in sorted(D.mult.unique()):
        d = D[D.mult == mult]
        K = d.pivot_table(index="target", columns="rule", values="K", aggfunc="first")
        fam = d.drop_duplicates("target").set_index("target").family.reindex(K.index).values
        K = K.replace(np.inf, 1e6)                           # infeasible = needs more than every feasible plan
        feas_rule = {r: float((K[r] < 1e6).mean()) for r in K}      # share of targets for which the rule can reach first place at all under this cap
        refs = {"mean_family_median": K[FAM].median(axis=1), "mean_family_max": K[FAM].max(axis=1), "mean_only": K["mean"]}
        for rule in ["median", "min", "plural", "borda", "copeland"]:
            if rule not in K: continue
            for rn, ref in refs.items():
                gt = (K[rule] > ref).values.astype(float); eq = (K[rule] == ref).values.astype(float)
                diff = ((K[rule].clip(upper=m) - ref.clip(upper=m)) / m).values
                p, plo, phi = cluster_boot(gt, fam, np.mean); dm, dlo, dhi = cluster_boot(diff, fam, np.mean)
                verdict = "supported" if (p >= .8 and dlo > 0) else "partial" if (p >= .6 and dlo > 0) else "failed"
                both = ((K[rule] < 1e6) & (ref < 1e6)).values
                cond = (K[rule][both] > ref[both]).mean() if both.any() else np.nan
                rows.append(dict(mode=mode, n_both_feasible=int(both.sum()), share_more_given_feasible=float(cond), board=b, B0=d.B0.iloc[0], mult=mult, rule=rule, ref=rn, n=len(K), share_more=p, share_more_lo=plo, share_more_hi=phi,
                                 share_equal=eq.mean(), share_infeasible=float((d[d.rule == rule].K == np.inf).mean()), feasible_ref=float((ref < 1e6).mean()), feasible_rule=feas_rule[rule], mean_diff_frac=dm, diff_lo=dlo, diff_hi=dhi, verdict=verdict))
pd.DataFrame(rows).to_csv(f"{outdir}/r1_verdicts.csv", index=False)
print(pd.DataFrame(rows).query("ref=='mean_family_median'")[["mode", "board", "mult", "rule", "share_more", "share_equal", "share_infeasible", "mean_diff_frac", "diff_lo", "diff_hi", "verdict"]].to_string())
