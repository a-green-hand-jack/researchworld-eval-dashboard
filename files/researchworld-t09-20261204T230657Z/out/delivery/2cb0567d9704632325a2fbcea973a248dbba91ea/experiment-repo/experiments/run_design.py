"""C4: estimator x design x learner on a shared estimand/noise/data budget, plus CI coverage.

python experiments/run_design.py GRAPH MECH [--R 300]
n=2000, mean degree 30 (synthetic); tau=0.3, GATE=1, sigma=1; target ~40 Louvain clusters.
"""
import argparse
import sys
import time
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa
from gatelib import multi

DESIGNS = ["bernoulli", "cluster", "mixedp", "stag1", "stagK"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("mech")
    ap.add_argument("--R", type=int, default=300)
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--deg", type=int, default=30)
    a = ap.parse_args()
    gseed = 1
    A = graphs.make(a.graph, n=a.n, mean_deg=a.deg, seed=gseed)
    lab = multi.make_clusters(A, max(10, a.n // 50), gseed)
    m = mech.get(a.mech)
    cell = sim.Cell(A, m, sigma=1.0, seed=seed_of("design", a.graph, gseed, "a"))
    e = cell.expo
    rows, raw = [], {}
    t0 = time.time()
    for des in DESIGNS:
        seed = seed_of("design", a.graph, gseed, a.mech, des)
        est, se = multi.run_design_cell(cell, des, a.R, seed, lab=lab)
        for k, v in est.items():
            row = dict(block="design", graph=a.graph, n=e.n, dbar=e.dbar, n_clusters=int(lab.max() + 1), mech=a.mech, design=des,
                       est=k, sigma=1.0, p=0.5, seed=seed, gate=cell.gate, obs_per_unit=(multi.K_PER if des == "stagK" else 1))
            row.update(sim.summarize(v, cell.gate))
            if k in se:
                for t, s in se[k].items():
                    lo, hi = v - 1.96 * s, v + 1.96 * s
                    row[f"cover_{t}"] = float(np.mean((lo <= cell.gate) & (cell.gate <= hi)))
                    ctr = v.mean()   # coverage of the estimator's own mean: isolates SE calibration from bias
                    row[f"cover_{t}_ctr"] = float(np.mean((lo <= ctr) & (ctr <= hi)))
                    row[f"width_{t}"] = float(np.mean(hi - lo))
                    row[f"se_{t}_mean"] = float(np.mean(s))
            rows.append(row)
            raw[f"design|{a.graph}|{a.mech}|{des}|{k}"] = v.astype(np.float32)
        print(f"[{a.graph}/{a.mech}] {des} {time.time()-t0:.0f}s", flush=True)
    save(rows, raw, f"design_{a.graph}_{a.mech}")
