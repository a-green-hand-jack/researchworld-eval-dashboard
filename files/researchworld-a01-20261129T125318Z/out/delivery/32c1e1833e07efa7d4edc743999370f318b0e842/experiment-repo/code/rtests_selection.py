"""R4b: selection check for R4 (slope of log breadth-fraction ratio rule/mean on log m, conditioned on joint feasibility).
   python code/rtests_selection.py -> results/tables/R4b_feasible_share.csv, R4b_selection_robust.csv
(1) feasible share of (target, rule) cells vs m (HELM random subsets, ollfine random sub-tasks), per budget sigma.
(2) per m: among target cells where at least one of rule/mean is feasible, share where the rule needs strictly fewer tasks than the mean
    (infeasible = infinite breadth), strictly more, and ties (equal); cells where both are infeasible are excluded and counted.
(3) slope of log(frac_rule/frac_mean) on log m with infeasible cells imputed at frac = 1 (ceiling: every task, and it still fails): a bound on the selection effect."""
import numpy as np, pandas as pd
from pathlib import Path
R = Path(__file__).parent.parent / "results"; T = R / "tables"; RNG = np.random.default_rng(1)
share, rob = [], []
for name, f in (("helm57", "e2_helm57.csv"), ("ollfine", "e2_ollfine_clean.csv")):
    E = pd.read_csv(R / f); Er = E[E.kind == "random"]
    for (s, rule, m), g in Er.groupby(["sig", "rule", "m"]): share.append(dict(board=name, sig_budget=s, rule=rule, m=m, n=len(g), feasible_share=g.feasible.mean()))
    for s in sorted(Er.sig.unique()):
        for rt in ("median", "plurality", "copeland", "borda", "q75", "q25", "min", "geo"):
            recs = []
            for m, g in Er[Er.sig == s].groupby("m"):
                Fr = g.pivot_table(index=["rep", "rank"], columns="rule", values="frac", aggfunc="first")
                Fe = g.pivot_table(index=["rep", "rank"], columns="rule", values="feasible", aggfunc="first")
                if rt not in Fr or "mean" not in Fr: continue
                fr_r = Fr[rt].where(Fe[rt].astype(bool), 1.0); fr_m = Fr["mean"].where(Fe["mean"].astype(bool), 1.0)
                both_inf = ~Fe[rt].astype(bool) & ~Fe["mean"].astype(bool)
                kr = Fr[rt].where(Fe[rt].astype(bool), np.inf); km = Fr["mean"].where(Fe["mean"].astype(bool), np.inf)
                use = ~both_inf
                rob.append(dict(kind="share", board=name, sig_budget=s, rule=rt, m=m, n=int(len(Fr)), n_both_infeasible=int(both_inf.sum()),
                                share_rule_fewer=float((kr < km)[use].mean()), share_rule_more=float((kr > km)[use].mean()), share_tie=float((kr == km)[use].mean())))
                recs.append(pd.DataFrame({"m": m, "rep": Fr.index.get_level_values("rep"), "lr": np.log(fr_r.clip(lower=1e-9) / fr_m.clip(lower=1e-9)).values}))
            D = pd.concat(recs).dropna()
            if D.m.nunique() < 3: continue
            slope = lambda d: np.polyfit(np.log(d.m.values), d.lr.values, 1)[0]
            keys = {m_: [g for _, g in d.groupby("rep")] for m_, d in D.groupby("m")}; sl = []
            for _ in range(500):
                parts = []
                for m_, lst in keys.items():
                    pick = RNG.integers(0, len(lst), len(lst)); parts += [lst[i] for i in pick]
                sl.append(slope(pd.concat(parts)))
            rob.append(dict(kind="slope_imputed", board=name, sig_budget=s, rule=rt, slope=slope(D), lo=np.quantile(sl, .025), hi=np.quantile(sl, .975), n=len(D)))
pd.DataFrame(share).to_csv(T / "R4b_feasible_share.csv", index=False)
out = pd.DataFrame(rob); out.to_csv(T / "R4b_selection_robust.csv", index=False)
pd.set_option("display.width", 200)
print(out[out.kind == "slope_imputed"][["board", "sig_budget", "rule", "slope", "lo", "hi", "n"]].round(3).to_string())
r4 = pd.read_csv(T / "R4_slope_vs_m.csv")[["board", "sig_budget", "rule", "slope_logratio_on_logm", "lo", "hi"]]
print(r4.round(3).to_string())
