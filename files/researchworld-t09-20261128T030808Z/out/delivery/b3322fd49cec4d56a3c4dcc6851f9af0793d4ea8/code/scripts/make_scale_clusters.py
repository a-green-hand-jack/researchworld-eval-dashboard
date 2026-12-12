"""Cluster-scale sweep (pre-registration rev. 6): Louvain clusterings of the same graphs at several mean cluster sizes.

Usage: python3 scripts/make_scale_clusters.py GRAPHS_DIR
For each graph and each target mean size s, the Louvain resolution (a grid from 0.01 to 2048) whose cluster count is
nearest n / s is kept; the achieved mean size is recorded in scale_clusters.json. Labels go to <graph>_clusters_s<s>.npy.
The graphs are rebuilt with the same construction and seed as make_graphs.py.
"""

import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_sim import graphs  # noqa: E402
from make_graphs import SEED, SYNTHETIC_N  # noqa: E402

GRAPHS = ("sbm_sparse", "sbm_dense", "ws", "ba")
SIZES = (5, 20, 50, 200, 500)
RESOLUTIONS = np.geomspace(0.01, 2048, 60)


def main(graphs_dir):
    out = Path(graphs_dir)
    meta = {}
    for name in GRAPHS:
        G = graphs.synthetic(name, SYNTHETIC_N, SEED)
        n = G.number_of_nodes()
        partitions = []
        for r in RESOLUTIONS:
            comms = nx.community.louvain_communities(G, resolution=float(r), seed=SEED)
            partitions.append((float(r), comms))
        for s in SIZES:
            target = n / s
            resolution, comms = min(partitions, key=lambda rc: abs(len(rc[1]) - target))
            labels = np.empty(n, dtype=int)
            for k, members in enumerate(comms):
                labels[list(members)] = k
            np.save(out / f"{name}_clusters_s{s}.npy", labels)
            meta[f"{name}_s{s}"] = dict(graph=name, target_size=s, clusters=len(comms),
                                        achieved_mean_size=round(n / len(comms), 2), resolution=round(resolution, 3))
            print(name, s, meta[f"{name}_s{s}"], flush=True)
    (out / "scale_clusters.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
