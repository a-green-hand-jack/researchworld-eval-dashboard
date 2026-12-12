"""Core (confirmatory) block: C0-C3. One graph family per invocation.

python experiments/run_core.py GRAPH [--R 1000] [--quick]
Blocks (all Bernoulli(p) design, tau=0.3, GATE=1):
  main : mechanisms x mean degree x baseline-degree-dependence (beta_deg) at p=0.5, sigma=1
  null : null outcome (tau=gamma=0), sigma=1  -> pure variance law (H1)
  het  : sigma=0, fixed iid unit effects sd_u=1 (heterogeneity-only variance)
  psweep: p in {.1,.25,.75} on a reduced grid
"""
import argparse
import sys
import time

sys.path.insert(0, ".")
from experiments.common import *  # noqa

FMAPS = ("frac", "count", "both", "frac_int", "frac_quad", "count_dm", "frac_deg", "count_deg")
MECHS = ["linear", "count", "sat", "convex", "thresh", "thresh75", "interact"]
DEGS = [5, 10, 20, 40, 80, 160]
N = 3000


def graph_for(gname, d, seed):
    return graphs.make(gname, n=N, mean_deg=d, seed=seed)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--R", type=int, default=1000)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    g = a.graph
    if g == "rr":   # constant degree: log d is collinear with the intercept and F, Z are proportional
        FMAPS = ("frac", "count", "frac_int", "frac_quad", "count_dm")
    public = g in ("stanford3", "egofb")
    R = a.R
    rows, raw = [], {}
    t0 = time.time()
    degs = [None] if public else (DEGS[:2] if a.quick else DEGS)
    mechs = MECHS[:2] if a.quick else MECHS

    def add(r, w):
        rows.extend(r)
        raw.update(w)
        print(f"[{g}] {len(rows)} rows {time.time()-t0:.0f}s", flush=True)

    for d in degs:
        gseed = 1
        A = graphs.make(g) if public else graph_for(g, d, gseed)
        # null: variance law
        add(*run_cell(g, A, gseed, "linear", dict(gate=0.0, tau=0.0), 0.5, 1.0, 2 * R, tuple(m for m in ("frac", "count", "both", "frac_int", "count_dm") if m in FMAPS), "null", extra=()))
        # sigma=0 heterogeneity-only (fixed unit effects, mean-zero) with and without degree-dependent baseline
        for mn in ("linear", "sat"):
            add(*run_cell(g, A, gseed, mn, dict(sd_u=1.0), 0.5, 0.0, R, FMAPS, "het", extra=("dm",)))
        # main grid
        for mn in mechs:
            for bd in (0.0, 0.5):
                add(*run_cell(g, A, gseed, mn, dict(beta_deg=bd), 0.5, 1.0, R, FMAPS, "main"))
        # p sweep (reduced)
        if not a.quick:
            for p in (0.1, 0.25, 0.75):
                for mn in ("linear", "sat", "thresh", "convex"):
                    add(*run_cell(g, A, gseed, mn, dict(beta_deg=0.0), p, 1.0, R, ("frac", "count", "frac_quad", "frac_int"), "psweep", extra=("dm",)))
    # twohop mechanism: simulation only (no exact theory), fractions + two-hop feature
    for d in degs:
        gseed = 1
        A = graphs.make(g) if public else graph_for(g, d, gseed)
        add(*run_cell(g, A, gseed, "twohop", dict(beta_deg=0.0), 0.5, 1.0, R, (("frac", "twohop") if g == "rr" else ("frac", "twohop", "both")), "twohop"))
    save(rows, raw, f"core_{g}" + ("_quick" if a.quick else ""))
    print("done", time.time() - t0)
