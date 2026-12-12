"""C5: diagnostics and inference. n=3000, ER/BA/SBM, mean degree {8,32}, p in {.1,.3,.5}, Bernoulli and cluster (k=10; true blocks for SBM, Louvain
otherwise), 3 instances. Outcomes (matched GATE; Gamma=1 unless named): linear, quad b=1, quad b=-1, sat4, convex4, thresh0.5, countlin, plus sat4 and
thresh0.5 with Gamma=2 (bias grows relative to SE). Candidate classes for model selection: reg_frac, reg_poly2, reg_poly3, reg_int, reg_frac_cov
(each carries cv_ex / cv_in, design.md amendment 3); dim and oracle_form for reference. Interval types hc, cl, bi, bb (B=100) for reg_frac, reg_poly2,
reg_frac_cov, with ci blocks = the design clusters (cluster design) or Louvain communities (Bernoulli). R=300 per cell."""
from common import *
a = args()
R = a.R or 300
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("quad", -1.0, name="quad_bm1"), OC("sat", 4.0), OC("convex", 4.0), OC("thresh", 0.5),
       OC("countlin", name="countlin"), OC("sat", 4.0, gamma=2.0, name="sat4_G2"), OC("thresh", 0.5, gamma=2.0, name="thresh0.5_G2")]
CAND = ["reg_frac", "reg_poly2", "reg_poly3", "reg_int", "reg_frac_cov"]
EST = ["dim"] + CAND + ["oracle_form"]
specs = []
for fam in ("ER", "BA", "SBM"):
    for deg in (8, 32):
        for gs in range(3):
            for kind in ("bern", "cluster"):
                for p in (.1, .3, .5):
                    specs.append(dict(graph=fam, n=3000, deg=deg, gseed=gs, K0=10, h=0.8, design=dict(kind=kind, p=p, k=10), outcomes=OCS, estimators=EST, R=R,
                                      key=("e5", fam, deg, kind, p, gs), tag="c5", diag=CAND, ci_for=["reg_frac", "reg_poly2", "reg_frac_cov"], B=100,
                                      ci_want=["hc", "cl", "bi", "bb"], ci_blocks=True, extra=dict(sweep="c5")))
if a.pilot: specs = specs[::17]; [s.update(R=6, B=20) for s in specs]
run_grid("e5_inference" + ("_pilot" if a.pilot else ""), specs, a.procs)
