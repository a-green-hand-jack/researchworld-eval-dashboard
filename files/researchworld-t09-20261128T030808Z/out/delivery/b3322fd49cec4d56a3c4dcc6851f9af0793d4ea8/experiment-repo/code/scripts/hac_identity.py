"""Why the two-step network HAC cannot see the design variance on dense graphs (pre-registration rev. 7).

Usage: python3 scripts/hac_identity.py GRAPHS_DIR GRAPH [GRAPH ...]

For the per-arm REG-A estimate tau-hat = sum_i c_i y_i, the scores are u_i = c_i e_i. Within each arm the OLS residuals
are orthogonal to the regressors, so the scores sum to zero within each arm (and so overall). With K the two-step
indicator (K = 1 - F, F marks the pairs more than two steps apart), u'Ku = (sum u)^2 - u'Fu = -u'Fu. The two-step HAC
variance is therefore minus the sum over far pairs of u_i u_j: it is not a sum over the near pairs. This script checks
the identity on the realised graphs (linear mechanism, sigma 1, Bernoulli p = 1/2, one seed per graph) and reports,
per graph, the arm sums, the two-step HAC variance, the far-pair sum, the HC variance (sum of u_i^2) and the mean size
of the two-step neighbourhood.
"""

import sys
import zlib
from pathlib import Path

import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, estimators, graphs  # noqa: E402
from gate_sim.graphs import row_normalized  # noqa: E402

SEED = 20261128


def main(graphs_dir, names):
    print(f"{'graph':16s} {'sum_arm0':>10s} {'sum_arm1':>10s} {'V_HAC':>10s} {'-far_sum':>10s} {'sum_u2_HC':>10s} "
          f"{'HAC/HC':>7s} {'|N2| mean':>9s}")
    for name in names:
        A = sp.load_npz(f"{graphs_dir}/{name}_A.npz").tocsr()
        net = dgp.Network(A, row_normalized(A))
        K = estimators.two_hop_kernel(A)
        rng = np.random.default_rng([SEED, zlib.crc32(name.encode())])
        z, y = dgp.draw(net, "linear", 0.5, 1.0, 1.0, 1.0, rng)
        _, _, _, (c, resid) = estimators.per_arm(net, z, y)
        u = c * resid
        V = float(u @ (K @ u))
        # far pairs: u'Fu = (sum u)^2 - u'Ku, since F = J - K with J the all-ones matrix
        far = float(u.sum()) ** 2 - V
        n2 = K.sum() / A.shape[0]
        hc = float(np.sum(u ** 2))
        print(f"{name:16s} {u[z == 0].sum():10.2e} {u[z == 1].sum():10.2e} {V:10.5f} {-far:10.5f} {hc:10.5f} "
              f"{V / hc:7.3f} {n2:9.1f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
