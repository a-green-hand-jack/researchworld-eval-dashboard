"""C4, wide-spread saturation arm (design.md amendment 8; idea review 5 G5, Outline rev. 8 (1)): the same SBM cells as e4_design (n=5000, mean degree 12, 20
blocks, h in {.5,.7,.9,.97}, p in {.3,.5}, 3 instances, same outcomes and estimators), saturation designs whose cluster levels span 0.1-0.9: 'satw' (levels 0.1 / 0.9,
P(0.9) = (p-.1)/.8, mean p, level SD 0.35 at p=.3 and 0.40 at p=.5) and 'satu' (levels uniform on [.1, 2p-.1]: [.1,.5] at p=.3, [.1,.9] at p=.5), k in {20, 100} clusters.
The Bernoulli comparators are those of e4_design (same keys). lin0 and sat0 (alpha_sd=0) are added to isolate the variance law from SBM block effects. Hajek is not run (design probabilities differ per cluster)."""
from common import *
a = args()
R = a.R or 250
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("sat", 4.0), OC("thresh", 0.5),
       OC("linear", alpha_sd=0.0, name="lin0"), OC("sat", 4.0, alpha_sd=0.0, name="sat0")]   # lin0, sat0: homogeneous baseline, isolate the variance law
EST = ["dim", "reg_frac", "reg_frac_cov", "reg_poly2", "oracle_form", "yu"]
specs = []
for gs in range(3):
    for h in (.5, .7, .9, .97):
        for p in (.3, .5):
            for kind in ("satw", "satu"):
                for k in (20, 100):
                    des = dict(kind=kind, k=k)
                    specs.append(dict(graph="SBM", n=5000, deg=12, gseed=gs, K0=20, h=h, design=dict(p=p, **des), outcomes=OCS, estimators=EST, R=R,
                                      key=("e4b", h, tuple(sorted(des.items())), p, gs), tag="sat_wide", ci_for=["reg_frac", "reg_frac_cov"], B=100,
                                      ci_want=["hc", "cl", "bb"], ci_blocks=True, extra=dict(sweep="sat_wide", h_in=h, k_req=k, noise=0.0, spread_req=0.0)))
if a.pilot: specs = specs[::11]; [s.update(R=8, B=20) for s in specs]
run_grid("e4b_wide" + ("_pilot" if a.pilot else ""), specs, a.procs)
