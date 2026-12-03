"""Degree-sweep graphs (pre-registration rev. 6): random-regular and Erdos-Renyi graphs at fixed mean degree d.

Usage: python3 scripts/make_degree_graphs.py OUT_DIR
Random-regular graphs have degree exactly d; Erdos-Renyi graphs have mean degree d. Both are reduced to their largest
component and get the base Louvain clusters (make_graphs.cluster_labels), as the other synthetic graphs do.
"""

import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_sim import graphs  # noqa: E402
from make_graphs import SEED, cluster_labels  # noqa: E402

SPECS = [("rr", d, 2000) for d in (5, 10, 20, 40, 80)] + [("er", d, 2000) for d in (5, 10, 20, 40, 80)]
SPECS += [("rr", 40, 5000), ("er", 40, 5000)]
# Bridge graphs (pre-registration rev. 7): random-regular at d = 3 and 4, for the projection suite only, so that the rr
# curve can be read at the harmonic-mean degree of er d = 5 (3.88) by interpolation
SPECS += [("rr", 3, 2000), ("rr", 4, 2000)]


def build(family, d, n, seed):
    if family == "rr":
        G = nx.random_regular_graph(d, n, seed=seed)
    else:
        G = nx.gnp_random_graph(n, d / (n - 1), seed=seed)
    return graphs._largest_component(G)


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    meta = {}
    for family, d, n in SPECS:
        name = f"{family}_d{d}_n{n}"
        seed = int(np.random.default_rng([SEED, d, n, family == "er"]).integers(2**31))
        G = build(family, d, n, seed)
        A = graphs.to_csr(G)
        labels, resolution = cluster_labels(G, SEED)
        sp.save_npz(out / f"{name}_A.npz", A)
        np.save(out / f"{name}_clusters.npy", labels)
        deg = np.asarray(A.sum(axis=1)).ravel()
        meta[name] = dict(family=family, d=d, n=int(G.number_of_nodes()), mean_degree=round(float(deg.mean()), 3),
                          min_degree=int(deg.min()), max_degree=int(deg.max()), clusters=int(labels.max() + 1),
                          resolution=resolution)
        print(name, meta[name], flush=True)
    (out / "degree_graphs.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
