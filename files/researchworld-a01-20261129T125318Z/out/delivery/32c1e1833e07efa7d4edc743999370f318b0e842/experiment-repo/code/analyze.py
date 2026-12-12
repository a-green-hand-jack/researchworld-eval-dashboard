"""Summaries of the grid / robustness / simulation outputs -> results/tables/*.csv
   python code/analyze.py"""
import glob, os, re
import numpy as np, pandas as pd
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results"); T = os.path.join(R, "tables")
os.makedirs(T, exist_ok=True)
SCORE = ["min", "harmonic", "geo", "mean", "quad", "max", "q25", "median", "q75"]
RANK = ["borda", "plurality", "condorcet", "copeland"]
ORDER = ["max", "q75", "plurality", "mean", "quad", "geo", "harmonic", "median", "borda", "condorcet", "copeland", "q25", "min"]

def load_grids():
    out = []
    for f in sorted(glob.glob(os.path.join(R, "grid_*.csv"))):
        d = pd.read_csv(f); d["file"] = os.path.basename(f); out.append(d)
    g = pd.concat(out, ignore_index=True)
    g["frac"] = g.breadth / g.m
    return g

def q(x, p): return float(np.nanquantile(x, p)) if np.isfinite(x).any() else np.nan

def main_tables(g):
    # T1: price in tasks (fraction of the m tasks), targets = mean-rank 2..10, per dataset x cap x rule.
    base = g[(g.N <= 100) | g.dataset.eq("helm57")]
    base = base[base.rank_mean.between(2, 10)]
    rows = []
    for (ds, cap, rule), x in base.groupby(["dataset", "cap", "rule"]):
        feas = x.breadth.notna()
        rows.append(dict(dataset=ds, cap=cap, rule=rule, m=x.m.iloc[0], n_targets=len(x), feasible=feas.mean(),
                         frac_median=q(x.frac, .5), frac_q25=q(x.frac, .25), frac_q75=q(x.frac, .75),
                         k_median=q(x.breadth, .5)))
    t1 = pd.DataFrame(rows); t1.to_csv(os.path.join(T, "T1_breadth_by_rule.csv"), index=False)
    # price by own rank (rank under the rule itself), 2..10
    rows = []
    for (ds, cap, rule), x in g[(g.N <= 100) | g.dataset.eq("helm57")].groupby(["dataset", "cap", "rule"]):
        for r0, r1 in ((2, 3), (4, 6), (7, 12), (13, 30)):
            y = x[x.rank_rule.between(r0, r1)]
            if len(y): rows.append(dict(dataset=ds, cap=cap, rule=rule, own_rank=f"{r0}-{r1}", n=len(y), feasible=y.breadth.notna().mean(),
                                        frac_median=q(y.frac, .5), frac_q25=q(y.frac, .25), frac_q75=q(y.frac, .75)))
    pd.DataFrame(rows).to_csv(os.path.join(T, "T2_breadth_by_own_rank.csv"), index=False)
    # depth
    if "depth" in g:
        rows = []
        for (ds, cap, rule), x in base.groupby(["dataset", "cap", "rule"]):
            if x.depth.notna().sum() == 0: continue
            rows.append(dict(dataset=ds, cap=cap, rule=rule, m=x.m.iloc[0], feasible=x.depth.notna().mean(),
                             depth_median=q(x.depth, .5), depth_q25=q(x.depth, .25), depth_q75=q(x.depth, .75),
                             depth_per_task_median=q(x.depth / x.m, .5)))
        pd.DataFrame(rows).to_csv(os.path.join(T, "T3_depth_by_rule.csv"), index=False)
    # cross-rule agreement: Spearman of k* over targets (mean-rank 2..30)
    rows = []
    for (ds, cap), x in g[((g.N <= 100) | g.dataset.eq("helm57")) & g.rank_mean.between(2, 30)].groupby(["dataset", "cap"]):
        P = x.pivot_table(index="target", columns="rule", values="breadth")
        C = P.corr(method="spearman")
        for a in C.index:
            for b in C.columns:
                if a < b: rows.append(dict(dataset=ds, cap=cap, rule_a=a, rule_b=b, spearman=C.loc[a, b]))
    pd.DataFrame(rows).to_csv(os.path.join(T, "T4_rule_agreement.csv"), index=False)
    # universe-size sensitivity (targets = mean-rank 2..10 in the full set; rows are sorted by mean score)
    rows = []
    for (ds, cap, rule, N), x in g[g.rank_mean.between(2, 10)].groupby(["dataset", "cap", "rule", "N"]):
        rows.append(dict(dataset=ds, cap=cap, rule=rule, N=N, frac_median=q(x.frac, .5), feasible=x.breadth.notna().mean()))
    pd.DataFrame(rows).to_csv(os.path.join(T, "T5_universe_size.csv"), index=False)

def robust_tables():
    for kind in ("boot", "scale"):
        out = []
        for f in sorted(glob.glob(os.path.join(R, f"robust_*_{kind}*.csv"))):
            d = pd.read_csv(f); d["dataset"] = re.match(r"robust_(.*?)_%s(_clean)?\.csv" % kind, os.path.basename(f)).group(1); out.append(d)
        if not out: continue
        d = pd.concat(out); d["frac"] = d.k / d.m
        keys = ["dataset", "cap", "rule", "rank"] + (["m"] if kind == "scale" else [])
        s = d.groupby(keys).agg(frac_median=("frac", "median"), frac_lo=("frac", lambda v: v.quantile(.025)),
                                frac_hi=("frac", lambda v: v.quantile(.975)), feasible=("feasible", "mean"), reps=("rep", "nunique")).reset_index()
        s.to_csv(os.path.join(T, f"T6_robust_{kind}.csv"), index=False)

def sim_table():
    f = os.path.join(R, "sim_factor.csv")
    if not os.path.exists(f): return
    d = pd.read_csv(f); d["frac"] = d.k / d.m
    d.groupby(["cap", "rule", "rank", "rho"]).frac.agg(["median", lambda v: v.quantile(.1), lambda v: v.quantile(.9)]).reset_index() \
        .rename(columns={"median": "frac_median", "<lambda_0>": "frac_p10", "<lambda_1>": "frac_p90"}) \
        .to_csv(os.path.join(T, "T7_sim_factor.csv"), index=False)

if __name__ == "__main__":
    g = load_grids(); main_tables(g); robust_tables(); sim_table()
    print("tables written to", T, os.listdir(T))
