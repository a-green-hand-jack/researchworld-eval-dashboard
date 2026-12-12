"""C1 / H1: variance law. Linear truth, iid noise, Bernoulli(p). Sweeps: mean degree (n=4000), n at fixed mean degree 10,
n at growing mean degree. Outcomes: lin0 (alpha_sd=0, sigma=1: pure law), lin1 (alpha_sd=1: baseline heterogeneity adds
variance), cnt0 (linear in the neighbour COUNT, matches the count model). 4 independent graph instances x R reps."""
from common import *
a = args()
R = a.R or 300
OCS = [OC("linear", alpha_sd=0.0, sigma=1.0, name="lin0"), OC("linear", alpha_sd=1.0, sigma=1.0, name="lin1"),
       OC("countlin", alpha_sd=0.0, sigma=1.0, name="cnt0")]
EST = ["dim", "reg_frac", "reg_count", "reg_frac_cov"]
specs = []
def add(tag, fam, n, deg, p, gs):
    specs.append(dict(graph=fam, n=n, deg=deg, gseed=gs, K0=10, h=0.8, design=dict(kind="bern", p=p), outcomes=OCS, estimators=EST,
                      R=R, key=("e1", tag, fam, n, deg, p, gs), tag=tag, extra=dict(sweep=tag)))
for fam in ["ER", "BA", "SBM", "WS", "RGG"]:
    for gs in range(4):
        for deg in (4, 8, 16, 32, 64):
            for p in (.1, .3, .5): add("deg", fam, 4000, deg, p, gs)
        for n in (1000, 2000, 4000, 8000, 16000):
            for p in (.3, .5):
                add("n_fixed_deg", fam, n, 10, p, gs)
                add("n_growing_deg", fam, n, max(4, int(round(n ** .5 / 6))), p, gs)
if a.pilot: specs = specs[::97]; [s.update(R=10) for s in specs]
run_grid("e1_variance" + ("_pilot" if a.pilot else ""), specs, a.procs)
