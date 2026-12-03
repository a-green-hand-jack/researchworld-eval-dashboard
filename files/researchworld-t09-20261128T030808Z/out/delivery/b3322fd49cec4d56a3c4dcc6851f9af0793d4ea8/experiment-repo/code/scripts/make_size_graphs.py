"""Synthetic SBM graphs at the sample sizes of the sample-size sweep (same construction as make_graphs.py).

Usage: python3 scripts/make_size_graphs.py OUT_DIR
"""

import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_sim import graphs  # noqa: E402
from make_graphs import SEED, cluster_labels  # noqa: E402

SIZES = (500, 8000)


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for n in SIZES:
        name = f"sbm_sparse_n{n}"
        G = graphs.synthetic("sbm_sparse", n, SEED)
        labels, resolution = cluster_labels(G, SEED)
        sp.save_npz(out / f"{name}_A.npz", graphs.to_csr(G))
        np.save(out / f"{name}_clusters.npy", labels)
        print(name, G.number_of_nodes(), G.number_of_edges(), int(labels.max() + 1), resolution, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
