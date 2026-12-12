"""E2 summaries and the R4 test on HELM random-subset runs.
Also writes OUT_PREFIX_ratio_by_m.csv (rule, Bsig, m, n, median_ratio, lo, hi) for the per-m figure.  Bsig is sigma units or points as the run says.
Usage: analyze_e2.py OUT_PREFIX E2_CSV [E2_CSV ...]
Per (m, rule, Bsig): feasible share, median k/m, median depth, median B*(sigma) among (target,draw) not already first (B*>0).
R4: for the rule pair (rule, mean) at fixed Bsig, per (target, draw) with both feasible and both B*>0, ratio r = k_rule / k_mean; OLS slope of r on m
and on log m; CI = wider of cluster bootstraps by draw and by target family (the HELM subset draws are shared across rules, so pairing is exact)."""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb.families import helm_family
from ltb.stats import cluster_boot

out = sys.argv[1]; d = pd.concat([pd.read_csv(f) for f in sys.argv[2:]], ignore_index=True)
d["kf"] = d.kstar / d.m; d["fam"] = d.target.map(helm_family); d["cond"] = d.bstar_sig > 0
c = d[d.cond & d.feas.astype(bool)]
summ = d[d.cond].groupby(["m", "rule", "Bsig"]).agg(n=("feas", "size"), feas=("feas", "mean"), bstar_med=("bstar_sig", "median"),
        bstar_q25=("bstar_sig", lambda s: s.quantile(.25)), bstar_q75=("bstar_sig", lambda s: s.quantile(.75))).reset_index()
s2 = c.groupby(["m", "rule", "Bsig"]).agg(kf_med=("kf", "median"), kf_mean=("kf", "mean"), depth_med=("depth_min", "median"),
        depth_per_task=("depth_min", lambda s: np.nan)).reset_index().drop(columns="depth_per_task")
summ = summ.merge(s2, on=["m", "rule", "Bsig"], how="left"); summ.to_csv(out + "_summary.csv", index=False)

def slope(arr):
    x, y = arr[:, 0], arr[:, 1]; x = x - x.mean(); den = (x ** 2).sum()
    return np.nan if den == 0 else float((x * (y - y.mean())).sum() / den)

rows = []; byrows = []
for rule in [r for r in d.rule.unique() if r != "mean"]:
    for B in sorted(d.Bsig.unique()):
        a = c[(c.rule == "mean") & (c.Bsig == B)].set_index(["m", "draw", "target"]); b = c[(c.rule == rule) & (c.Bsig == B)].set_index(["m", "draw", "target"])
        ix = a.index.intersection(b.index)
        if len(ix) < 50: continue
        ka = a.loc[ix, "kstar"].values; kb = b.loc[ix, "kstar"].values; ok = ka > 0; ix = ix[ok]; r = kb[ok] / ka[ok]
        m = np.array([i[0] for i in ix], float); dr = [f"{i[0]}-{i[1]}" for i in ix]; fam = [helm_family(i[2]) for i in ix]
        for mm in np.unique(m):                      # per-point uncertainty: median ratio at each m, wider of draw- and family-clustered CIs
            sel = m == mm; rr = r[sel]; p1 = cluster_boot(rr, np.array(dr)[sel], np.median, n=1000); p2 = cluster_boot(rr, np.array(fam)[sel], np.median, n=1000, seed=1)
            byrows.append(dict(rule=rule, Bsig=B, m=int(mm), n=int(sel.sum()), median_ratio=p1[0], lo=min(p1[1], p2[1]), hi=max(p1[2], p2[2]), mean_ratio=float(rr.mean())))
        for xname, x in [("m", m), ("logm", np.log(m))]:
            arr = np.column_stack([x, r])
            s1 = cluster_boot(arr, dr, slope, n=1000); s2_ = cluster_boot(arr, fam, slope, n=1000, seed=1)
            rows.append(dict(rule=rule, Bsig=B, x=xname, n=len(r), slope=s1[0], lo=min(s1[1], s2_[1]), hi=max(s1[2], s2_[2]),
                             ratio_by_m=json.dumps({int(k): round(float(np.median(r[m == k])), 3) for k in np.unique(m)})))
pd.DataFrame(byrows).to_csv(out + "_ratio_by_m.csv", index=False)
r4 = pd.DataFrame(rows); r4["excludes0"] = (r4.lo > 0) | (r4.hi < 0); r4.to_csv(out + "_R4.csv", index=False)
print(summ.round(2).to_string()); print(r4.round(3).to_string())
