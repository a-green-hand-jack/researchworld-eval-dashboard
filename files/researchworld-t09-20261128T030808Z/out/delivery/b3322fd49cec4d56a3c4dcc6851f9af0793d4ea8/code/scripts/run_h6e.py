"""H6e (pre-registration rev. 12): data-only extrapolation validation on the H6b cells of one graph.

Usage: python3 scripts/run_h6e.py GRAPH GRAPHS_DIR OUT_DIR [--reps 500]

Every mechanism at every p in P_LEVELS, gamma 1, sigma 1, Bernoulli assignment, seeded as the H6b suite (run_grid.py),
so the range-1 estimates equal H6b's. Writes OUT_DIR/h6e_GRAPH.csv.gz, one row per (mechanism, p, replication).
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, study  # noqa: E402
from run_grid import P_LEVELS, cell_label, cell_seed  # noqa: E402

GAMMA, SIGMA = 1.0, 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("graphs_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--reps", type=int, default=500)
    args = ap.parse_args()

    net, _ = study.load_network(args.graphs_dir, args.graph)
    frames = []
    for mech in dgp.MECHANISMS:
        for p in P_LEVELS:
            label = cell_label(args.graph, mech, p, GAMMA, "bernoulli", SIGMA)
            frames.append(study.run_cell_h6e(net, args.graph, mech, p, GAMMA, args.reps, cell_seed(label), sigma=SIGMA))
            print(f"{args.graph} {mech} p={p}: {args.reps} replications", flush=True)
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(f"{args.out_dir}/h6e_{args.graph}.csv.gz", index=False, float_format="%.10g")


if __name__ == "__main__":
    main()
