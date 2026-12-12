"""C3 benchmark block: every feature map and the oracle-specified regressions on the same assignments (paired), on the
main-panel cells. `oracle` = OLS of y on [T, true exposure-response shape]; `oracle_deg` = the same plus log degree.

python experiments/run_oracle.py GRAPH [--R 1000] -> results/oracle_GRAPH.csv
ER/BA n=3000, mean degree 5-160, mechanisms sat, convex, thresh75 (concave, convex, threshold; linear is its own oracle), beta_deg in {0, .5},
Bernoulli(.5), sigma=1, tau=0.3, GATE=1.
"""
import argparse
import sys
import time

sys.path.insert(0, ".")
from experiments.common import *  # noqa

FMAPS = ("frac", "count", "both", "frac_int", "frac_quad", "count_dm", "frac_deg", "count_deg", "oracle", "oracle_deg")
MECHS = ["sat", "convex", "thresh75"]
DEGS = [5, 10, 20, 40, 80, 160]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--R", type=int, default=1000)
    a = ap.parse_args()
    rows, raw = [], {}
    t0 = time.time()
    for d in DEGS:
        A = graphs.make(a.graph, n=3000, mean_deg=d, seed=1)
        for mn in MECHS:
            for bd in (0.0, 0.5):
                r, w = run_cell(a.graph, A, 1, mn, dict(beta_deg=bd), 0.5, 1.0, a.R, FMAPS, "oracle", extra=("dm",))
                rows.extend(r)
                raw.update(w)
                print(f"[{a.graph}] d={d} {mn} bd={bd} {time.time()-t0:.0f}s", flush=True)
    save(rows, raw, f"oracle_{a.graph}")
