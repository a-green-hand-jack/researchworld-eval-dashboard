"""Paired comparisons of the rules on a COMMON target set, under four cost models, and the agreement of the rule ordering
across data sets / ceilings / cost models.   Usage: python analyze.py RESULTS_DIR
Common target set: the models at positions 2..31 of the ranking by the (unweighted) mean (helm: 30 models of 79; olb: 30 of 4576).
Cost models: linear (points), quad (sum of squared points, exact), fixed1 / fixed5 (points + 1 resp. 5 points per touched task,
minimised over the number of tasks k on the frontier grid -> an upper bound on the exact optimum for helm, exact for olb m=6).
Outputs summary/paired_rules.csv, summary/paired_costs_*.csv (linear cost matrix target x rule), summary/paired_spearman.csv, summary/rule_order_agreement.csv, summary/breadth_frac.csv"""
import sys, os, glob, itertools
import numpy as np, pandas as pd
from scipy.stats import kendalltau

R = sys.argv[1]; OUT = os.path.join(R, "summary"); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1)
NTOP = 30; B = 2000
M = {"helm": 57, "olb": 6}

def cost_matrix(ds, cap, model):
    d = pd.read_csv(os.path.join(R, f"main_{ds}_{cap}.csv"))
    ref = d[(d.rule == "mean") & (d.init_rank >= 2) & (d.init_rank <= NTOP + 1)]
    tg = set(ref.target)
    d = d[d.target.isin(tg)].copy()
    if model == "linear":
        d["c"] = d.cost
    elif model == "quad":
        q = pd.read_csv(os.path.join(R, "parts", f"quad_{ds}_{cap}.csv"))
        d = d.merge(q[["rule", "target", "cost2"]], on=["rule", "target"], how="left")
        d["c"] = np.where(d.cost <= 0, 0.0, d.cost2)
        d.loc[~d.feasible, "c"] = np.inf
    else:
        f = {"fixed1": 1.0, "fixed5": 5.0}[model]
        fr = pd.read_csv(os.path.join(R, f"frontier_{ds}_{cap}.csv"))
        fr = fr[fr.feasible]; fr = fr.assign(c=fr.cost + f * fr.k)
        best = fr.groupby(["rule", "target"]).c.min().rename("cf").reset_index()
        d = d.merge(best, on=["rule", "target"], how="left")
        d["c"] = np.where(d.cost <= 0, 0.0, d.cf)
        d.loc[~d.feasible, "c"] = np.inf
        d.loc[d.c.isna() & d.feasible, "c"] = np.nan        # frontier not computed (geo with a non-common ceiling)
    d = d[~d.unsolved]
    X = d.pivot_table(index="target", columns="rule", values="c", aggfunc="first", dropna=False)
    X = X.reindex(sorted(tg))
    # the sweep skips a rule's own winner (already first, cost 0): a (rule, target) with no row at all costs 0
    have = d.groupby("rule").target.apply(set)
    for r in X.columns:
        miss = [t for t in X.index if t not in have.get(r, set())]
        assert all(1 + 0 == 1 for _ in miss) and len(miss) <= 1, (ds, cap, r, miss)
        X.loc[miss, r] = 0.0
    return X

rows, order, spear = [], {}, []
for ds in ["helm", "olb"]:
    for f in sorted(glob.glob(os.path.join(R, f"main_{ds}_*.csv"))):
        cap = os.path.basename(f)[len(f"main_{ds}_"):-4]
        for model in ["linear", "quad", "fixed1", "fixed5"]:
            try: X = cost_matrix(ds, cap, model)
            except FileNotFoundError: continue
            X = X.dropna(axis=1, how="any") if X.isna().any().any() else X
            X = X.drop(columns=[c for c in ["pooled"] if c in X.columns])        # pooled exists on helm only
            ranks = X.rank(axis=1, method="min")
            cheapest = X.eq(X.min(axis=1), axis=0)
            idx = rng.integers(0, len(X), size=(B, len(X)))
            Xf = X.replace(np.inf, np.nan)
            for r in X.columns:
                sh = cheapest[r].values[idx].mean(1); mr = ranks[r].values[idx].mean(1)
                med = np.nanmedian(Xf[r].values[idx], axis=1)
                rows.append(dict(dataset=ds, cap=cap, cost_model=model, rule=r, n_targets=len(X),
                                 share_cheapest=cheapest[r].mean(), share_cheapest_lo=np.quantile(sh, .025), share_cheapest_hi=np.quantile(sh, .975),
                                 mean_cost_rank=ranks[r].mean(), rank_lo=np.quantile(mr, .025), rank_hi=np.quantile(mr, .975),
                                 cost_median=Xf[r].median(), cost_lo=np.quantile(med, .025), cost_hi=np.quantile(med, .975),
                                 feasible_frac=float(np.isfinite(X[r]).mean())))
            order[(ds, cap, model)] = ranks.mean()
            if model == "linear":
                X.to_csv(os.path.join(OUT, f"paired_costs_{ds}_{cap}.csv"))                      # per-target cost of every rule
                c = Xf.corr(method="spearman"); c.index.name, c.columns.name = "rule_a", "rule_b"
                c = c.stack().rename("spearman").reset_index(); c["dataset"] = ds; c["cap"] = cap
                spear.append(c)
pd.concat(spear).to_csv(os.path.join(OUT, "paired_spearman.csv"), index=False)
P = pd.DataFrame(rows); P.to_csv(os.path.join(OUT, "paired_rules.csv"), index=False)

# agreement of the rule ordering (mean cost rank) across configurations
ag = []
for a, b in itertools.combinations(order, 2):
    ra, rb = order[a], order[b]; common = ra.index.intersection(rb.index)
    if len(common) < 5: continue
    tau = kendalltau(ra[common], rb[common])[0]
    ag.append(dict(a="/".join(a), b="/".join(b), n_rules=len(common), kendall_tau=tau,
                   same_dataset=a[0] == b[0], same_cost_model=a[2] == b[2]))
A = pd.DataFrame(ag); A.to_csv(os.path.join(OUT, "rule_order_agreement.csv"), index=False)

# breadth as a fraction of m, by target depth
br = []
for ds in ["helm", "olb"]:
    for f in sorted(glob.glob(os.path.join(R, f"main_{ds}_*.csv"))):
        cap = os.path.basename(f)[len(f"main_{ds}_"):-4]
        d = pd.read_csv(f); d = d[d.feasible & (d.init_rank >= 2) & (d.init_rank <= 30) & (d.cost > 0)]
        for rule, g in d.groupby("rule"):
            v = g.min_breadth.replace(np.inf, np.nan).dropna() / M[ds]
            idx = rng.integers(0, len(v), size=(B, len(v))); med = np.median(v.values[idx], axis=1)
            br.append(dict(dataset=ds, cap=cap, rule=rule, n=len(v), breadth_frac_median=v.median(), lo=np.quantile(med, .025), hi=np.quantile(med, .975),
                           breadth_median=g.min_breadth.median(), share_needing_majority=float((g.min_breadth > M[ds] // 2).mean())))
pd.DataFrame(br).to_csv(os.path.join(OUT, "breadth_frac.csv"), index=False)
print("written", OUT)
