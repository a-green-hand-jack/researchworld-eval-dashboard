"""Internal review M4: what drives the reversal of plurality between the boards.

Finding M4 (internal-review-repo, paper-repo#6): plurality is cheaper than the mean on HELM (price ratio below 1) and dearer
on both OLLB boards (above 1). This script records the evidence on the cause, from the data on hand:

A. Gap structure (full boards, the top 30 of the OLLB boards, all 79 HELM models and the top 30 of HELM by the macro mean).
   For each target: k0 (its plurality wins), cmax (the strongest rival's wins), need = cmax + 1 - k0 (wins to gain),
   the per-task gap to the best rival in sigma units (max(v_j - s_j, 0) / sigma_j, v_j the best rival on task j), and the
   need-th smallest gap. The plurality minimal boost is set by the cap that lets the target gain need tasks, so it should
   track this order statistic; the mean's minimal boost is set by the best rival's average. The minimal boosts at the full
   board are read from the m-experiment files (HELM m = 57, leaf m = 37, draw 0); the benchmark board (six tasks, the same
   2,163 models and top-30 targets as the leaf board) is computed here, in sigma units with the R5 bisection.
B. Rival subsample (rival_cause.py): the pooled plurality/mean price ratio when the rivals of each target are a random
   subset of N - 1 other models, at the same task set and units. Read from results/rival_cause_<board>_N<N>.csv.

Run: python3 m4_cause.py   (needs results/helm_m_bstar__{mean,plurality}.csv, results/ollb_sub_m_bstar__{mean,plurality}.csv,
results/rival_cause_*.csv; computes the benchmark board, about a few minutes)
Writes results/m4_cause.txt and results/m4_cause_targets.csv.
"""
import csv
import glob
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r5_units as R5  # noqa: E402
from rules import score_plurality, score_mean  # noqa: E402

RES = os.path.join(HERE, "results")


def full_rows(path, m):
    """Draw 0 of size m from an m-experiment file: target -> (feasible, B*)."""
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if int(r["m"]) == m and int(r["draw"]) == 0:
                out[r["target"]] = (r["feasible"] == "1", float(r["bstar"]) if r["bstar"] else np.nan)
    return out


def gap_table(S, targets, names, bmean, bplur, label, rows):
    """Per-target gap structure at the full board; bmean and bplur map a target's name to its B* (sigma units)."""
    sig = R5.sigma_units(S)
    M, T = S.shape
    wins = score_plurality(S)
    res = []
    for g in targets:
        others = np.delete(np.arange(M), g)
        v = S[others].max(axis=0)
        k0 = int(np.sum(S[g] >= v))
        cmax = int(wins[others].max())
        need = max(cmax + 1 - k0, 1)
        gap = np.maximum(v - S[g], 0) / sig
        q = np.sort(gap)[need - 1]
        bm, bp = bmean[names[g]], bplur[names[g]]
        res.append((k0, cmax, need, need / T, q, bm, bp))
        rows.append([label, names[g], k0, cmax, need, round(need / T, 4), round(q, 6), round(bm, 6), round(bp, 6)])
    return np.array(res, dtype=float)


def pooled(bm, bp):
    """Pooled plurality/mean ratio over the targets where both are feasible: sum(B_plurality) / sum(B_mean)."""
    return bp.sum() / bm.sum()


def describe(label, a, lines):
    """Columns: k0, cmax, need, need/T, the need-th smallest gap, B* of the mean, B* of plurality."""
    n = len(a)
    lines.append(f"{label}: targets {n}")
    lines.append(f"  plurality wins to gain (need) median {np.median(a[:, 2]):.0f}, need/T median {np.median(a[:, 3]):.3f}; "
                 f"strongest rival's wins (cmax) median {np.median(a[:, 1]):.0f}; target's own wins (k0) median {np.median(a[:, 0]):.0f}")
    lines.append(f"  need-th smallest gap to the best rival (sigma) median {np.median(a[:, 4]):.3f}")
    lines.append(f"  mean-rule B* median {np.median(a[:, 5]):.3f}; plurality B* median {np.median(a[:, 6]):.3f}; "
                 f"pooled ratio plurality/mean {pooled(a[:, 5], a[:, 6]):.3f}")
    lines.append(f"  rank correlation of plurality B* with the need-th gap {np.corrcoef(rank(a[:, 6]), rank(a[:, 4]))[0, 1]:.3f}; "
                 f"mean-rule B* > 0 for {(a[:, 5] > 0).sum()} of {n} targets")


def rank(x):
    return np.argsort(np.argsort(x)).astype(float)


def bench_board(lines, rows):
    """The benchmark board: six benchmark scores of the same models, top-30 targets, sigma units, R5 bisection."""
    from load_ollb_sub import load
    d = load()
    S = d["benchmarks"]
    names = d["models"]
    off = d["meta"]["average"].to_numpy(dtype=float)
    top = list(np.argsort(-off)[:30])
    sig = R5.sigma_units(S)
    bmean, bplur = {}, {}
    for g in top:
        Bm, _ = R5.bisect("mean", S, g, d["top"], sig, 1, None, 24)
        Bp, _ = R5.bisect("plurality", S, g, d["top"], sig, 1, None, 24)
        bmean[names[g]] = np.nan if Bm is None else Bm
        bplur[names[g]] = np.nan if Bp is None else Bp
    a = gap_table(S, top, names, bmean, bplur, "OLLB benchmark board (6 tasks)", rows)
    ok = ~np.isnan(a[:, 5]) & ~np.isnan(a[:, 6])
    describe("OLLB benchmark board (6 tasks, top 30, sigma units)", a[ok], lines)


