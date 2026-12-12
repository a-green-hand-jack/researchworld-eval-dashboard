"""Realised cost of the sampling schemes: for every dimension used and every budget, the mean number of model evaluations
paid (non-trivial coalitions, repeats counted) and of distinct coalitions over 50 runs of each estimator's sampler (no
payoff table or model is needed).  writes results/summary/realised_evals.csv"""
import numpy as np
import pandas as pd
from study import RESULTS, budgets
from estimators import realised_cost

rows = []
for d in (8, 10, 16, 20):
    bud = budgets(d, capped=True)
    for lab, m in bud.items():
        for est in ("kernel", "leverage", "perm", "perm_eq"):
            mm = budgets(d, capped=False)[lab] if est == "perm" else m
            rng = np.random.default_rng([d, m, ["kernel", "leverage", "perm", "perm_eq"].index(est)])
            c = np.array([realised_cost(est, d, mm, rng) for _ in range(50)], dtype=float)
            rows.append(dict(d=d, budget=lab, m_nominal=mm, estimator=est, paid=c[:, 0].mean(), distinct=c[:, 1].mean(),
                             distinct_share=c[:, 1].mean() / mm, capped=int(m >= 2 ** d - 2)))
df = pd.DataFrame(rows)
df.to_csv(f"{RESULTS}/summary/realised_evals.csv", index=False)
print(df[df.budget.isin(["c4", "c8", "c32", "shapdef"])].round(2).to_string())
