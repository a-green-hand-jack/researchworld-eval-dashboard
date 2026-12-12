"""Usage: e3_map.py [--hu] [--pilot] [--procs N].  C0 (Table 1) and C3 (win/lose map). Main set: all estimators (except Han-Ugander, see e3b_hu) on 9 interference forms at matched
GATE (tau=Gamma=1, sigma=1, alpha_sd=1), n=5000, mean degree 10; Bernoulli p in {.1,.3,.5} and cluster randomisation p in {.3,.5}
(true blocks for SBM, Louvain communities for ER/BA); 3 graph instances x R. Factor set (e3_factors): Gamma in {.25,1,4} x sigma in
{.5,1,2} x 9 forms, light estimator list."""
import sys
HU = "--hu" in sys.argv
if HU: sys.argv.remove("--hu")
from common import *
a = args()
FORMS = [("linear", 0), ("quad", 1.0), ("quad", -1.0), ("sat", 4.0), ("convex", 4.0), ("thresh", 0.5), ("hetdeg", 0), ("countlin", 0), ("twohop", 0)]
def label(f, par, g=1.0, s=1.0, suffix=True):
    base = f + (f"{par:g}" if f in ("quad", "sat", "convex", "thresh") else "")
    return base + (f"_G{g:g}_s{s:g}" if suffix else "")
MAIN = [OC(f, par, name=label(f, par, suffix=False)) for f, par in FORMS]
FACT = [OC(f, par, gamma=g, sigma=s, name=label(f, par, g, s)) for f, par in FORMS for g in (.25, 1.0, 4.0) for s in (.5, 1.0, 2.0)]
EST_MAIN = ["dim", "reg_frac", "reg_count", "reg_poly2", "reg_poly3", "reg_int", "reg_frac_cov", "reg_count_cov", "reg_2hop", "chin_frac",
            "chin_count", "chin_2hop", "oracle_form", "oracle_form_cov", "oracle_exposure", "hajek_1", "yu", "yu_pilot"]
EST_FACT = ["dim", "reg_frac", "reg_frac_cov", "chin_frac", "oracle_form", "yu"]
def cells(tag, ocs, est, R, designs_p, name):
    out = []
    for fam in ["ER", "BA", "SBM"]:
        for gs in range(3):
            for kind, ps in designs_p:
                for p in ps:
                    e = list(est)
                    if kind == "bern" and "hajek_1" in e: e.append("hajek_0.75")
                    out.append(dict(graph=fam, n=5000, deg=10, gseed=gs, K0=10, h=0.8, design=dict(kind=kind, p=p, k=10), outcomes=ocs, estimators=e,
                                    R=R, key=(name, fam, kind, p, gs), tag=tag, extra=dict(sweep=tag)))
    return out
S_main = cells("main", MAIN, EST_MAIN, a.R or 400, [("bern", (.1, .3, .5)), ("cluster", (.3, .5))], "e3")
S_fact = cells("factors", FACT, EST_FACT, a.R or 300, [("bern", (.1, .3, .5)), ("cluster", (.5,))], "e3f")
if HU:   # Han-Ugander ReFeX-LASSO on the main cells, same keys/seeds (paired draws), R=150
    S_main = cells("main_hu", MAIN, ["hu"], a.R or 150, [("bern", (.1, .3, .5)), ("cluster", (.3, .5))], "e3")
    S_fact = []
if a.pilot:
    S_main = S_main[::11]; S_fact = S_fact[::11]
    for s in S_main + S_fact: s["R"] = 5
sfx = "_pilot" if a.pilot else ""
run_grid(("e3b_hu" if HU else "e3_map") + sfx, S_main, a.procs)
if S_fact: run_grid("e3_factors" + sfx, S_fact, a.procs)
