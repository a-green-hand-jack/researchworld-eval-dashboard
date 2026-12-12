"""Collinearity of the two-step exposure with the one-step exposure, under cluster-randomised assignment (H5, two_hop).

Usage: python3 scripts/exposure_collinearity.py GRAPHS > RESULTS/exposure_collinearity.txt
For each graph and cluster set, draws cluster assignments (each cluster treated with probability 1/2, draws with every
cluster on one arm excluded) and reports the R^2 of the two-step exposure e2 on (1, z, e1), and the condition number of
(1, z, e1, e2). R^2 near 1 means the oracle two_hop regressor (REG-O) is nearly collinear and its coefficient on e2 is
poorly identified.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import study  # noqa: E402

CASES = [("sbm_dense", "s5"), ("sbm_dense", "s20"), ("sbm_dense", "s200"), ("sbm_dense", "s500"),
         ("sbm_sparse", "s5"), ("sbm_sparse", "s500"), ("ba", "s5"), ("ba", "s500"), ("ws", "s5")]


def main(graphs_dir, draws=300):
    print("cluster design, each cluster treated with probability 1/2; draws with one arm empty excluded")
    print(f"{'graph':12s}{'clusters':>9s}{'var(e1)':>11s}{'var(e2)':>11s}{'R2 median':>11s}{'R2 max':>9s}"
          f"{'cond median':>13s}")
    rng = np.random.default_rng(1)
    for name, cset in CASES:
        net, _ = study.load_network(graphs_dir, name, clusters_file=f"clusters_{cset}")
        cl = np.load(f"{graphs_dir}/{name}_clusters_{cset}.npy")
        rows = []
        for _ in range(draws):
            zc = rng.binomial(1, 0.5, int(cl.max()) + 1)
            if zc.min() == zc.max():
                continue
            z = zc[cl].astype(float)
            e1, e2, _ = net.exposures(z)
            X = np.column_stack([np.ones(net.n), z, e1])
            b = np.linalg.lstsq(X, e2, rcond=None)[0]
            r2 = 1 - np.var(e2 - X @ b) / np.var(e2)
            cond = np.linalg.cond(np.column_stack([X, e2]))
            rows.append((e1.var(), e2.var(), r2, cond))
        a = np.array(rows)
        print(f"{name:12s}{cset:>9s}{a[:, 0].mean():11.2e}{a[:, 1].mean():11.2e}{np.median(a[:, 2]):11.4f}"
              f"{a[:, 2].max():9.4f}{np.median(a[:, 3]):13.2e}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
