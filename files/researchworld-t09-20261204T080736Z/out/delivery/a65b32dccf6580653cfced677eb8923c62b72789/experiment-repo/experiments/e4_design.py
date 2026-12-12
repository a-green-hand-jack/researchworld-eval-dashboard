"""C4: design crossover. SBM n=5000, mean degree 12, 20 true blocks, homophily h (fraction of edge mass within blocks) in
{.5,.7,.9,.97}. Designs: Bernoulli; cluster randomisation with k in {2,5,10,20,50,200} clusters (k<20 merges blocks, k>20 splits them at
random); k=20 with a fraction q in {.2,.5} of nodes mis-assigned (partitioner quality); saturation design (cluster-level p +- spread, spread in
{.1,.2,.3}) with k in {20,100}. p in {.3,.5}. Outcomes at matched GATE: linear, quad1, sat4, thresh0.5. Estimators: dim, reg_frac(+cov), reg_poly2,
oracle_form, hajek_1 (not under saturation: design probabilities differ per cluster), yu. CIs (hc, cl, bb with B=100) for reg_frac and reg_frac_cov.
Achieved cut fraction is a column. 3 instances per h."""
from common import *
a = args()
R = a.R or 250
OCS = [OC("linear", name="lin"), OC("quad", 1.0, name="quad_b1"), OC("sat", 4.0), OC("thresh", 0.5)]
EST = ["dim", "reg_frac", "reg_frac_cov", "reg_poly2", "oracle_form", "hajek_1", "yu"]
specs = []
def add(h, des, p, gs, tag):
    e = [x for x in EST if not (x == "hajek_1" and des["kind"] == "sat")]
    specs.append(dict(graph="SBM", n=5000, deg=12, gseed=gs, K0=20, h=h, design=dict(p=p, **des), outcomes=OCS, estimators=e, R=R,
                      key=("e4", h, tuple(sorted(des.items())), p, gs), tag=tag, ci_for=["reg_frac", "reg_frac_cov"], B=100,
                      ci_want=["hc", "cl", "bb"], ci_blocks=True, extra=dict(sweep=tag, h_in=h, k_req=des.get("k", 0),
                                                                          noise=des.get("noise", 0.0), spread_req=des.get("spread", 0.0))))
for gs in range(3):
    for h in (.5, .7, .9, .97):
        for p in (.3, .5):
            add(h, dict(kind="bern"), p, gs, "bern")
            for k in (2, 5, 10, 20, 50, 200): add(h, dict(kind="cluster", k=k), p, gs, "cluster_k")
            for q in (.2, .5): add(h, dict(kind="cluster", k=20, noise=q), p, gs, "cluster_noise")
            for k in (20, 100):
                for sp in (.1, .2, .3): add(h, dict(kind="sat", k=k, spread=sp), p, gs, "sat")
if a.pilot: specs = specs[::37]; [s.update(R=8, B=20) for s in specs]
run_grid("e4_design" + ("_pilot" if a.pilot else ""), specs, a.procs)
