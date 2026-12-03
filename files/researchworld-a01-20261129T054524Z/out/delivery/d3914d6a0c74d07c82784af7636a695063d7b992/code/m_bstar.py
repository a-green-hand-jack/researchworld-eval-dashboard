"""E2, second panel: the minimal feasible boost B* against m on random subsets of the boards (sigma units).

For each board and each m on the R4 grid, the subsets are the R4 draws (HELM: the first budget's draws of r4_helm.py,
which come from seed 20261129 before any other draw; OLLB leaf: the draws of r1_r4_ollb_sub.py, recorded by
ollb_sub_draws.py), and the full board (m = 57 subjects; m = 37 leaves) as one draw. For each target (HELM: every
model; OLLB leaf: the top-30 by the official aggregate) and each rule, the row gives the minimal boost B* in sigma units
of the subset's own full-board sigma_j (r5_units.sigma_units on the whole board, sliced to the subset's tasks), the
cost sum_t d_t / sigma_t at B*, the breadth at B*, the per-task depth cost / m, and the cluster of the target (HELM:
organisation, as in r1_common_b.py; OLLB leaf: family, as in r1_r4_ollb_sub.py). The bisection is r5_units.bisect with
the same 24 steps as R5. Writes results/<board>_m_bstar__<rule>.csv, one file per rule so that rules run as separate
jobs; rows are written per m as they finish.

Run: python3 m_bstar.py --board helm|ollb_sub --rule mean [--draws 40] [--iters 24] [--max-draws K]
  --draws K keeps the first K of the 40 R4 draws of each m; --max-draws is the same, for MILP rules on fewer draws
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r5_units as R5  # noqa: E402

SEED = 20261129
HELM_M = [5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53]  # odd subset sizes; the full board (57) is one draw
OLLB_M = [5, 9, 13, 17, 21, 25, 29, 33]  # the full leaf board (37) is one draw
R4_DRAWS = 40  # the number of draws per m in the R4 runs (the stream is advanced by all of them)
RULES = ["mean", "median", "maximin", "plurality", "mean_rank", "win_rate", "copeland"]
FIELDS = ["board", "m", "draw", "target", "cluster", "rule", "feasible", "bstar", "breadth", "cost", "depth", "verified"]


def helm_draws(T):
    """The R4 subsets for the first budget (r4_helm.py draws 40 per m from the same stream, budget B_mean first)."""
    rng = np.random.default_rng(SEED)
    out = []
    for m in HELM_M:
        for dr in range(R4_DRAWS):
            out.append((m, dr, np.sort(rng.choice(T, size=m, replace=False))))
    out.append((T, 0, np.arange(T)))
    return out


def ollb_draws(T):
    """The R4 subsets of the pre-registered budget, as recorded by ollb_sub_draws.py."""
    path = os.path.join(HERE, "results", "ollb_sub_r4_draws.csv")
    out = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["budget"] == "pre-registered" and int(r["m"]) in OLLB_M:
                out.append((int(r["m"]), int(r["draw"]), np.array([int(c) for c in r["cols"].split()])))
    out.append((T, 0, np.arange(T)))
    return out


def board(name):
    """Scores (models x tasks), model names, the scale maximum, the target list, the clusters and the subset draws."""
    if name == "helm":
        from load_helm import load
        from r1_common_b import org_of
        d = load()
        S, names = d["scores"], d["models"]
        targets = list(range(len(names)))
        clusters = [org_of(n) for n in names]
        return S, names, 1.0, targets, clusters
    from load_ollb_sub import load
    import r1_r4_ollb_sub as R
    d = load()
    S, names = d["leaves"], d["models"]
    off = d["meta"]["average"].to_numpy(dtype=float)
    targets = list(np.argsort(-off)[:30])
    clusters = R.families(d)
    return S, names, d["top"], targets, clusters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb_sub"], required=True)
    ap.add_argument("--rule", choices=RULES, required=True)
    ap.add_argument("--draws", type=int, default=R4_DRAWS)
    ap.add_argument("--max-draws", type=int, default=None)
    ap.add_argument("--iters", type=int, default=24)
    args = ap.parse_args()
    S, names, top, targets, clusters = board(args.board)
    sig = R5.sigma_units(S)
    assert (sig > 0).all(), "every task needs a positive full-board sigma"
    T = S.shape[1]
    draws = helm_draws(T) if args.board == "helm" else ollb_draws(T)
    keep = min(args.draws, args.max_draws or args.draws)
    draws = [x for x in draws if x[1] < keep or x[0] == T]
    tag = "helm" if args.board == "helm" else "ollb_sub"
    out = os.path.join(HERE, "results", f"{tag}_m_bstar__{args.rule}.csv")
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(FIELDS)
        for m, dr, cols in draws:
            Ss, h = S[:, cols], sig[cols]
            for g in targets:
                B, res = R5.bisect(args.rule, Ss, g, top, h, 1, None, args.iters)
                if B is None:
                    row = [tag, m, dr, names[g], clusters[g], args.rule, 0, "", "", "", "", 0]
                else:
                    cost, br, good = res
                    row = [tag, m, dr, names[g], clusters[g], args.rule, 1, f"{B:.10g}", br, f"{cost:.10g}",
                           f"{cost / m:.10g}", int(good)]
                wr.writerow(row)
            f.flush()
            print("m", m, "draw", dr, "done", round(time.time() - t0, 1), "s", flush=True)
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
