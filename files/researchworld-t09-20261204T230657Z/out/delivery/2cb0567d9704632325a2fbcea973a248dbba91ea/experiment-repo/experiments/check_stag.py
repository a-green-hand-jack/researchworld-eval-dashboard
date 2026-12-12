"""C4: is the sign of the fraction-map bias under staggered rollout (stag1/stagK) predicted by the exact projection?
The pooled stag1 sample draws one period k uniformly in 1..K per unit; Pr(T=1) in period k is .5 k/K, so exposures are
Binomial(d, p_k)/d with p_k = .1,.2,...,.5. Exact projection bias under that mixture vs simulated bias (results/design_*.csv)."""
import glob
import os
import sys

sys.path.insert(0, ".")
import numpy as np
import pandas as pd
from experiments.common import *  # noqa
from gatelib import multi

R = os.path.join(os.path.dirname(__file__), "..", "results")
des = pd.concat([pd.read_csv(f, keep_default_na=False, na_values=[""]) for f in sorted(glob.glob(f"{R}/design_*.csv"))])
rows = []
pmix = [0.5 * k / multi.K_PER for k in range(1, multi.K_PER + 1)]
for g in ("er", "sbm", "ba"):
    A = graphs.make(g, n=2000, mean_deg=30, seed=1)
    for mn in ("linear", "sat", "thresh75"):
        cell = sim.Cell(A, mech.get(mn), sigma=1.0, seed=seed_of("design", g, 1, "a"))
        e = cell.expo
        for fm in ("frac", "count_dm", "frac_quad"):
            th_b = th.population(e.d, 0.5, cell.mech, cell.a, fm)["bias"]
            th_m = th.population(e.d, 0.5, cell.mech, cell.a, fm, p_mix=pmix)["bias"]
            for dsg in ("bernoulli", "stag1", "stagK"):
                r = des[(des.graph == g) & (des.mech == mn) & (des.design == dsg) & (des.est == fm)].iloc[0]
                rows.append(dict(graph=g, mech=mn, est=fm, design=dsg, sim_bias=r.bias, se_bias=r.se_bias,
                                 proj_bernoulli_p05=th_b, proj_stag_mixture=th_m, R=r.R))
out = pd.DataFrame(rows)
out["proj"] = np.where(out.design == "bernoulli", out.proj_bernoulli_p05, out.proj_stag_mixture)
out["z"] = (out.sim_bias - out.proj) / out.se_bias
out.to_csv(f"{R}/summary_c4_stag_projection.csv", index=False)
print(out[out.est == "frac"].round(3).to_string())
print("\nall rows: median |sim - proj|", (out.sim_bias - out.proj).abs().median().round(4), "| share |z|>3:", (out.z.abs() > 3).mean().round(3))
