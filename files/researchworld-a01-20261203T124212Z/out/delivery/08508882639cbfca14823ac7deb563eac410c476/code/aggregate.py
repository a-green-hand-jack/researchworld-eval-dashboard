"""Summaries of results/*.csv used by the paper's tables and figures -> results/summary/*.csv
Usage: python aggregate.py RESULTS_DIR"""
import sys, os, glob
import numpy as np, pandas as pd

R = sys.argv[1]; OUT = os.path.join(R, "summary"); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(0)
BINS = [(2, 5, "2-5"), (6, 10, "6-10"), (11, 30, "11-30"), (2, 30, "2-30")]

def boot_median(x, B=2000):
    x = np.asarray(x, float)
    if len(x) == 0: return (np.nan, np.nan, np.nan)
    idx = rng.integers(0, len(x), size=(B, len(x)))
    med = np.median(x[idx], axis=1)
    return (float(np.median(x)), float(np.quantile(med, .025)), float(np.quantile(med, .975)))

rows, frows = [], []
for f in sorted(glob.glob(os.path.join(R, "main_*.csv"))):
    d = pd.read_csv(f)
    ds, cap = d.dataset.iloc[0], str(d.cap.iloc[0])
    fr = pd.read_csv(f.replace("main_", "frontier_"))
    for rule, g in d.groupby("rule"):
        for lo, hi, lab in BINS:
            x = g[(g.init_rank >= lo) & (g.init_rank <= hi)]
            if len(x) == 0: continue
            feas = x[x.feasible]
            row = dict(dataset=ds, cap=cap, rule=rule, rank_bin=lab, n_targets=len(x), feasible_frac=x.feasible.mean())
            for col in ["cost", "min_breadth", "uniform_lift"]:
                v = feas[col].replace(np.inf, np.nan).dropna() if col != "uniform_lift" else x[col].replace(np.inf, np.nan).dropna()
                m_, lo_, hi_ = boot_median(v)
                row.update({f"{col}_median": m_, f"{col}_ci_lo": lo_, f"{col}_ci_hi": hi_,
                            f"{col}_q25": float(np.quantile(v, .25)) if len(v) else np.nan,
                            f"{col}_q75": float(np.quantile(v, .75)) if len(v) else np.nan})
            rows.append(row)
            # frontier for the same targets: median cost at each k among targets feasible at that k
            tg = set(x.target)
            sub = fr[(fr.rule == rule) & fr.target.isin(tg)]
            for k, h in sub.groupby("k"):
                frows.append(dict(dataset=ds, cap=cap, rule=rule, rank_bin=lab, k=k, n_targets=len(x),
                                  feasible_frac=h.feasible.sum() / len(x),
                                  cost_median=h[h.feasible].cost.median() if h.feasible.any() else np.nan))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "cost_by_rank.csv"), index=False)
pd.DataFrame(frows).to_csv(os.path.join(OUT, "frontier_by_rank.csv"), index=False)

# scaling in m
f = os.path.join(R, "scaling_helm.csv")
if os.path.exists(f):
    s = pd.read_csv(f)
    s["cost_per_task"] = s.cost / s.m
    s["breadth_frac"] = s.min_breadth / s.m
    g = s.groupby(["m", "rule"]).agg(cost_median=("cost", "median"), cost_per_task_median=("cost_per_task", "median"),
                                      breadth_median=("min_breadth", "median"), breadth_frac_median=("breadth_frac", "median"),
                                      n=("cost", "size"), feasible=("feasible", "mean")).reset_index()
    g.to_csv(os.path.join(OUT, "scaling_helm.csv"), index=False)

# noise
f = os.path.join(R, "noise_helm.csv")
if os.path.exists(f):
    n = pd.read_csv(f)
    w = n[n.kind == "winner"].copy(); w["same"] = (w.target == w.observed_winner)
    w.groupby("rule").agg(p_same_winner=("same", "mean"), n_draws=("draw", "nunique"),
                           n_distinct_winners=("target", "nunique")).reset_index().to_csv(os.path.join(OUT, "noise_winner.csv"), index=False)
    c = n[n.kind == "cost"]
    c.groupby(["rule", "pos"]).cost.agg(median="median", q025=lambda x: x.quantile(.025), q975=lambda x: x.quantile(.975),
                                        p_zero=lambda x: (x <= 1e-9).mean()).reset_index().to_csv(os.path.join(OUT, "noise_cost.csv"), index=False)

# independence null: per draw the median over the targets at positions 2..10; band over the 20 shuffled draws
for f in glob.glob(os.path.join(R, "null_*.csv")):
    d = pd.read_csv(f); ds = os.path.basename(f)[5:-4]
    per = d.groupby(["draw", "rule"]).agg(cost=("cost", "median"), breadth=("min_breadth", "median"), feasible=("feasible", "mean")).reset_index()
    real = per[per.draw == -1].set_index("rule")
    sh = per[per.draw >= 0].groupby("rule").agg(shuf_cost_median=("cost", "median"), shuf_cost_q025=("cost", lambda x: x.quantile(.025)),
                                                shuf_cost_q975=("cost", lambda x: x.quantile(.975)),
                                                shuf_breadth_median=("breadth", "median"), n_draws=("cost", "size"))
    g = sh.join(real[["cost", "breadth", "feasible"]].rename(columns={"cost": "real_cost", "breadth": "real_breadth", "feasible": "real_feasible"})).reset_index()
    g["dataset"] = ds
    g.to_csv(os.path.join(OUT, f"null_{ds}.csv"), index=False)

# realism yardstick: gain of fine-tuned / chat / continued-pretrained OLB models over their base model
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import olb_gain_limits, OLB_TASKS
gl = []
for q in [50, 90, 99, 100]:
    g, npairs = olb_gain_limits(q)
    gl.append(dict(quantile=q, n_pairs=npairs, **{t: v for t, v in zip(OLB_TASKS, g)}))
pd.DataFrame(gl).to_csv(os.path.join(OUT, "olb_gain_limits.csv"), index=False)
# E1: winners and runners-up of every rule on the observed leaderboards, and data set facts
from data import load
from core import ranking_scores
wr, facts = [], []
for ds in ["helm", "olb"]:
    D = load(ds); S = D["S"]
    facts.append(dict(dataset=ds, n_models=S.shape[0], n_tasks=S.shape[1], mean_score=S.mean(), sd_across_models_mean=S.std(0).mean()))
    for label, (rule, w) in D["rules"].items():
        sc = ranking_scores(S, rule, w); order = np.argsort(-sc, kind="stable")
        for pos in range(5):
            wr.append(dict(dataset=ds, rule=label, position=pos + 1, target=int(order[pos]), name=D["names"][order[pos]], aggregate=float(sc[order[pos]]),
                           tied_with_winner=int((sc == sc[order[0]]).sum()) if pos == 0 else np.nan))
pd.DataFrame(wr).to_csv(os.path.join(OUT, "winners.csv"), index=False)
pd.DataFrame(facts).to_csv(os.path.join(OUT, "dataset_facts.csv"), index=False)
print("summary written to", OUT)
