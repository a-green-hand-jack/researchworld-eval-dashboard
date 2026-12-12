"""Is the sigma=0 independence sandwich right on average over the draw of the unit effects?
For each graph, mechanism and 8 independent draws of the unit effects a_i (sd 1), simulate R=400 assignments (sigma=0,
Bernoulli .5, n=3000, mean degree 40; public graphs full size) and report sim variance / sandwich variance.
python experiments/check_sandwich.py > results/check_sandwich.log"""
import sys
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa

FM = ("frac", "count", "frac_quad")
print("graph mech | mean ratio over 8 a-draws (frac count frac_quad) | min | max")
for g in ("er", "ba", "ws", "sbm", "egofb", "stanford3"):
    A = graphs.make(g) if g in ("egofb", "stanford3") else graphs.make(g, n=3000, mean_deg=40, seed=1)
    for mn in ("linear", "sat"):
        m = mech.get(mn, sd_u=1.0)
        out = []
        for s in range(8):
            cell = sim.Cell(A, m, sigma=0.0, seed=seed_of("sandwich", g, mn, s))
            est = sim.run(cell, 0.5, 400, seed_of("sandwich-sim", g, mn, s), fmaps=FM, extra=())
            e = cell.expo
            out.append([np.var(est[k], ddof=1) / th.population(e.d, 0.5, m, cell.a, k, sigma=0.0)["var_sandwich"] for k in FM])
        out = np.array(out)
        print(g, mn, "|", out.mean(0).round(3), "|", out.min(0).round(2), "|", out.max(0).round(2), flush=True)
