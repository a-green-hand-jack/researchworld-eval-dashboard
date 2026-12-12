"""C2 / H2: bias. (A) signed bias vs p, (B) vs mean degree, (C) vs n (fixed and growing mean degree) for curved interference
at matched GATE (g(0)=0,g(1)=1). Estimators: DiM, linear fraction regression (+covariates), quadratic regression, oracle-form."""
from common import *
a = args()
R = a.R or 400
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("quad", -1.0, name="quad_bm1"), OC("sat", 4.0), OC("convex", 4.0),
       OC("thresh", 0.5), OC("hetdeg", name="hetdeg"), OC("countlin", name="countlin")]
EST = ["dim", "reg_frac", "reg_frac_cov", "reg_poly2", "reg_count", "oracle_form"]
specs = []
def add(tag, fam, n, deg, p, gs):
    specs.append(dict(graph=fam, n=n, deg=deg, gseed=gs, K0=10, h=0.8, design=dict(kind="bern", p=p), outcomes=OCS, estimators=EST,
                      R=R, key=("e2", tag, fam, n, deg, p, gs), tag=tag, extra=dict(sweep=tag)))
for gs in range(4):
    for fam, deg in [("ER", 10), ("BA", 10), ("SBM", 10), ("WS", 10), ("RGG", 10), ("ER", 3), ("ER", 40)]:
        for p in (.1, .2, .3, .4, .5, .6, .7, .8, .9): add("p", fam, 5000, deg, p, gs)
    for fam in ["ER", "BA"]:
        for deg in (4, 8, 16, 32, 64, 128):
            for p in (.3, .5): add("deg", fam, 5000, deg, p, gs)
        for n in (1250, 2500, 5000, 10000, 20000):
            for p in (.3, .5):
                add("n_fixed_deg", fam, n, 10, p, gs); add("n_growing_deg", fam, n, max(4, int(round(n ** .5 / 6))), p, gs)
if a.pilot: specs = specs[::61]; [s.update(R=10) for s in specs]
run_grid("e2_bias" + ("_pilot" if a.pilot else ""), specs, a.procs)
