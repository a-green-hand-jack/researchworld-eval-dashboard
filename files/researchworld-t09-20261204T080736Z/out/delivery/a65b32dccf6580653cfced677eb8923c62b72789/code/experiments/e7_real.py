"""E3: real topologies with synthetic outcomes. Stanford3 (n=11,586) and ego-Facebook (n=4,039), same protocol as C1/C2: (sweep p) Bernoulli
p in .1..9 at the full graph, forms at matched GATE + lin0/cnt0 for the variance law, OLS estimators, hc/iid-bootstrap/block-bootstrap CIs
(blocks = Louvain communities); (sweep sub) Stanford3 BFS-ball and uniform-node subsamples n in {1000,2000,4000,8000} to separate degree from size.
The full graph is ONE instance (gseed 0): variation is assignment and noise only."""
from common import *
a = args()
R = a.R or 300
OCS = [OC("linear", alpha_sd=0.0, name="lin0"), OC("linear", name="lin1"), OC("countlin", alpha_sd=0.0, name="cnt0"), OC("quad", 1.0, name="quad_b1"),
       OC("quad", -1.0, name="quad_bm1"), OC("sat", 4.0), OC("convex", 4.0), OC("thresh", 0.5), OC("hetdeg", name="hetdeg"), OC("countlin", name="countlin")]
EST = ["dim", "reg_frac", "reg_count", "reg_frac_cov", "reg_poly2", "chin_frac", "oracle_form", "yu"]
specs = []
for g in ("Stanford3", "egoFB"):
    for p in (.1, .2, .3, .4, .5, .6, .7, .8, .9):
        specs.append(dict(graph=g, n=0, deg=0, gseed=0, design=dict(kind="bern", p=p), outcomes=OCS, estimators=EST, R=R, key=("e7", g, p),
                          tag="p", ci_for=["reg_frac", "reg_frac_cov"], B=100, ci_want=["hc", "bi", "cl", "bb"], ci_blocks=True, extra=dict(sweep="p")))
for mode in ("bfs", "node"):
    for n in (1000, 2000, 4000, 8000):
        for gs in range(4):
            for p in (.3, .5):
                specs.append(dict(graph="Stanford3", n=n, deg=0, gseed=gs, sub=mode, design=dict(kind="bern", p=p), outcomes=OCS[:4] + OCS[5:8], estimators=EST[:-1],
                                  R=R, key=("e7", "sub", mode, n, gs, p), tag="sub_" + mode, extra=dict(sweep="sub_" + mode)))
if a.pilot: specs = specs[::9]; [s.update(R=8, B=20) for s in specs]
run_grid("e7_real" + ("_pilot" if a.pilot else ""), specs, a.procs)
