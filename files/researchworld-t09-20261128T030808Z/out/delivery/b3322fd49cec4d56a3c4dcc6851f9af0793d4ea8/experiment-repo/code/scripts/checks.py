"""Validation checks run before the main study. Each check tests the implementation against a known answer.

Usage: python3 scripts/checks.py GRAPHS_DIR > results/checks.txt
"""

import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gate_sim import dgp, estimators, study  # noqa: E402


def mc_check(label, values, target):
    values = np.asarray(values)
    bias = values.mean() - target
    mcse = values.std(ddof=1) / np.sqrt(len(values))
    ok = abs(bias) <= 3 * mcse
    print(f"{label}: mean={values.mean():.4f} target={target:.4f} bias={bias:+.4f} MCSE={mcse:.4f} "
          f"{'PASS' if ok else 'FAIL'}", flush=True)
    return ok


def main(graphs_dir):
    results = []
    net, cl = study.load_network(graphs_dir, "sbm_sparse")

    # 1. Truths in closed form: endpoints fixed by construction, interaction and two-hop add their own term.
    for mech, want in [("linear", 2.0), ("saturating", 2.0), ("sigmoid", 2.0),
                       ("interaction", 3.0), ("two_hop", 3.0), ("equilibrium", 2.0)]:
        got = dgp.gate_truth(net, mech, 1.0, 1.0)
        ok = abs(got - want) < 1e-9
        results.append(ok)
        print(f"truth {mech}: {got:.9f} want {want} {'PASS' if ok else 'FAIL'}", flush=True)

    # 2. Neumann series against a direct sparse solve of (I - rho W) m = rhs.
    rng = np.random.default_rng(7)
    z = rng.binomial(1, 0.5, net.n).astype(float)
    rhs = z + rng.normal(size=net.n)
    rho = 0.5
    direct = spla.spsolve((sp.identity(net.n) - rho * net.W).tocsc(), rhs)
    err = np.max(np.abs(net.neumann(rhs, rho) - direct))
    ok = err < 1e-9
    results.append(ok)
    print(f"neumann vs direct solve: max abs err {err:.2e} {'PASS' if ok else 'FAIL'}", flush=True)

    # 3. Exposure variance follows p(1-p)/d in a dense-enough random graph (the identifying variation for REG-A).
    netd, _ = study.load_network(graphs_dir, "sbm_dense")
    zs = rng.binomial(1, 0.3, (400, netd.n)).astype(float)
    e1 = np.array([netd.W @ zz for zz in zs])
    emp = e1.var(axis=0).mean()
    theo = np.mean(0.3 * 0.7 / np.asarray(netd.A.sum(axis=1)).ravel())
    ratio = emp / theo
    ok = 0.9 < ratio < 1.1
    results.append(ok)
    print(f"exposure variance / (p(1-p)/d): {ratio:.3f} {'PASS' if ok else 'FAIL'}", flush=True)

    # 4. Linear mechanism: REG-A (per-arm) unbiased (implementation test) and HC SE calibrated.
    reps = 400
    df = study.run_cell(net, cl, "sbm_sparse", "linear", 0.5, 1.0, reps=reps, seed=101, gbm=False)
    a = df[df.method == "REG-A"]
    results.append(mc_check("REG-A linear, unbiased", a.est.values, 2.0))
    sd = a.est.std(ddof=1)
    cal = a.se_hc.mean() / sd
    ok = 0.85 < cal < 1.15
    results.append(ok)
    print(f"REG-A linear: mean HC SE / empirical SD = {cal:.3f} {'PASS' if ok else 'FAIL'}", flush=True)

    # 5. DM under linear interference estimates the direct effect (tau = 1), not the GATE (2).
    dm = df[df.method == "DM"]
    results.append(mc_check("DM linear, target direct effect", dm.est.values, 1.0))

    # 6. Strict exposure HT under linear interference: the event fixes each unit's outcome, so HT is unbiased.
    ht = df[df.method == "HT-q1.0"]
    results.append(mc_check("HT strict linear, unbiased", ht.est.dropna().values, 2.0))

    # 7. Equilibrium: REG-A is biased (feedback beyond one hop), so the check is that the bias is detected;
    #    REG-O, correctly specified for the linear-in-means model, is unbiased.
    de = study.run_cell(net, cl, "sbm_sparse", "equilibrium", 0.5, 1.0, reps=200, seed=102, gbm=False)
    ae = de[de.method == "REG-A"]
    bias_eq = ae.est.mean() - 2.0
    mcse_eq = ae.est.std(ddof=1) / np.sqrt(len(ae))
    ok = abs(bias_eq) > 3 * mcse_eq
    results.append(ok)
    print(f"REG-A equilibrium: bias {bias_eq:+.4f} MCSE {mcse_eq:.4f} (nonzero expected) {'PASS' if ok else 'FAIL'}", flush=True)
    oe = de[de.method == "REG-O"]
    results.append(mc_check("REG-O equilibrium (correct form), unbiased", oe.est.values, 2.0))

    # 6. Undefined fits: a cluster draw that leaves an arm empty (or pooled columns without rank) gives missing values,
    # not an error, so the cluster designs with few clusters run to the end.
    z_empty = np.zeros(net.n, dtype=int)
    y = np.zeros(net.n)
    est, se, _, _ = estimators.per_arm(net, z_empty, y)
    pooled = estimators.pooled(net, "REG-L", "linear", 1.0, z_empty, y)
    ok = bool(np.isnan(est) and np.isnan(se) and np.isnan(pooled[0]) and np.isnan(pooled[1]))
    results.append(ok)
    print(f"undefined fits (all-control draw) are missing: {'PASS' if ok else 'FAIL'}", flush=True)

    print(f"\n{sum(results)}/{len(results)} checks passed", flush=True)
    return all(results)


if __name__ == "__main__":
    ok = main(sys.argv[1])
    sys.exit(0 if ok else 1)
