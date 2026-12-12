"""Pre-registered checks R1 and R4 of the Brief on the Open LLM Leaderboard leaf board (m = 37, free plans).

R1: at a common per-leaf boost budget B, the breadth of each rule's cheapest plan, among targets feasible under both
rules of a pair. B is the median over the top-30 targets of the minimal feasible boost of the mean rule (the
pre-registered B, results/ollb_sub_bstar.csv), and, because the Brief allows B "or larger", the median minimal boost
of the median rule (at the pre-registered B the median rule is feasible for one target, so R1 is run at both). Intervals: a 95% percentile bootstrap over targets, and a bootstrap that resamples families
(family = the root of the entry's Base Model chain within the board; an unresolved base is its own family) and,
as a sensitivity, organisations (name prefix). Writes results/ollb_sub_r1.csv.

R4: the ratio of breadth fraction (k/m) of the median rule to that of the mean rule, at the same B, for random
leaf subsets of m tasks (odd m, so the median is a task value; m = 37 is the full board). Draws are paired across
rules; the ratio is pooled over the targets feasible under both rules (sum of breadth fractions). The slope of the
ratio over m, with a cluster bootstrap over families, is reported for each B. Writes
results/ollb_sub_r4.csv (one row per draw, m and target).

Run: python3 r1_r4_ollb_sub.py [--draws 40] [--top 30]  (needs results/ollb_sub_bstar.csv)
"""
import argparse
import csv
import glob
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_ollb_sub import load  # noqa: E402
from rules import ceilings, verify  # noqa: E402
from sweep_ollb_sub import solve  # noqa: E402

M_GRID = [5, 9, 13, 17, 21, 25, 29, 33]  # odd subset sizes; m = 37 is the full board
RULES = ["mean", "median", "maximin"]
PAIRS = [("median", "mean"), ("mean", "median"), ("median", "maximin"), ("maximin", "mean")]
# plurality and Copeland are R1 rules too (Brief R1 names median, plurality and Copeland against the mean family); they are
# solved at the same budgets and compared after R4, so that the R4 draws are unchanged
R1_EXTRA = ["plurality", "copeland"]
R1_EXTRA_PAIRS = [("plurality", "mean"), ("copeland", "mean"), ("copeland", "median"), ("copeland", "maximin"),
                  ("copeland", "plurality")]
RNG = np.random.default_rng(20261129)


def families(d):
    """Family of each entry: the root of its Base Model chain inside the board (else its own name)."""
    raw = pd.read_parquet(os.environ.get("OLLB_PARQUET", "/hutian/work/data/contents_train.parquet"))
    raw = raw.drop_duplicates("fullname").set_index("fullname")
    names = d["models"]
    base = {}
    for n in names:
        b = raw.loc[n, "Base Model"] if n in raw.index else "Removed"
        base[n] = b if isinstance(b, str) else "Removed"
    fam = {}
    for n in names:
        cur, seen = n, set()
        while base.get(cur) in base and base[cur] != cur and cur not in seen:
            seen.add(cur)
            cur = base[cur]
        fam[n] = cur
    return [fam[n] for n in names]


