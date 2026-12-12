"""Internal review M4: is the plurality reversal on the leaf board a property of its top targets?

M4 (see m4_cause.py) asked what drives the sign of plurality's price relative to the mean. Its one untested cause was
target selection: the OLLB targets are the top 30 by the official average, HELM's are the top 30 by the macro mean. This
script prices every leaf-board target, not only the top 30, with the mean and plurality rules on the full board, in the
same sigma units and by the same R5 bisection as m_bstar.py, so only the target changes. The top 30 are checked against
the m-experiment's full-board draw 0 (m = 37). Targets are grouped by official rank: the top 30 and five equal bands of
ranks 31 to 2,163.

Run: python3 m4_rank_strata.py                 (about 25 minutes; one job)
     python3 m4_rank_strata.py --summary-only  (rebuilds the summary from results/m4_rank_strata.csv)
Writes results/m4_rank_strata.csv (stratum, rank, target, rule, feasible, bstar, cost, breadth, cmax, k0) and
results/m4_rank_strata.txt (per stratum: targets, feasible, median B*, pooled plurality/mean ratio with a target bootstrap).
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
from load_ollb_sub import load  # noqa: E402
from rules import score_plurality  # noqa: E402

SEED = 20261202
RULES = ["mean", "plurality"]
STRATA = 5
ITERS = 24
BOOT = 1000
RES = os.path.join(HERE, "results")


def price(S, g, sig, top):
    """Target g first in a copy of the board; returns {rule: (B, cost, breadth, cmax, k0)} with None where infeasible."""
    M = S.shape[0]
    idx = np.concatenate([[g], np.delete(np.arange(M), g)])
    Ss = S[idx]
    wins = score_plurality(Ss)
    cmax, k0 = int(wins[1:].max()), int(wins[0])
    out = {}
    for rule in RULES:
        B, res = R5.bisect(rule, Ss, 0, top, sig, 1, None, ITERS)
        out[rule] = (None, None, None, cmax, k0) if B is None else (B, res[0], res[1], cmax, k0)
    return out


def m37_draw0(path):
    """Full-board (m = 37, draw 0) B* of each rule by target name, from the m-experiment file."""
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if int(r["m"]) == 37 and int(r["draw"]) == 0:
                out[(r["rule"], r["target"])] = (int(r["feasible"]) == 1, float(r["bstar"]) if r["bstar"] else np.nan)
    return out


def boot_ratio(bm, bp, rng):
    """Pooled plurality/mean ratio over targets (sum plurality / sum mean), 95% percentile bootstrap over targets."""
    n = len(bm)
    point = bp.sum() / bm.sum()
    draws = []
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        draws.append(bp[i].sum() / bm[i].sum())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return point, lo, hi


def summarize(rows, labels, lines):
    """Per stratum, targets keyed by official rank (names repeat on the leaf board: duplicate entries are kept)."""
    brng = np.random.default_rng(SEED + 1)
    all_bm, all_bp = [], []
    for label in labels + ["all"]:
        byt = {}
        for x in rows:
            if label in ("all", x[0]):
                byt.setdefault(x[1], {})[x[3]] = x
        both = [t for t in byt if all(byt[t][rl][4] == 1 for rl in RULES)]
        bm = np.array([float(byt[t]["mean"][5]) for t in both])
        bp = np.array([float(byt[t]["plurality"][5]) for t in both])
        if label == "all":
            lines.append("")
        feas_m = sum(byt[t]["mean"][4] for t in byt)
        feas_p = sum(byt[t]["plurality"][4] for t in byt)
        ratio, lo, hi = boot_ratio(bm, bp, brng)
        lines.append(f"{label} (ranks {min(both)} to {max(both)}): targets {len(byt)}, feasible mean {feas_m}, "
                     f"plurality {feas_p}, jointly {len(both)}")
        lines.append(f"  median B* mean {np.median(bm):.3f}, plurality {np.median(bp):.3f}; "
                     f"pooled ratio plurality/mean {ratio:.3f} [{lo:.3f}, {hi:.3f}]")
        pos = bm > 0
        lines.append(f"  plurality dearer than the mean for {(bp[pos] > bm[pos]).sum()} of {pos.sum()} targets with mean B* > 0"
                     + (f"; {(bm == 0).sum()} with mean B* = 0 excluded" if (bm == 0).any() else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary-only", action="store_true", help="rebuild the summary from the existing results CSV")
    args = ap.parse_args()
    csv_path = os.path.join(RES, "m4_rank_strata.csv")
    labels = ["top30"] + [f"band{si}" for si in range(1, STRATA + 1)]
    t0 = time.time()
    if args.summary_only:
        with open(csv_path, newline="") as f:
            rows = [[r["stratum"], int(r["rank"]), r["target"], r["rule"], int(r["feasible"]), r["bstar"], r["cost"],
                     r["breadth"], r["cmax"], r["k0"]] for r in csv.DictReader(f)]
    else:
        d = load()
        S, names, top = d["leaves"], d["models"], d["top"]
        off = d["meta"]["average"].to_numpy(dtype=float)
        order = np.argsort(-off)
        M, T = S.shape
        sig = R5.sigma_units(S)
        assert (sig > 0).all()
        bands = np.array_split(np.arange(30, M), STRATA)
        jobs = [("top30", np.arange(30))] + [(f"band{si}", band) for si, band in enumerate(bands, start=1)]
        rows = []
        for label, ranks in jobs:
            for r in ranks:
                g = order[r]
                p = price(S, g, sig, top)
                for rule in RULES:
                    B, cost, br, cmax, k0 = p[rule]
                    rows.append([label, int(r) + 1, names[g], rule, int(B is not None),
                                 "" if B is None else f"{B:.10g}", "" if cost is None else f"{cost:.10g}",
                                 "" if br is None else br, cmax, k0])
            print(label, "done", round(time.time() - t0, 1), "s", flush=True)
        with open(csv_path, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["stratum", "rank", "target", "rule", "feasible", "bstar", "cost", "breadth", "cmax", "k0"])
            wr.writerows(rows)
    # check the top 30 against the m-experiment's full-board draw 0
    ref = {**m37_draw0(os.path.join(RES, "ollb_sub_m_bstar__mean.csv")),
           **m37_draw0(os.path.join(RES, "ollb_sub_m_bstar__plurality.csv"))}
    diff = 0.0
    for lab, r, tgt, rule, feas, b, *_ in rows:
        if lab != "top30" or not feas:
            continue
        rf = ref[(rule, tgt)]
        diff = max(diff, abs(float(b) - rf[1]))
    lines = ["Internal review M4, target selection on the leaf board (m = 37, full board, sigma units; every target)", ""]
    lines.append(f"top 30 recomputed here against m-experiment draw 0: largest |B* difference| {diff:.2e}")
    lines.append("")
    summarize(rows, labels, lines)
    txt = "\n".join(lines) + "\n"
    with open(os.path.join(RES, f"m4_rank_strata.txt"), "w") as f:
        f.write(txt)
    print(txt, flush=True)


if __name__ == "__main__":
    main()
