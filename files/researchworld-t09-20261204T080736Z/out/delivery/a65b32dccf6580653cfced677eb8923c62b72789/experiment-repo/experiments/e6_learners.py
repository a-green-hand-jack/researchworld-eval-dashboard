"""E2: flexible learners vs the linear regression estimator and the oracles on one graph family. ER, n=3000, mean degree 10, Bernoulli p in {0.1, 0.3, 0.5},
2 graph instances x R=100 paired draws (R=200 per p pooled); outcomes lin, quad b=1, sat4, thresh0.5 at matched GATE (tau=Gamma=sigma=alpha_sd=1). Learners (gatelib/learners.py):
histogram gradient boosting and one tree on (z, fraction) and (z, count), and a two-layer GraphSAGE-type network with mean vs sum aggregation; each gets 4 tuning
configurations chosen on a 25% validation split of units. Estimators in the same cell: dim, reg_frac, reg_count, reg_poly2, oracle_form."""
from common import *
a = args()
R = a.R or 100
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("sat", 4.0), OC("thresh", 0.5)]
EST = ["dim", "reg_frac", "reg_count", "reg_poly2", "oracle_form", "gbm_frac", "gbm_count", "tree_frac", "tree_count", "gcn_mean", "gcn_sum"]
specs = [dict(graph="ER", n=3000, deg=10, gseed=gs, design=dict(kind="bern", p=p), outcomes=OCS, estimators=EST, R=R, key=("e6", p, gs), tag="learners",
              extra=dict(sweep="learners")) for p in (0.1, 0.3, 0.5) for gs in range(2)]
if a.pilot: specs = specs[:1]; [s.update(R=3) for s in specs]
run_grid("e6_learners" + ("_pilot" if a.pilot else ""), specs, a.procs)