def rival_summary(lines):
    """Pooled plurality/mean ratio per rival-set size: the subsample files and the full board (N = all models)."""
    lines.append("Rival subsample (rival_cause.py; HELM: all 79 targets; leaf: top 30; pooled over jointly feasible rows)")
    for board, full_n, full_file_m in [("helm", 79, 57), ("ollb_sub", 2163, 37)]:
        files = sorted(glob.glob(os.path.join(RES, f"rival_cause_{board}_N*.csv")),
                       key=lambda p: int(p.rsplit("_N", 1)[1].split(".")[0]))
        for p in files:
            rows = list(csv.DictReader(open(p)))
            N = int(rows[0]["N"])
            by = {}
            for r in rows:
                by.setdefault((r["draw"], r["target"]), {})[r["rule"]] = r
            per = {}
            for (dr, tg), d in by.items():
                pl, mn = d.get("plurality"), d.get("mean")
                if pl and mn and pl["feasible"] == "1" and mn["feasible"] == "1":
                    s = per.setdefault(dr, [0.0, 0.0, 0])
                    s[0] += float(pl["bstar"])
                    s[1] += float(mn["bstar"])
                    s[2] += 1
            tot_p = sum(v[0] for v in per.values())
            tot_m = sum(v[1] for v in per.values())
            rs = [v[0] / v[1] for v in per.values() if v[1] > 0]
            cmax = np.median([int(r["cmax"]) for r in rows if r["rule"] == "mean"])
            lines.append(f"  {board} N={N}: draws {len(per)}, pooled ratio {tot_p / tot_m:.3f}, per draw median {np.median(rs):.3f} "
                         f"[{min(rs):.3f}, {max(rs):.3f}], strongest rival's wins median {cmax:.0f}")
        # full board from the m-experiment draw 0
        fm = full_rows(os.path.join(RES, f"{'helm' if board == 'helm' else 'ollb_sub'}_m_bstar__mean.csv"), full_file_m)
        fp = full_rows(os.path.join(RES, f"{'helm' if board == 'helm' else 'ollb_sub'}_m_bstar__plurality.csv"), full_file_m)
        common = [t for t in fm if fm[t][0] and fp.get(t, (False, 0))[0]]
        a = np.array([[fm[t][1], fp[t][1]] for t in common])
        lines.append(f"  {board} N={full_n} (full board, m = {full_file_m}, draw 0): targets {len(a)}, pooled ratio {pooled(a[:, 0], a[:, 1]):.3f}")


def main():
    lines = ["Internal review M4: cause of the plurality reversal between the boards (sigma units; m-experiment files for the "
             "full boards, draw 0)", ""]
    rows = [["board", "target", "k0", "cmax", "need", "need_over_T", "need_th_gap_sigma", "bstar_mean", "bstar_plurality"]]
    from load_helm import load as load_helm
    from load_ollb_sub import load as load_leaf
    from rules import score_mean as _sm
    d = load_helm()
    S, names = d["scores"], d["models"]
    fm = full_rows(os.path.join(RES, "helm_m_bstar__mean.csv"), 57)
    fp = full_rows(os.path.join(RES, "helm_m_bstar__plurality.csv"), 57)
    bmean = {n: fm[n][1] for n in names}
    bplur = {n: fp[n][1] for n in names}
    top30 = list(np.argsort(-_sm(S))[:30])
    a_all = gap_table(S, range(len(names)), names, bmean, bplur, "HELM all 79", rows)
    a_top = gap_table(S, top30, names, bmean, bplur, "HELM top 30", rows)
    describe("HELM MMLU, all 79 models (m = 57)", a_all, lines)
    describe("HELM MMLU, top 30 by the macro mean (m = 57)", a_top, lines)
    e = load_leaf()
    L, lnames = e["leaves"], e["models"]
    off = e["meta"]["average"].to_numpy(dtype=float)
    ltop = list(np.argsort(-off)[:30])
    lm = full_rows(os.path.join(RES, "ollb_sub_m_bstar__mean.csv"), 37)
    lp = full_rows(os.path.join(RES, "ollb_sub_m_bstar__plurality.csv"), 37)
    a_leaf = gap_table(L, ltop, lnames, {n: lm[n][1] for n in lnames if n in lm}, {n: lp[n][1] for n in lnames if n in lp},
                       "OLLB leaf top 30", rows)
    describe("OLLB leaf board, top 30 (m = 37)", a_leaf, lines)
    lines.append("")
    bench_board(lines, rows)
    lines.append("")
    rival_summary(lines)
    out = os.path.join(RES, "m4_cause.txt")
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(RES, "m4_cause_targets.csv"), "w", newline="") as f:
        csv.writer(f).writerows(rows)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
