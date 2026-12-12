"""Internal review M4: is the plurality reversal between the boards a property of the rule or of the board?

The finding: plurality is the cheapest rule on HELM (its minimal boost is below the mean's) and the dearest on both
OLLB boards (above the mean's). This script varies the one thing that differs most between the boards and that the
plurality rule reads directly: the rival set. Plurality compares the target's count of task wins with the count of
every rival on the board, so its minimal boost depends on the number of rivals and on how many tasks the strongest rival
holds. The mean rule compares only with the best rival's mean. Subsampling the rivals of a board to the other board's
size tests whether the count of rivals moves the price ratio.

For each target, and each draw, the rivals are a uniform random subset of the other models on the board of size N - 1
(the target plus N - 1 rivals). The task set and the unit are the full board's: sigma_j is the full-board standard
deviation of task j, as in m_bstar.py, so only the rival set changes. The bisection is the R5 bisection (24 steps). The
rows also record the wins of the strongest rival (c_max) and of the target (k0) on the subsample, which is what the
plurality constraint compares. Full-board rows (N = all models) are not drawn here; they come from the existing files
(HELM: results/helm_m_bstar__<rule>.csv at m = 57; OLLB leaf: results/ollb_sub_m_bstar__<rule>.csv at m = 37).

Boards: HELM MMLU (79 models, 57 subjects; targets all 79, and the top 30 by the mean score) and the OLLB leaf board (2,163
models, 37 leaves; targets the top 30 by the official average, as in m_bstar.py). The top-30 subset is the one the
leaf R1 uses; HELM has no official aggregate, so its top 30 are by the macro mean.

Run: python3 rival_cause.py --board helm|ollb_sub --n RIVALS [--draws 10]   (one job per board and N)
Writes results/rival_cause_<board>_N<N>.csv: board, N, draw, target, rule, feasible, bstar, cost, breadth, cmax, k0.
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
from rules import score_plurality, score_mean  # noqa: E402

SEED = 20261201
RULES = ["mean", "plurality"]
FIELDS = ["board", "N", "draw", "target", "rule", "feasible", "bstar", "cost", "breadth", "cmax", "k0"]


def board(name):
    """Scores (models x tasks), model names, the scale maximum, the target indices and the full-board sigma."""
    if name == "helm":
        from load_helm import load
        d = load()
        S, names = d["scores"], d["models"]
        top_targets = list(np.argsort(-score_mean(S))[:30])
        return S, names, 1.0, top_targets
    from load_ollb_sub import load
    d = load()
    S, names = d["leaves"], d["models"]
    off = d["meta"]["average"].to_numpy(dtype=float)
    return S, names, d["top"], list(np.argsort(-off)[:30])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb_sub"], required=True)
    ap.add_argument("--n", type=int, required=True, help="models on the board in each draw, the target included")
    ap.add_argument("--draws", type=int, default=10)
    ap.add_argument("--iters", type=int, default=24)
    args = ap.parse_args()
    S, names, top, top30 = board(args.board)
    M, T = S.shape
    assert 2 <= args.n < M, "a full board (N = all models) is read from the existing m-experiment files"
    sig = R5.sigma_units(S)
    assert (sig > 0).all()
    rng = np.random.default_rng(SEED + args.n)
    # the HELM rows cover all 79 targets as well as the top 30; the leaf rows cover its top 30
    targets = list(range(M)) if args.board == "helm" else top30
    t0 = time.time()
    out = os.path.join(HERE, "results", f"rival_cause_{args.board}_N{args.n}.csv")
    with open(out, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(FIELDS)
        for dr in range(args.draws):
            for g in targets:
                others = np.delete(np.arange(M), g)
                rivals = rng.choice(others, size=args.n - 1, replace=False)
                Ss = S[np.concatenate([[g], rivals])]
                wins = score_plurality(Ss)
                cmax, k0 = wins[1:].max(), wins[0]
                for rule in RULES:
                    B, res = R5.bisect(rule, Ss, 0, top, sig, 1, None, args.iters)
                    if B is None:
                        row = [args.board, args.n, dr, names[g], rule, 0, "", "", "", int(cmax), int(k0)]
                    else:
                        cost, br, good = res
                        row = [args.board, args.n, dr, names[g], rule, 1, f"{B:.10g}", f"{cost:.10g}", br,
                               int(cmax), int(k0)]
                    wr.writerow(row)
            f.flush()
            print("draw", dr, "done", round(time.time() - t0, 1), "s", flush=True)
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
