"""C0 / Table 1: the baseline configuration with every estimator, coverage for the linear-in-features ones. ER, n=5000, mean degree 10, Bernoulli p=0.3,
4 instances x R=500 paired draws; outcomes lin, quad b=1, sat4, convex4, thresh0.5 at matched GATE (tau=Gamma=sigma=alpha_sd=1). Intervals hc, bi, bb
(B=200; blocks = Louvain communities; `cl` over the same blocks)."""
from common import *
a = args()
R = a.R or 500
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("sat", 4.0), OC("convex", 4.0), OC("thresh", 0.5)]
EST = ["dim", "reg_frac", "reg_count", "reg_frac_cov", "reg_count_cov", "reg_poly2", "reg_poly3", "reg_int", "reg_2hop", "chin_frac", "chin_count", "chin_2hop",
       "oracle_form", "oracle_form_cov", "oracle_exposure", "hu", "yu", "yu_pilot"]
CI = ["reg_frac", "reg_count", "reg_frac_cov", "reg_poly2", "reg_int", "chin_frac", "chin_count", "oracle_form"]
specs = [dict(graph="ER", n=5000, deg=10, gseed=gs, design=dict(kind="bern", p=.3), outcomes=OCS, estimators=EST, R=R, key=("e0", gs), tag="baseline",
              ci_for=CI, B=200, ci_want=["hc", "cl", "bi", "bb"], ci_blocks=True, extra=dict(sweep="baseline")) for gs in range(4)]
if a.pilot: specs = specs[:1]; [s.update(R=6, B=20) for s in specs]
run_grid("e0_baseline" + ("_pilot" if a.pilot else ""), specs, a.procs)
