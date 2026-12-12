"""C6: controlled degree sweeps on the public graphs (edge thinning at full node set, node subsampling),
Bernoulli(0.5), tau=0.3, GATE=1, sigma=1.

python experiments/run_public.py GRAPH SWEEP [--seed 1] [--R 300]   (GRAPH: stanford3|egofb; SWEEP: thin|sub)
thin: keep fraction of edges in {0.03,0.1,0.25,0.5,1}; sub: induced subgraph on n_keep in {1000,2000,3000} nodes.
Isolated nodes after thinning/subsampling are dropped; the effective n is recorded.
"""
import argparse
import sys
import time
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa

FMAPS = ("frac", "count", "frac_quad", "count_dm", "frac_deg", "count_deg", "frac_int")
MECHS = ["linear", "sat", "convex", "thresh75", "count"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("sweep")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--R", type=int, default=300)
    a = ap.parse_args()
    base = graphs.make(a.graph)
    settings = ([("keep", k) for k in (0.03, 0.1, 0.25, 0.5, 1.0)] if a.sweep == "thin"
                else [("nsub", k) for k in (1000, 2000, 3000)])
    rows, raw = [], {}
    t0 = time.time()
    for kind, val in settings:
        if kind == "keep":
            A = base if val == 1.0 else graphs.thin_edges(base, val, a.seed)
        else:
            A = graphs.subsample_nodes(base, val, a.seed)
        for mn in MECHS:
            for bd in (0.0, 0.5):
                r, w = run_cell(a.graph, A, a.seed, mn, dict(beta_deg=bd), 0.5, 1.0, a.R, FMAPS, f"public_{a.sweep}",
                                graph_label=a.graph, meta=dict(sweep=a.sweep, sweep_kind=kind, sweep_value=val))
                rows += r
                raw.update(w)
        print(f"[{a.graph}/{a.sweep}/{a.seed}] {kind}={val} {time.time()-t0:.0f}s", flush=True)
    save(rows, raw, f"public_{a.graph}_{a.sweep}_s{a.seed}")
