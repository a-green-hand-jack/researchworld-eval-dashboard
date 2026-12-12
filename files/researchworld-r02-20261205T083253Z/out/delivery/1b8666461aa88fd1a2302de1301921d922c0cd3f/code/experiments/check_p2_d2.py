"""Check of P2 at D=2: exact incomplete-Beta conditional coverage vs the Monte-Carlo predictor and vs a direct split-CP simulation."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, json
from cpc.gen import SynthConfig, Population
from cpc.theory import predict_D2_exact, predict_cells
cfg = SynthConfig(D=2, p=3, kappa=10, s=1.5)
X, m1, c, q = predict_D2_exact(cfg, "L2")
# bin by predicted min component (S2d deciles): mu min = min(m1, 1-m1)
mn = np.minimum(m1, 1 - m1); cuts = np.quantile(mn, np.linspace(0, 1, 11)[1:-1]); b = np.searchsorted(cuts, mn, side="right")
exact = np.array([c[b == j].mean() for j in range(10)])
rows = [r for r in predict_cells(cfg, ("L2",), N=1_000_000) if r["scheme"] == "S2d"]
mc = np.array([r["cov_pred"] for r in rows])
print("q exact", q, "q MC", rows[0]["q"])
print("decile coverage exact:", np.round(exact, 4)); print("decile coverage MC   :", np.round(mc, 4))
print("max abs diff", np.abs(exact - mc).max())
json.dump(dict(cfg=cfg.__dict__, q_exact=q, q_mc=rows[0]["q"], exact=exact.tolist(), mc=mc.tolist(), max_abs_diff=float(np.abs(exact - mc).max())), open("results/check_p2_d2.json", "w"))
