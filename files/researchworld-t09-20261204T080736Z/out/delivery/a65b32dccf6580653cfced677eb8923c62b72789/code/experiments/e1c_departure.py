"""C1 departure decomposition (design.md amendment 6). The pre-fixed departure cells (e3_map, e4_design, e5_inference) all carry a heterogeneous baseline
(alpha_sd=1), so a variance-law miss there mixes the departure under test with baseline heterogeneity (block effects on SBM). This grid repeats the
departure designs with alpha_sd=0 (pure iid noise, sigma=1) so that the departure is isolated: Bernoulli (verification: lin0, cnt0; departure: non-linear g),
cluster randomisation (k=10; true blocks on SBM, Louvain on ER/BA), saturation (k=20, spread .2). ER/BA/SBM, n=4000, mean degree 10, 4 instances, R=300.
Estimators reg_frac, reg_count, reg_poly2, oracle_form; outcomes at matched GATE (tau=Gamma=1)."""
from common import *
a = args()
R = a.R or 300
OCS = [OC("linear", alpha_sd=0.0, name="lin0"), OC("countlin", alpha_sd=0.0, name="cnt0"), OC("quad", 1.0, alpha_sd=0.0, name="quad0"),
       OC("sat", 4.0, alpha_sd=0.0, name="sat0"), OC("thresh", 0.5, alpha_sd=0.0, name="thresh0"), OC("linear", alpha_sd=1.0, name="lin1")]
EST = ["reg_frac", "reg_count", "reg_poly2", "oracle_form"]
DES = [dict(kind="bern", p=.3), dict(kind="bern", p=.5), dict(kind="cluster", p=.3, k=10), dict(kind="cluster", p=.5, k=10),
       dict(kind="sat", p=.3, k=20, spread=.2), dict(kind="sat", p=.5, k=20, spread=.2)]
specs = [dict(graph=fam, n=4000, deg=10, gseed=gs, K0=10, h=0.8, design=d, outcomes=OCS, estimators=EST, R=R,
              key=("e1c", fam, tuple(sorted(d.items())), gs), tag="departure", extra=dict(sweep="departure"))
         for fam in ("ER", "BA", "SBM") for gs in range(4) for d in DES]
if a.pilot: specs = specs[::9]; [s.update(R=10) for s in specs]
run_grid("e1c_departure" + ("_pilot" if a.pilot else ""), specs, a.procs)
