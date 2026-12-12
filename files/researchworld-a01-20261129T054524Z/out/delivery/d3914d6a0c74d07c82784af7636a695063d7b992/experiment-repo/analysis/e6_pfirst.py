"""E6: P(first) of the optimal plan under score noise, by Monte Carlo (Brief E6).

For each target and rule, the plan is the points-unit cheapest feasible plan at the target's B* (read from
results/r5_<board>_points__<rule>.csv and re-solved, so the plan is exact; the re-solved cost is checked against the file).
Noise is added to every reported score: cell (m, t) is S[m, t] + se[m, t] * z, z ~ N(0, 1), with se the binomial sd
sqrt(p (1 - p) / n) on HELM (n = the subject's eval count) and the results-file stderr on the OLLB boards. On the
benchmark board the stderr is joined from load_ollb_sub by model name; the 16 models without a results file get the
column median stderr. The target's score is S[g] + d (the investment is taken as delivered exactly); its measured
score carries the same noise. P(first) is the share of draws in which the target is strictly first under the rule.
The draws are common across targets and rules (common random numbers).

Run: python3 e6_pfirst.py --board helm|ollb|ollb_sub [--draws 2000] [--seed 0] [--rules ...]
Writes results/e6_<board>__<rule>.csv, one row per target.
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
from rules import SCORE, first_place, score_mean, verify  # noqa: E402

FIELDS = ["board", "rule", "target", "official_rank", "bstar", "cost_at_bstar", "cost_file", "verified", "p_first",
          "mc_se", "draws"]


def noise_sd(board, S, n, names, top):
    """Standard error of each reported score, per cell, in the board's units (fractions on HELM, points on OLLB)."""
    if board == "helm":
        p = S / top
        return np.sqrt(p * (1 - p) / n[None, :])  # binomial over the subject's eval count
    from load_ollb_sub import load
    d = load()
    idx = {m: i for i, m in enumerate(d["models"])}
    se_all = d["leaf_se"] if board == "ollb_sub" else d["bench_se"]
    se = np.full(S.shape, np.nan)
    missing = 0
    for row, name in enumerate(names):
        if name in idx:
            se[row] = se_all[idx[name]]
        else:
            missing += 1
    se[np.isnan(se).all(axis=1)] = np.nanmedian(se, axis=0)  # models without results: column median stderr
    if np.isnan(se).any():
        raise SystemExit(f"{int(np.isnan(se).sum())} cells without a stderr")
    print("stderr joined by name; models without results (median stderr imputed):", missing, flush=True)
    return se


def p_first(rule, S, g, dvec, cap, se, n, Z):
    """Share of noise draws (Z, shape draws x models x tasks) in which model g is strictly first after the plan."""
    base = S.copy()
    base[g] = np.minimum(cap, S[g] + dvec)
    hits = 0
    for z in Z:
        Sn = base + se * z
        scores = score_mean(Sn, n) if rule == "micro" else SCORE[rule](Sn)
        hits += first_place(scores, g)
    return hits / len(Z)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb", "ollb_sub"], required=True)
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rules", nargs="+", default=None)
    args = ap.parse_args()
    S, names, top, official, n = R5.load_board(args.board)
    sigma = R5.sigma_units(S)
    se = noise_sd(args.board, S, n, names, top)
    order = np.argsort(-official)
    k = R5.TOP_K[args.board]
    targets = order if k == 0 else order[:k]
    rng = np.random.default_rng(args.seed)
    Z = rng.standard_normal((args.draws,) + S.shape)
    rules = args.rules or R5.RULES[args.board]
    t0 = time.time()
    for rule in rules:
        src = os.path.join(HERE, "results", f"r5_{args.board}_points__{rule}.csv")
        with open(src, newline="") as f:
            ref = {row["target"]: row for row in csv.DictReader(f)}
        out = os.path.join(HERE, "results", f"e6_{args.board}__{rule}.csv")
        t1 = time.time()
        with open(out, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=FIELDS)
            wr.writeheader()
            for g in targets:
                row_ref = ref[names[g]]
                if row_ref["bstar"] == "":
                    continue
                h, gamma = R5.unit_scale("points", S, g, top, sigma)
                B = float(row_ref["bstar"])
                # the file rounds B* to 6 decimals, which can fall just below the feasible endpoint; B* + 1e-6 is feasible
                cap = R5.cap_at(S, g, B + 1e-6, top, h)
                cost, br, ok, dvec = R5.solve(rule, S, g, cap, h, gamma, n)
                good, _ = verify(S, g, dvec, "micro" if rule == "micro" else rule, cap=cap,
                                 w=n if rule == "micro" else None)
                p = p_first(rule, S, g, dvec, cap, se, n, Z)
                wr.writerow({"board": args.board, "rule": rule, "target": names[g],
                             "official_rank": int(1 + (official > official[g]).sum()), "bstar": f"{B:.6f}",
                             "cost_at_bstar": f"{cost:.6f}", "cost_file": row_ref["cost_at_bstar"],
                             "verified": int(bool(good) and ok), "p_first": f"{p:.4f}",
                             "mc_se": f"{np.sqrt(p * (1 - p) / args.draws):.4f}", "draws": args.draws})
                f.flush()
        print(rule, "done", round(time.time() - t1, 1), "s; wrote", out, flush=True)
    print("all rules done in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
