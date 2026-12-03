"""R = 200 check of the per-instance reliability read-out (Brief s6: per-instance statements come from the R ~ 200 subset).

The R = 20 cells classify an instance as reliable from 20 reruns (190 pairs). This script reruns the three efficient
arms (kernel_wls, permutation, covert_paired) at R = 200 on the same instances as the R = 20 cells (German GBDT: the 30
stratified instances of results/subset_german_GBDT_s0.json; stress bed: its 30 instances), checks that reruns 0..19
reproduce the R = 20 cell exactly, and reports how the reliable fraction and top-k accuracy move from R = 20 to R = 200.

Inputs: the R = 200 files written by run_cell.py (results/cell_<bed>_r200_<arm>.npz) and the R = 20 cells.
Outputs: results/tables/r200_reliability.csv (bed, arm, budget, R, metric, mean and cluster-bootstrap 95% interval over
instances, as analyze.py) and results/tables/r200_class_flips.csv (instances whose reliable class changes, R = 20 to 200).

Usage (from code/): python r200.py
"""
import json
import os
import numpy as np
import pandas as pd

from analyze import KS, ADVERSE_SIGN, cluster_ci, instance_metrics, topk

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
ARMS = ["kernel_wls", "permutation", "covert_paired"]
TAU = 0.9
# bed: (R = 20 cell, R = 200 file pattern, dataset name for the adverse sign)
BEDS = {
    "german_GBDT_s0": (os.path.join(RESULTS, "cell_german_GBDT_s0_logodds.npz"),
                       os.path.join(RESULTS, "cell_german_GBDT_s0_logodds_r200_{arm}.npz"), "german"),
    "german_planted_GBDT_s0": (os.path.join(RESULTS, "cell_german_planted_GBDT_s0_logodds.npz"),
                               os.path.join(RESULTS, "cell_german_planted_GBDT_s0_logodds_r200_{arm}.npz"), "german_planted"),
}


def positions_of(name):
    """Instance positions (among the R = 20 cell's instances) that the R = 200 files hold."""
    if name.startswith("german_GBDT"):
        return np.array(json.load(open(os.path.join(RESULTS, "subset_german_GBDT_s0.json")))["positions"])
    return None  # the whole stress-bed cell


def load_r200(pattern, arm):
    """One arm's R = 200 file: phi (N, B, R, d), the budgets, the target and the instance indices it holds."""
    z = np.load(pattern.format(arm=arm), allow_pickle=True)
    assert list(z["arms"]) == [arm], z["arms"]
    return z["phi"][:, 0], z["budgets"], z["target"], z["inst_idx"]


def agreement(sets):
    """Mean pairwise agreement of the top-k sets of the reruns (the repeatability read-out analyze.py uses)."""
    R = len(sets)
    return np.mean([sets[r] == sets[s] for r in range(R) for s in range(r + 1, R)])


def main():
    rows, flips = [], []
    rng = np.random.default_rng(0)
    for name, (cell20, pattern, dataset) in BEDS.items():
        z20 = np.load(cell20, allow_pickle=True)
        arms20 = list(z20["arms"])
        pos = positions_of(name)
        if pos is None:
            pos = np.arange(z20["target"].shape[0])
        adv = ADVERSE_SIGN[dataset]
        r200 = {arm: load_r200(pattern, arm) for arm in ARMS}
        budgets = list(r200[ARMS[0]][1])
        tgt200 = r200[ARMS[0]][2]
        print(f"{name}: {len(pos)} instances, budgets {budgets}, R = 200 instances {list(r200[ARMS[0]][3])[:5]}...")

        # reproduction: reruns 0..19 of the R = 200 files are the R = 20 cell's reruns, same instances and budgets
        ok = np.allclose(z20["target"][pos], tgt200, atol=1e-12)
        for arm in ARMS:
            ai = arms20.index(arm)
            for b, M in enumerate(budgets):
                ref = z20["phi"][pos, ai, list(z20["budgets"]).index(M), :20]
                same = np.array_equal(ref, r200[arm][0][:, b, :20])
                ok &= same
                print(f"  {arm} M={M}: reruns 0-19 identical to the R = 20 cell = {same}")
        print(f"  targets identical = {np.allclose(z20['target'][pos], tgt200, atol=1e-12)}")
        if not ok:
            raise SystemExit(f"{name}: R = 200 reruns 0..19 do not reproduce the R = 20 cell")

        for arm in ARMS:
            ai = arms20.index(arm)
            phi200 = r200[arm][0]
            for b, M in enumerate(budgets):
                bi = list(z20["budgets"]).index(M)
                views = [(20, z20["phi"][pos, ai, bi, :20]), (200, phi200[:, b])]
                flags = {20: [], 200: []}
                for R_label, phi_src in views:
                    per = {}
                    for i in range(len(pos)):
                        sets_k = {k: [topk(phi_src[i, r], k) for r in range(phi_src.shape[1])] for k in KS}
                        m = instance_metrics(phi_src[i], None, tgt200[i], sets_k, adv)
                        for key in ("top1_set", "top3_set", "top5_set", "top3_pair_agree", f"top3_reliable_{TAU}", "rel_L2"):
                            per.setdefault(key, []).append(m[key])
                        flags[R_label].append(agreement(sets_k[3]) >= TAU - 1e-9)
                    for key, vals in per.items():
                        mean, lo, hi = cluster_ci(vals, rng)
                        rows.append(dict(bed=name, arm=arm, budget=M, R=R_label, n_inst=len(pos),
                                         metric=key, mean=mean, lo=lo, hi=hi))
                f20, f200 = np.array(flags[20]), np.array(flags[200])
                flips.append(dict(bed=name, arm=arm, budget=M, n_inst=len(pos),
                                  reliable_R20=int(f20.sum()), reliable_R200=int(f200.sum()),
                                  R20_only=int(np.sum(f20 & ~f200)), R200_only=int(np.sum(~f20 & f200))))

    out = os.path.join(RESULTS, "tables")
    os.makedirs(out, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(out, "r200_reliability.csv"), index=False)
    pd.DataFrame(flips).to_csv(os.path.join(out, "r200_class_flips.csv"), index=False)
    print(f"wrote {len(rows)} rows to r200_reliability.csv and {len(flips)} rows to r200_class_flips.csv")


if __name__ == "__main__":
    main()
