"""R1, R2 and the paired cross-rule price ratio from an E1 CSV.
Usage: analyze_e1.py E1_CSV OUT_PREFIX --family helm|olb [--top 30] [--ref mean] [--rules ...]
Targets: official top-N not already first under the rules compared.  Clusters: incumbent (the reference rule's leader) and family;
reported CIs are the wider of the two cluster bootstraps.  R1 breadth is k/m with infeasible plans counted as infinite (variant 'inf')
or dropped (variant 'both-feasible')."""
import sys, os, argparse, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ltb.families import helm_family, olb_family
from ltb.stats import wide_ci

ap = argparse.ArgumentParser(); ap.add_argument("csv"); ap.add_argument("out"); ap.add_argument("--family", default="helm")
ap.add_argument("--top", type=int, default=30); ap.add_argument("--ref", default="mean"); ap.add_argument("--m", type=int, default=0)
args = ap.parse_args()
d = pd.read_csv(args.csv); fam = helm_family if args.family == "helm" else (lambda s: olb_family(s))
rules = list(d.rule.unique()); top = d[d.off_rank <= args.top]
first = top[top.own_rank == 1].groupby("target").rule.apply(set)
tg = sorted(set(top.target) - set(first.index))                      # not first under any rule
dd = top[top.target.isin(tg)].copy(); dd["inf"] = ~dd.feas.astype(bool)
assert args.m > 0, "--m (number of tasks on the board) is required"
Bs = sorted(dd.B.unique()); res = {"n_targets": len(tg), "targets_dropped_first_under_some_rule": sorted(first.index)}
lead = dd[dd.rule == args.ref].drop_duplicates("target").set_index("target").leader
cl_inc = lambda ts: [lead[t] for t in ts]; cl_fam = lambda ts: [fam(t) for t in ts]
ref = dd[dd.rule == args.ref].drop_duplicates("target").set_index("target")
B0 = float(ref.bstar.median()); res["B0_median_bstar_ref"] = B0
tab = []
for rule in [r for r in ["median", "plurality", "copeland"] if r in rules]:
    for B in [b for b in Bs if b >= B0]:
        a = dd[(dd.rule == args.ref) & (dd.B == B)].set_index("target"); b = dd[(dd.rule == rule) & (dd.B == B)].set_index("target")
        ts = sorted(a.index)
        for variant in ["inf", "both-feasible"]:
            kk = []
            for t in ts:
                ka = a.kstar[t] if a.feas[t] else np.inf; kb = b.kstar[t] if b.feas[t] else np.inf
                if variant == "both-feasible" and not (a.feas[t] and b.feas[t]): continue
                kk.append((t, ka, kb))
            if not kk: continue
            T = [x[0] for x in kk]; ka = np.array([x[1] for x in kk]); kb = np.array([x[2] for x in kk])
            more = (kb > ka).astype(float); diff = np.where(np.isfinite(kb - ka), kb - ka, np.nan) / args.m
            p, pl, ph = wide_ci(more, cl_inc(T), cl_fam(T))
            fin = np.isfinite(diff)
            if fin.sum() > 2:
                dm, dl, dh = wide_ci(diff[fin], [cl_inc(T)[i] for i in np.nonzero(fin)[0]], [cl_fam(T)[i] for i in np.nonzero(fin)[0]])
            else: dm = dl = dh = np.nan
            verdict = "infeasible-for-rule (breadth infinite)" if (p == 1 and not np.isfinite(dl)) else "supported" if p >= .8 and (dl > 0 or dh < 0) else "partial" if p >= .6 and (dl > 0 or dh < 0) else "failed"
            tab.append(dict(rule=rule, B=B, variant=variant, n=len(T), p_more_breadth=p, p_lo=pl, p_hi=ph, mean_diff_k_over_m=dm, d_lo=dl, d_hi=dh,
                            verdict_R1=verdict))
pd.DataFrame(tab).to_csv(args.out + "_R1.csv", index=False)
# R2: share of targets for which each rule has strictly the lowest depth at B (infeasible = inf)
r2 = []
for B in Bs:
    x = dd[dd.B == B].assign(dep=lambda z: np.where(z.feas, z.depth_min, np.inf)).pivot(index="target", columns="rule", values="dep")
    w = x.idxmin(axis=1); share = w.value_counts(normalize=True)
    for r in x.columns: r2.append(dict(B=B, rule=r, share_lowest=float(share.get(r, 0)), n=len(x)))
pd.DataFrame(r2).to_csv(args.out + "_R2.csv", index=False)
# paired log depth ratio vs ref
rat = []
for rule in rules:
    if rule == args.ref: continue
    for B in Bs:
        a = dd[(dd.rule == args.ref) & (dd.B == B)].set_index("target"); b = dd[(dd.rule == rule) & (dd.B == B)].set_index("target")
        ts = [t for t in a.index if a.feas[t] and b.feas[t] and a.depth_min[t] > 0 and b.depth_min[t] > 0]
        if len(ts) < 5: continue
        lr = np.array([np.log(b.depth_min[t] / a.depth_min[t]) for t in ts])
        mu, lo, hi = wide_ci(lr, cl_inc(ts), cl_fam(ts))
        rat.append(dict(rule=rule, ref=args.ref, B=B, n=len(ts), n_feas_frac=len(ts) / len(a), mean_log_ratio=mu, lo=lo, hi=hi, sd=lr.std(ddof=1)))
pd.DataFrame(rat).to_csv(args.out + "_ratio.csv", index=False)
json.dump(res, open(args.out + "_meta.json", "w"), indent=1)
print(json.dumps(res)); print(pd.DataFrame(tab).round(3).to_string()); print(pd.DataFrame(r2).query("B in [20,100]").round(2).to_string()); print(pd.DataFrame(rat).round(2).to_string())
