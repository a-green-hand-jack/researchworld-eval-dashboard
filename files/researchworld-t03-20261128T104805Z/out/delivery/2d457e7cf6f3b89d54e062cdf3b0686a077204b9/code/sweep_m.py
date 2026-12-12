"""Background-size sweep (Brief s3: m = 50 background rows, same for estimator and target; does the read-out move with m?).

German GBDT seed 0, the first 30 instances of the seed-0 cell, budgets 512 and 4096, 20 reruns, three efficient arms.
m = 10, 25 and 100 are results/sweep/german_GBDT_s0_logodds_m<m>.npz (run_cell.py --m); m = 50 is the seed-0 cell's own
first 30 instances. Each m has its own target (TreeSHAP interventional on its own background), so the read-out is scored
twice: against the target at its own m (the estimator's accuracy at that background size) and against the m = 50 target
(how the answer moves when the background does). The target shift itself is reported per m.

Output: results/tables/sweep_m.csv (m, budget, arm, metric, mean and cluster-bootstrap 95% interval over instances).
Usage (from code/): python sweep_m.py
"""
import os
import numpy as np
import pandas as pd

from analyze import KS, cluster_ci, instance_metrics, topk

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
ARMS = ["kernel_wls", "permutation", "covert_paired"]
BUDGETS = [512, 4096]
N_INST = 30
ADV = 1  # German: the positive class is the bad risk
TAU = 0.9
MAIN = os.path.join(RESULTS, "cell_german_GBDT_s0_logodds.npz")
SWEEP = {m: os.path.join(RESULTS, "sweep", f"german_GBDT_s0_logodds_m{m}.npz") for m in (10, 25, 100)}


def arm_phi(z, arm, budget):
    """(n, R, d) reruns of one arm at one budget, first N_INST instances."""
    a = list(z["arms"]).index(arm)
    b = [int(x) for x in z["budgets"]].index(budget)
    return z["phi"][:N_INST, a, b]


def main():
    rng = np.random.default_rng(0)
    main_z = np.load(MAIN, allow_pickle=True)
    t50 = main_z["target"][:N_INST]
    runs = {50: main_z}
    for m, path in SWEEP.items():
        runs[m] = np.load(path, allow_pickle=True)
    for m, z in runs.items():
        assert np.array_equal(z["inst_idx"][:N_INST], main_z["inst_idx"][:N_INST]), f"m = {m}: instances differ"

    rows = []

    def add(m, budget, arm, metric, vals):
        mean, lo, hi = cluster_ci(vals, rng)
        rows.append(dict(m=m, budget=budget, arm=arm, metric=metric, mean=mean, lo=lo, hi=hi))

    for m, z in runs.items():
        target = z["target"][:N_INST]
        shift = [not np.array_equal(topk(target[i], 3), topk(t50[i], 3)) for i in range(N_INST)]
        rel = np.linalg.norm(target - t50, axis=1) / np.linalg.norm(t50, axis=1)
        add(m, "target", "target", "top3_differs_from_m50", np.array(shift, dtype=float))
        add(m, "target", "target", "rel_L2_target_vs_m50", rel)
        for budget in BUDGETS:
            for arm in ARMS:
                phi = arm_phi(z, arm, budget)
                per = {}
                for i in range(N_INST):
                    sets_k = {k: [topk(phi[i, r], k) for r in range(phi.shape[1])] for k in KS}
                    mt = instance_metrics(phi[i], None, target[i], sets_k, ADV)
                    for key in ("top1_set", "top3_set", "top5_set", "top3_reliable_0.9", "rel_L2"):
                        per.setdefault(key, []).append(mt[key])
                    # accuracy against the m = 50 target, for the same reruns
                    per.setdefault("top3_set_vs_m50", []).append(
                        np.mean([topk(phi[i, r], 3) == topk(t50[i], 3) for r in range(phi.shape[1])]))
                for key, vals in per.items():
                    add(m, budget, arm, key, vals)
    out = os.path.join(RESULTS, "tables", "sweep_m.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False, float_format="%.4f")
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
