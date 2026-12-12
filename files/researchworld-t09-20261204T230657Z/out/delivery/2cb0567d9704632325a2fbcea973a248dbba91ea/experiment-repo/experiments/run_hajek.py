"""Where the exposure-mapping (Hajek) estimator exists: ER, n=2000, Bernoulli(0.5), sigma=1, mean degree d from 2 to 30.
Full-exposure Hajek needs units with all neighbours treated (or all control): about n p^(d+1) of each arm.
python experiments/run_hajek.py MECH [--R 300]"""
import argparse
import sys
import time
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa
from gatelib import multi

DEG = (2, 3, 4, 6, 8, 12, 30)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mech")
    ap.add_argument("--R", type=int, default=300)
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    rows, raw = [], {}
    t0 = time.time()
    for deg in DEG:
        A = graphs.make("er", n=a.n, mean_deg=deg, seed=1)
        cell = sim.Cell(A, mech.get(a.mech), sigma=1.0, seed=seed_of("hajek", "er", 1, "a", deg))
        e = cell.expo
        seed = seed_of("hajek", "er", 1, a.mech, deg)
        est, _ = multi.run_design_cell(cell, "bernoulli", a.R, seed, learners=(), ci=False)
        for k, v in est.items():
            row = dict(block="hajek", graph="er", n=e.n, dbar=e.dbar, d_harm=1 / np.mean(1 / e.d), mech=a.mech, design="bernoulli", est=k,
                       sigma=1.0, p=0.5, seed=seed, gate=cell.gate, beta_deg=0.0, expected_exposed=float(e.n * 0.5 ** (np.mean(e.d) + 1)))
            row.update(sim.summarize(v, cell.gate))
            rows.append(row)
            raw[f"hajek|er|{a.mech}|{deg}|{k}"] = v.astype(np.float32)
        print(f"[hajek er/{a.mech}] d={deg} {time.time()-t0:.0f}s", flush=True)
    save(rows, raw, f"hajek_er_{a.mech}")