def boot_ratio_by_cluster(x, clusters, rng, reps=2000, stat=np.mean):
    """95% percentile bootstrap of stat(x) resampling whole clusters with replacement."""
    x = np.asarray(x, dtype=float)
    labels = pd.unique(np.asarray(clusters))
    idx_of = {c: np.where(np.asarray(clusters) == c)[0] for c in labels}
    out = np.empty(reps)
    for r in range(reps):
        pick = rng.integers(0, len(labels), size=len(labels))
        sel = np.concatenate([idx_of[labels[p]] for p in pick])
        out[r] = stat(x[sel])
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def boot_share(x, rng, reps=2000):
    x = np.asarray(x, dtype=float)
    m = x[rng.integers(0, len(x), size=(reps, len(x)))].mean(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def r1_pair(res, label, targets, a, b, fam, orgs):
    """R1 at one budget: the share of targets, among those feasible under both rules, where a needs strictly more
    breadth than b; target, family and organisation bootstraps."""
    pairs = [g for g in targets if res[(label, a, g)][0] and res[(label, b, g)][0]]
    if not pairs:
        print(f"  breadth({a}) > breadth({b}): no target feasible under both")
        return
    more = np.array([res[(label, a, g)][1] > res[(label, b, g)][1] for g in pairs], dtype=float)
    lo, hi = boot_share(more, RNG)
    flo, fhi = boot_ratio_by_cluster(more, [fam[g] for g in pairs], RNG)
    olo, ohi = boot_ratio_by_cluster(more, [orgs[g] for g in pairs], RNG)
    print(f"  breadth({a}) > breadth({b}): {more.mean():.2f} n={len(pairs)} target-boot [{lo:.2f},{hi:.2f}] "
          f"family-boot [{flo:.2f},{fhi:.2f}] org-boot [{olo:.2f},{ohi:.2f}] "
          f"families={len(set(fam[g] for g in pairs))}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=40)
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args()
    t0 = time.time()
    d = load()
    S, names, top = d["leaves"], d["models"], d["top"]
    m_full = S.shape[1]
    official = d["meta"]["average"].to_numpy(dtype=float)
    order = np.argsort(-official)
    targets = list(order[:args.top])
    fam = families(d)
    orgs = [n.split("/")[0] for n in names]

    bs = pd.read_csv(os.path.join(HERE, "results", "ollb_sub_bstar.csv"))
    bstar = {r: pd.to_numeric(g.set_index("target")["bstar"], errors="coerce").dropna()
             for r, g in bs.groupby("rule")}
    B_mean = float(bstar["mean"].median())
    B_median = float(bstar["median"].median())
    Bs = [("pre-registered", B_mean), ("median-rule", B_median)]
    print("B (mean rule median B*) =", round(B_mean, 4), "; B (median rule median B*) =", round(B_median, 4),
          "; targets with finite B*:", {r: len(v) for r, v in bstar.items()}, flush=True)

    # R1 at the common budgets on the full leaf board
    r1_rows = []
    res = {}
    for label, B in Bs:
        for rule in RULES + R1_EXTRA:
            for g in targets:
                cap = ceilings(S, g, B, top=top)
                cost, br, feas, dvec = solve(rule, S, g, cap)
                ok = verify(S, g, dvec, rule, cap=cap)[0] if feas else False
                res[(label, rule, g)] = (feas and ok, br if feas else np.nan, cost if feas else np.nan)
                r1_rows.append([label, f"{B:.6f}", rule, names[g], int(np.where(order == g)[0][0] + 1),
                                int(feas and ok), res[(label, rule, g)][1], res[(label, rule, g)][2]])
    with open(os.path.join(HERE, "results", "ollb_sub_r1.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["budget", "B", "rule", "target", "official_rank", "feasible", "breadth", "cost"])
        wr.writerows(r1_rows)
    for label, B in Bs:
        print(f"R1 on the leaf board (m = {m_full}), top-{args.top} targets, B = {B:.3f} ({label}):")
        print("  feasible share:", {r: round(float(np.mean([res[(label, r, g)][0] for g in targets])), 2)
                                    for r in RULES}, flush=True)
        for a, b in PAIRS:
            r1_pair(res, label, targets, a, b, fam, orgs)

    # R4: breadth fraction of median vs mean for random leaf subsets, paired draws, at both budgets
    rows = []
    for label, B in Bs:
        for m in M_GRID + [m_full]:
            ndraw = 1 if m == m_full else args.draws
            for dr in range(ndraw):
                cols = np.arange(m_full) if m == m_full else np.sort(RNG.choice(m_full, size=m, replace=False))
                Ss = S[:, cols]
                for ti, g in enumerate(targets):
                    cap = ceilings(Ss, g, B, top=top)
                    rec = {"budget": label, "B": B, "m": m, "draw": dr, "t": ti, "target": names[g], "family": fam[g]}
                    for rule in ["mean", "median"]:
                        cost, br, feas, dvec = solve(rule, Ss, g, cap)
                        ok = verify(Ss, g, dvec, rule, cap=cap)[0] if feas else False
                        rec[rule + "_feas"] = int(feas and ok)
                        rec[rule + "_breadth"] = br if feas else np.nan
                        rec[rule + "_bf"] = br / m if feas else np.nan
                    rows.append(rec)
            print(label, "m", m, "done", round(time.time() - t0, 1), "s", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(HERE, "results", "ollb_sub_r4.csv"), index=False)
    fam_list = sorted(set(fam[g] for g in targets))
    fidx = np.array([fam_list.index(fam[g]) for g in targets])
    for label, B in Bs:
        per_m = {}
        for m in M_GRID + [m_full]:
            sub = df[(df.budget == label) & (df.m == m)]
            draws = sorted(sub.draw.unique())
            jf = np.zeros((len(draws), len(targets)))
            bmed, bmean = np.zeros_like(jf), np.zeros_like(jf)
            for i, dr in enumerate(draws):
                s2 = sub[sub.draw == dr].sort_values("t")
                jf[i] = ((s2["mean_feas"] == 1) & (s2["median_feas"] == 1)).to_numpy(dtype=float)
                bmed[i] = np.nan_to_num(s2["median_bf"].to_numpy(dtype=float))
                bmean[i] = np.nan_to_num(s2["mean_bf"].to_numpy(dtype=float))
            per_m[m] = (jf, bmed, bmean)

        def ratio_by_m(w):
            out = []
            for m in sorted(per_m):
                jf, bmed, bmean = per_m[m]
                wj = jf * w[None, :]
                num, den = (wj * bmed).sum(axis=1), (wj * bmean).sum(axis=1)
                ok = den > 0
                out.append((m, float(np.mean(num[ok] / den[ok])) if ok.any() else np.nan))
            return out

        point = ratio_by_m(np.ones(len(targets)))
        ms = np.array([m for m, _ in point], dtype=float)
        print(f"R4 at B = {B:.3f} ({label}): pooled breadth-fraction ratio median/mean, jointly feasible targets")
        print("  " + ", ".join(f"m={m}: {r:.3f}" for m, r in point))
        slope = np.polyfit(ms, [r for _, r in point], 1)[0]
        boots = []
        for _ in range(1000):
            cnt = np.bincount(RNG.integers(0, len(fam_list), size=len(fam_list)), minlength=len(fam_list))
            vals = np.array([r for _, r in ratio_by_m(cnt[fidx].astype(float))])
            okk = np.isfinite(vals)
            if okk.sum() >= 3:
                boots.append(np.polyfit(ms[okk], vals[okk], 1)[0])
        lo, hi = np.quantile(boots, [0.025, 0.975])
        print(f"  slope over m: {slope:.4f}, family-cluster 95% CI [{lo:.4f}, {hi:.4f}] "
              f"({len(boots)} resamples, {len(fam_list)} families)", flush=True)
    # R1 for plurality and Copeland (after R4, so the R4 draws above are unchanged)
    for label, B in Bs:
        print(f"R1 plurality and Copeland on the leaf board (m = {m_full}), top-{args.top} targets, B = {B:.3f} "
              f"({label}):")
        print("  feasible share:", {r: round(float(np.mean([res[(label, r, g)][0] for g in targets])), 2)
                                    for r in R1_EXTRA + ["mean"]}, flush=True)
        for a, b in R1_EXTRA_PAIRS:
            r1_pair(res, label, targets, a, b, fam, orgs)
    # a third budget for the rules infeasible at both budgets above: the median points-unit minimal boost of plurality
    # (R5), the budget the Brief allows as "B or larger"; it runs after R4 and writes its own CSV
    r5 = pd.read_csv(os.path.join(HERE, "results", "r5_ollb_sub_points__plurality.csv"))
    B_plur = float(pd.to_numeric(r5["bstar"], errors="coerce").dropna().median())
    label = "plurality-median"
    late_rows = []
    for rule in RULES + R1_EXTRA:
        for g in targets:
            cap = ceilings(S, g, B_plur, top=top)
            cost, br, feas, dvec = solve(rule, S, g, cap)
            ok = verify(S, g, dvec, rule, cap=cap)[0] if feas else False
            res[(label, rule, g)] = (feas and ok, br if feas else np.nan, cost if feas else np.nan)
            late_rows.append([label, f"{B_plur:.6f}", rule, names[g], int(np.where(order == g)[0][0] + 1),
                              int(feas and ok), res[(label, rule, g)][1], res[(label, rule, g)][2]])
    with open(os.path.join(HERE, "results", "ollb_sub_r1_plurality_budget.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["budget", "B", "rule", "target", "official_rank", "feasible", "breadth", "cost"])
        wr.writerows(late_rows)
    print(f"R1 at the plurality budget on the leaf board (m = {m_full}), top-{args.top} targets, B = {B_plur:.3f} "
          f"(median minimal boost of plurality, R5):")
    print("  feasible share:", {r: round(float(np.mean([res[(label, r, g)][0] for g in targets])), 2)
                                for r in RULES + R1_EXTRA}, flush=True)
    for a, b in PAIRS + R1_EXTRA_PAIRS:
        r1_pair(res, label, targets, a, b, fam, orgs)
    print("done in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
