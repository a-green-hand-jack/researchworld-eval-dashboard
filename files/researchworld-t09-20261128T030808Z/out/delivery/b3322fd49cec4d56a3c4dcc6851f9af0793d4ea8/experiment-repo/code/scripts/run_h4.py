"""H4 (pre-registration rev. 11): REG-A on an observed graph with a fraction q of wrong edges, against the true graph.

Usage: python3 scripts/run_h4.py GRAPH GRAPHS_DIR OUT_DIR [--reps 500]

For each q in Q_LEVELS the observed graph is the true graph after q m / 2 degree-preserving double edge swaps, drawn with
the seed of "h4|GRAPH|q". Every mechanism runs on the H6b cell of the graph (p = 1/2, gamma = 1, sigma = 1, seeded as
run_grid.py's h6b suite): outcomes from the true graph, REG-A's range 1 and range 1+2 exposures from the observed one.
Writes OUT_DIR/h4_GRAPH.csv.gz, one row per (q, mechanism, replication).
"""

import argparse
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, graphs, study  # noqa: E402
from run_grid import cell_label, cell_seed  # noqa: E402

Q_LEVELS = (0.0, 0.05, 0.1, 0.2, 0.4)
P, GAMMA, SIGMA = 0.5, 1.0, 1.0


def kept_share(A_true, A_obs):
    """Share of the true graph's undirected edges still present in the observed graph."""
    true = set(zip(*_upper_edges(A_true)))
    obs = set(zip(*_upper_edges(A_obs)))
    return len(true & obs) / len(true)


def _upper_edges(A):
    coo = A.tocoo()
    keep = coo.row < coo.col
    return coo.row[keep], coo.col[keep]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("graph")
    ap.add_argument("graphs_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--reps", type=int, default=500)
    args = ap.parse_args()

    net_true, _ = study.load_network(args.graphs_dir, args.graph)
    A_true = net_true.A
    frames = []
    for q in Q_LEVELS:
        if q == 0:
            A_obs = A_true
        else:
            A_obs = graphs.rewire_swaps(A_true, q, np.random.default_rng(zlib.crc32(f"h4|{args.graph}|{q}".encode())))
        net_obs = dgp.Network(A_obs, graphs.row_normalized(A_obs))
        kept = kept_share(A_true, A_obs)
        print(f"{args.graph} q={q}: kept {kept:.4f} of the true edges", flush=True)
        for mech in dgp.MECHANISMS:
            label = cell_label(args.graph, mech, P, GAMMA, "bernoulli", SIGMA)
            df = study.run_cell_h4(net_true, net_obs, args.graph, mech, P, GAMMA, args.reps, cell_seed(label),
                                   sigma=SIGMA)
            df["q"] = q
            df["kept"] = kept
            frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(f"{args.out_dir}/h4_{args.graph}.csv.gz", index=False, float_format="%.10g")


if __name__ == "__main__":
    main()
