"""C2 bounded-in-d check by form (design.md amendment 2; idea-repo#5/#6, paper-repo#5). ER and BA, n=5000, d in 4..128, p in {.3,.45,.5,.55,.7}.
Steps at t=0.5 and t=0.3 (p=t and p!=t cells) against Lipschitz forms (sat, convex, quad b=1) that must stay bounded; linear as null.
Estimators with an exact limit: reg_frac, reg_poly2, oracle_form (+dim, reg_count)."""
from common import *
a = args()
R = a.R or 400
OCS = [OC("thresh", 0.5), OC("thresh", 0.3), OC("sat", 4.0), OC("convex", 4.0), OC("quad", 1.0, name="quad_b1"), OC("linear", name="lin")]
EST = ["dim", "reg_frac", "reg_poly2", "reg_count", "oracle_form"]
specs = []
for gs in range(4):
    for fam in ("ER", "BA"):
        for deg in (4, 8, 16, 32, 64, 128):
            for p in (.3, .45, .5, .55, .7):
                specs.append(dict(graph=fam, n=5000, deg=deg, gseed=gs, K0=10, h=0.8, design=dict(kind="bern", p=p), outcomes=OCS, estimators=EST,
                                  R=R, key=("e2b", fam, deg, p, gs), tag="step", extra=dict(sweep="step")))
if a.pilot: specs = specs[::23]; [s.update(R=10) for s in specs]
run_grid("e2b_step" + ("_pilot" if a.pilot else ""), specs, a.procs)
