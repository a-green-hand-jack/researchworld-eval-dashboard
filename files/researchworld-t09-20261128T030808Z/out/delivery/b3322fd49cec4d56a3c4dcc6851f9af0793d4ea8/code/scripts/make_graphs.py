"""Build the study's graphs (largest component) and their Louvain clusters for the cluster bootstrap.

Usage: python3 scripts/make_graphs.py RAW_DIR OUT_DIR
RAW_DIR holds socfb-Stanford3.zip and facebook_combined.txt.gz (SHA-256 values in DATA.md).
"""

import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import graphs  # noqa: E402

SEED = 20261128
SYNTHETIC_N = 2000


CLUSTER_SIZE = 50  # average units per cluster; the bootstrap needs many clusters to be stable


def cluster_labels(G, seed):
    """Louvain communities at the smallest resolution that gives clusters of about CLUSTER_SIZE units on average."""
    n = G.number_of_nodes()
    for resolution in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512):
        comms = nx.community.louvain_communities(G, resolution=resolution, seed=seed)
        if len(comms) >= n / CLUSTER_SIZE:
            break
    labels = np.empty(n, dtype=int)
    for k, members in enumerate(comms):
        labels[list(members)] = k
    return labels, resolution


def main(raw_dir, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    built = {
        "stanford3": graphs.load_stanford3(raw_dir),
        "ego_facebook": graphs.load_ego_facebook(raw_dir),
    }
    for name in ("sbm_sparse", "sbm_dense", "ba", "ws"):
        built[name] = graphs.synthetic(name, SYNTHETIC_N, SEED)
    meta = {}
    for name, G in built.items():
        A = graphs.to_csr(G)
        labels, resolution = cluster_labels(G, SEED)
        sp.save_npz(out / f"{name}_A.npz", A)
        np.save(out / f"{name}_clusters.npy", labels)
        deg = np.asarray(A.sum(axis=1)).ravel()
        meta[name] = {
            "nodes": int(G.number_of_nodes()),
            "edges": int(G.number_of_edges()),
            "mean_degree": round(float(deg.mean()), 2),
            "max_degree": int(deg.max()),
            "clusters": int(labels.max() + 1),
            "resolution": resolution,
            "isolates": int((deg == 0).sum()),
        }
        print(name, meta[name], flush=True)
    (out / "graphs.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
