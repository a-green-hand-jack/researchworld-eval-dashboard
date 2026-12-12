"""OLLB E2: (a) summary per (board, rule, Bsig); (b) R4 contrast (with per-m median ratio and family-cluster CI; flat = mean of the 37 sub-tasks, hier = the board's official hierarchical mean) m=6 vs m=37: paired log of the breadth ratio (rule/mean) per target;
(c) value of granularity: depth(free)/depth(bundled) per rule.  Usage: analyze_e2_olb.py E2_OLB_CSV OUT_PREFIX
Targets with B*=0 on a board are excluded from that board's comparisons. Breadth fractions k/m; depth per task = depth/m.
Clusters: family of the target (organisation of the submission); incumbents are not recorded in E2, so a single clustering is used."""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb.families import olb_family
from ltb.stats import cluster_boot

d = pd.read_csv(sys.argv[1]); out = sys.argv[2]
d["kf"] = d.kstar / d.m; d["dpt"] = d.depth_min / d.m; d["fam"] = d.target.map(olb_family); d["ok"] = d.feas.astype(bool) & (d.bstar_sig > 0)
summ = d[d.bstar_sig > 0].groupby(["board", "rule", "Bsig"]).agg(n=("feas", "size"), feas=("feas", "mean"), kf_med=("kf", "median"),
        dpt_med=("dpt", "median"), bstar_med=("bstar_sig", "median")).reset_index()
summ.to_csv(out + "_summary.csv", index=False)
P = d.pivot_table(index=["target", "Bsig"], columns=["board", "rule"], values=["kstar", "depth_min", "m"], aggfunc="first")
ok = d.pivot_table(index=["target", "Bsig"], columns=["board", "rule"], values="ok", aggfunc="first")
rows = []
def get(v, b, r): return P[(v, b, r)] if (v, b, r) in P.columns else None
for rule in ["median", "min", "plurality", "borda", "copeland"]:
    for mean_b, tag in [("fine_free", "flat"), ("fine_free_hmean", "hier")]:
        for B in sorted(d.Bsig.unique()):
            try:
                k6r, k6m = P[("kstar", "olb6", rule)], P[("kstar", "olb6", "mean")]
                kr, km = P[("kstar", "fine_free", rule)], P[("kstar", mean_b, "mean")]
                oks = ok[("olb6", rule)] & ok[("olb6", "mean")] & ok[("fine_free", rule)] & ok[(mean_b, "mean")]
            except KeyError: continue
            idx = [i for i in P.index if i[1] == B and oks[i] and k6m[i] > 0 and km[i] > 0 and k6r[i] > 0 and kr[i] > 0]
            if len(idx) < 8: continue
            lr = np.array([np.log((kr[i] / km[i]) / (k6r[i] / k6m[i])) for i in idx]); fam = [olb_family(i[0]) for i in idx]
            mu, lo, hi = cluster_boot(lr, fam, np.mean, n=2000)
            q6 = np.array([k6r[i] / k6m[i] for i in idx]); q37 = np.array([kr[i] / km[i] for i in idx])
            c6 = cluster_boot(q6, fam, np.median, n=2000); c37 = cluster_boot(q37, fam, np.median, n=2000)
            rows.append(dict(rule=rule, mean_variant=tag, Bsig=B, n=len(idx), logratio_change_m6_to_m37=mu, lo=lo, hi=hi, excludes0=bool(lo > 0 or hi < 0),
                             ratio_m6=c6[0], ratio_m6_lo=c6[1], ratio_m6_hi=c6[2], ratio_m37=c37[0], ratio_m37_lo=c37[1], ratio_m37_hi=c37[2]))
pd.DataFrame(rows).to_csv(out + "_R4.csv", index=False)
vg = []
for rule in ["borda", "median", "min", "plurality"]:
    for B in sorted(d.Bsig.unique()):
        try: f, b = P[("depth_min", "fine_free", rule)], P[("depth_min", "fine_bundled", rule)]; oks = ok[("fine_free", rule)] & ok[("fine_bundled", rule)]
        except KeyError: continue
        idx = [i for i in P.index if i[1] == B and oks[i] and f[i] > 0 and b[i] > 0]
        if len(idx) < 8: continue
        lr = np.array([np.log(f[i] / b[i]) for i in idx]); mu, lo, hi = cluster_boot(lr, [olb_family(i[0]) for i in idx], np.mean, n=2000)
        vg.append(dict(rule=rule, Bsig=B, n=len(idx), n_frac_feasible_both=len(idx) / ok[("fine_free", rule)].xs(B, level=1).sum(), mean_log_free_over_bundled=mu, lo=lo, hi=hi))
pd.DataFrame(vg).to_csv(out + "_granularity.csv", index=False)
print(summ.round(2).to_string()); print(pd.DataFrame(rows).round(3).to_string()); print(pd.DataFrame(vg).round(3).to_string())
