"""H9 check (c): the discretisation of the worst-case bias programme (pre-registration rev. 10). Read-only on the runs.

Usage: python3 scripts/h9_discretisation_check.py GRAPHS

The first 20 replications of rr_d5_n2000 and er_d20_n2000 at sigma 1, gamma 1, p = 1/2, linear and saturating, with the
seeds of run_grid.py --suite h9; the worst-case bias b1 (over |f''| <= 1) at K = 1000 (the one used) and K = 2000. The
bounds should agree to 0.1% (pre-registration rev. 10); the check reports the largest relative difference.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_sim import dgp, honest, study  # noqa: E402
from run_grid import cell_label, cell_seed  # noqa: E402

GRAPHS = ("rr_d5_n2000", "er_d20_n2000")
MECHS = ("linear", "saturating")
P = 0.5
GAMMA = 1.0
SIGMA = 1.0
REPS = 20
K_PAIR = (1000, 2000)


def main(graphs_dir):
    print(f"b1 (sup over |f''| <= 1) at K = {K_PAIR[0]} and K = {K_PAIR[1]}, first {REPS} replications")
    rel = []
    for graph in GRAPHS:
        net, _ = study.load_network(graphs_dir, graph)
        for mech in MECHS:
            seed = cell_seed(cell_label(graph, mech, P, GAMMA, "bernoulli", SIGMA))
            for r in range(REPS):
                rng = np.random.default_rng([seed, r])
                z, _ = dgp.draw(net, mech, P, GAMMA, study.TAU, SIGMA, rng)
                e1 = net.exposures(z)[0]
                weights = honest.corner_weights(e1, z)
                b_lo = honest.worst_bias(e1, weights, K=K_PAIR[0])
                b_hi = honest.worst_bias(e1, weights, K=K_PAIR[1])
                rel.append(abs(b_lo - b_hi) / b_hi)
                print(f"{graph} {mech} rep {r}: {b_lo:.6f} {b_hi:.6f} rel {rel[-1]:.2e}")
    rel = np.asarray(rel)
    print(f"max relative difference {rel.max():.2e}; median {np.median(rel):.2e}; "
          f"within 0.1%: {int((rel <= 1e-3).sum())} of {len(rel)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
