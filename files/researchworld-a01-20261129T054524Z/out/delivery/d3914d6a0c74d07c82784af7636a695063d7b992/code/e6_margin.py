"""E6 confidence variant ("first with confidence", Brief E6): the mean rule with a margin of c standard errors.

For target g and each rival r, the aggregate difference A_g - A_r has noise sd
sqrt(sum_t w_t^2 (se_gt^2 + se_rt^2)) (cells independent; the target's measured score carries its own noise). The
constraint A_g - A_r >= c * sd_r is passed to min_cost_mean as margin_r = c * sd_r, so the plan is the cheapest one
that is first with a margin of c standard errors against every rival. The ceiling is bisected as in r5_units.bisect
(points unit, uniform weights, i.e. the macro mean). The plan's margin is re-checked on the scores, and its P(first)
is then estimated by the same Monte Carlo as e6_pfirst.py (common random numbers), which tests the Gaussian
approximation behind the margin.

Run: python3 e6_margin.py --board helm|ollb_sub [--c 1.0 1.645] [--draws 2000] [--seed 0]
Writes results/e6m_<board>__mean.csv, one row per target and c.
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
from e6_pfirst import noise_sd, p_first  # noqa: E402
from rules import min_cost_mean  # noqa: E402

FIELDS = ["board", "rule", "target", "official_rank", "c", "bstar_c", "cost_c", "breadth_c", "margin_ok",
          "p_first", "mc_se", "draws", "bstar_points", "cost_points"]


def margin_vector(S, g, se, c, w):
    """c times the sd of A_g - A_r for every model r (entry g is not used)."""
    var_rows = (se ** 2) @ (w ** 2)
    var_g = float((se[g] ** 2) @ (w ** 2))
    return c * np.sqrt(var_rows + var_g)


def bisect_margin(S, g, top, margin, iters):
    """Smallest B at which the cheapest margin-constrained plan exists (points unit, macro mean).
    Returns (B, (cost, breadth, margin_ok, dvec)) or (None, None)."""
    T = S.shape[1]
    w = np.full(T, 1.0 / T)
    h = np.ones(T)

    def feas(B):
        cap = R5.cap_at(S, g, B, top, h)
        cost, br, ok, dvec = min_cost_mean(S, g, None, cap, None, 1, margin=margin)
        if not ok:
            return False, None
        S2 = S.copy()
        S2[g] = np.minimum(cap, S[g] + dvec)
        A2 = S2 @ w
        slack = A2[g] - (A2 + margin)  # A_g - A_r - margin_r, for every rival r
        slack[g] = np.inf
        margin_ok = bool((slack >= -1e-9).all())
        return True, (float(dvec.sum()), int((dvec > 0).sum()), margin_ok, dvec)

    hi = float((top - S[g]).max())
    ok, res = feas(hi)
    if not ok:
        return None, None
    ok0, res0 = feas(0.0)
    if ok0:
        return 0.0, res0
    lo = 0.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok, r = feas(mid)
        if ok:
            hi, res = mid, r
        else:
            lo = mid
    return hi, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["helm", "ollb_sub"], required=True)
    ap.add_argument("--c", nargs="+", type=float, default=[1.0, 1.645])
    ap.add_argument("--draws", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--iters", type=int, default=24)
    args = ap.parse_args()
    S, names, top, official, n = R5.load_board(args.board)
    se = noise_sd(args.board, S, n, names, top)
    m, T = S.shape
    w = np.full(T, 1.0 / T)
    order = np.argsort(-official)
    k = R5.TOP_K[args.board]
    targets = order if k == 0 else order[:k]
    rng = np.random.default_rng(args.seed)  # same draws as e6_pfirst.py
    Z = rng.standard_normal((args.draws, m, T))
    with open(os.path.join(HERE, "results", f"r5_{args.board}_points__mean.csv"), newline="") as f:
        ref = {row["target"]: row for row in csv.DictReader(f)}
    out = os.path.join(HERE, "results", f"e6m_{args.board}__mean.csv")
    t0 = time.time()
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        for g in targets:
            for c in args.c:
                margin = margin_vector(S, g, se, c, w)
                B, res = bisect_margin(S, g, top, margin, args.iters)
                row = {"board": args.board, "rule": "mean", "target": names[g],
                       "official_rank": int(1 + (official > official[g]).sum()), "c": c, "draws": args.draws,
                       "bstar_points": ref[names[g]]["bstar"], "cost_points": ref[names[g]]["cost_at_bstar"]}
                if B is not None:
                    cost, breadth, margin_ok, dvec = res
                    cap = R5.cap_at(S, g, B, top, np.ones(T))
                    p = p_first("mean", S, g, dvec, cap, se, n, Z)
                    row.update({"bstar_c": f"{B:.6f}", "cost_c": f"{cost:.6f}", "breadth_c": breadth,
                                "margin_ok": int(margin_ok), "p_first": f"{p:.4f}",
                                "mc_se": f"{np.sqrt(p * (1 - p) / args.draws):.4f}"})
                wr.writerow(row)
                f.flush()
        print("done", round(time.time() - t0, 1), "s; wrote", out, flush=True)


if __name__ == "__main__":
    main()
