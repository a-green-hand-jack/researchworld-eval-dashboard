"""C6/C4: assignment-respecting confidence-interval coverage on the public graphs (Bernoulli(.5), regression on the fraction map,
fraction + quadratic; naive iid-OLS, HC0 and assignment bootstrap with residual resampling, B=60), true-GATE coverage and
coverage of the estimator's own mean.

python experiments/run_public_ci.py GRAPH [--R 300]   (GRAPH: stanford3|egofb)
settings: full graph, edges thinned to keep .25, node subsample 1000; mechanisms linear, sat, thresh75; beta_deg in {0, .5}.
"""
import argparse
import sys
import time
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa
from gatelib import multi

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("--R", type=int, default=300)
    a = ap.parse_args()
    base = graphs.make(a.graph)
    settings = [("full", 1.0, base), ("thin", 0.25, graphs.thin_edges(base, 0.25, 1)), ("sub", 1000, graphs.subsample_nodes(base, 1000, 1))]
    rows, raw = [], {}
    t0 = time.time()
    for kind, val, A in settings:
        for mn in ("linear", "sat", "thresh75"):
            for bd in (0.0, 0.5):
                cell = sim.Cell(A, mech.get(mn, beta_deg=bd), sigma=1.0, seed=seed_of("pubci", a.graph, kind, "a"))
                e = cell.expo
                seed = seed_of("pubci", a.graph, kind, val, mn, bd)
                est, se = multi.run_design_cell(cell, "bernoulli", a.R, seed, fmaps=("frac", "frac_quad", "frac_deg"), learners=())
                for k, v in est.items():
                    row = dict(block="public_ci", graph=a.graph, setting=kind, setting_value=val, n=e.n, dbar=e.dbar,
                               d_harm=1 / np.mean(1 / e.d), mech=mn, beta_deg=bd, design="bernoulli", est=k, sigma=1.0, p=0.5,
                               seed=seed, gate=cell.gate)
                    row.update(sim.summarize(v, cell.gate))
                    if k in se:
                        for t, s in se[k].items():
                            lo, hi = v - 1.96 * s, v + 1.96 * s
                            row[f"cover_{t}"] = float(np.mean((lo <= cell.gate) & (cell.gate <= hi)))
                            ctr = v.mean()
                            row[f"cover_{t}_ctr"] = float(np.mean((lo <= ctr) & (ctr <= hi)))
                            row[f"width_{t}"] = float(np.mean(hi - lo))
                            row[f"se_{t}_mean"] = float(np.mean(s))
                    rows.append(row)
                    raw[f"public_ci|{a.graph}|{kind}|{mn}|bd{bd}|{k}"] = v.astype(np.float32)
                print(f"[{a.graph}] {kind} {mn} bd={bd} n={e.n} {time.time()-t0:.0f}s", flush=True)
    save(rows, raw, f"public_ci_{a.graph}")
