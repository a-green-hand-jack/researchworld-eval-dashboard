"""Target-set sensitivity on HELM: the main tables use the 30 targets ranked highest by the official rule on every board for the price summaries, the paired comparisons, the rule orders and R2
(R1 and the feasibility shares use all HELM models); this reprices the same summaries over all HELM models as targets.
usage: helm_all.py TABLES_DIR   reads TABLES_DIR/price.csv and paired.csv, rule_order.csv; runs run_analysis.py with TOPN=1000 on the HELM rows in a scratch directory; writes TABLES_DIR/helm_all_summary.csv"""
import sys, os, subprocess, tempfile
import numpy as np, pandas as pd
T = sys.argv[1]; O = tempfile.mkdtemp()
p = pd.read_csv(f"{T}/price.csv"); p = p[(p.board == "helm_mmlu") & (p.unit == "points")]
p.to_csv(f"{O}/price.csv", index=False)
env = dict(os.environ, TOPN="1000")
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_analysis.py"), O], check=True, env=env, stdout=subprocess.DEVNULL)
rows = []
for lab, sub in (("top30", p[p.init_rank <= 30]), ("all", p)):
    n = sub.target.nunique()
    # R2: largest share of targets with the lowest depth, over incumbent mode and B (as verdicts.py)
    best = None
    for (inc, B), g in sub.groupby(["incumbent", "B"]):
        W = g.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").replace(np.nan, np.inf)
        W = W[(W > 0).any(axis=1)]; mn = W.min(axis=1)
        sh = {r: float(((W[r] <= mn + 1e-9) & (W[r] < np.inf)).mean()) for r in W}
        t = max(sh, key=sh.get)
        if best is None or sh[t] > best[0]: best = (sh[t], inc, B, t, len(W))
    rows.append(dict(targets=lab, n_targets=n, statistic="R2 largest share with the lowest depth", rule=best[3], value=best[0], detail=f"{best[1]} incumbent, B={best[2]:g}, n={best[4]}"))
    g = sub[(sub.incumbent == "own") & (sub.B == 100.0)]
    for rule, d in g.groupby("rule"):
        rows.append(dict(targets=lab, n_targets=n, statistic="median depth at ceilings (points)", rule=rule, value=float(d.depth_star.replace(np.inf, np.nan).median()), detail="own incumbent"))
        rows.append(dict(targets=lab, n_targets=n, statistic="median targeting multiplier", rule=rule, value=float(d.targeting_mult.replace(np.inf, np.nan).median()), detail="own incumbent"))
        rows.append(dict(targets=lab, n_targets=n, statistic="median B*", rule=rule, value=float(d.B_star.replace(np.inf, np.nan).median()), detail="own incumbent"))
q = pd.read_csv(f"{O}/paired.csv")
q30 = pd.read_csv(f"{T}/paired.csv"); q30 = q30[q30.board == "helm_mmlu"]
for lab, d, n in (("top30", q30, 30), ("all", q, 79)):
    for metric, B in (("depth", 10.0), ("B_star", np.nan)):
        g = d[(d.incumbent == "own") & (d.rule_a == "mean") & (d.rule_b == "median") & (d.metric == metric)]
        g = g[g.B == B] if np.isfinite(B) else g
        r = g.iloc[0]
        rows.append(dict(targets=lab, n_targets=n, statistic=f"share of targets with the mean cheaper than the median ({metric})", rule="mean vs median", value=float(r.share_a_cheaper), detail=f"B={B:g}, n={int(r.n_share)}"))
for lab, d in (("top30", pd.read_csv(f"{T}/rule_order.csv")), ("all", pd.read_csv(f"{O}/rule_order.csv"))):
    r = d[(d.board == "helm_mmlu") & (d.incumbent == "own") & (d.B == 10.0)].iloc[0]
    rows.append(dict(targets=lab, n_targets=int(r.n_targets), statistic="mean pairwise Kendall tau between targets' rule orders", rule="all", value=float(r.kendall_tau_mean), detail=f"[{r.ci_lo:.2f}, {r.ci_hi:.2f}], B=10, own"))
pd.DataFrame(rows).to_csv(f"{T}/helm_all_summary.csv", index=False)
print(pd.DataFrame(rows).to_string())
