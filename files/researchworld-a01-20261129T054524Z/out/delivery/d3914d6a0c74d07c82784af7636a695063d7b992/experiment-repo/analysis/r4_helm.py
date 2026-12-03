"""Pre-registered check R4 of the Brief on HELM MMLU v1.13.0 (m = 57 subjects, points unit, all models are targets).

R4: the ratio of breadth fraction (k/m) of the median rule to that of the mean rule, at the same B, for random subsets
of m subjects (odd m, so the median is a subject value; m = 57 is the full board). Draws are paired across rules: a
subset and its ceiling are shared by both rules. The ratio is pooled over the targets feasible under both rules (sum of
breadth fractions, weighted by the feasibility indicator) and averaged over draws. The slope of the ratio over m is
reported with two 95% percentile bootstraps: over model organisations (the first word of the model name, a proxy since
HELM has no family field) and over targets (sensitivity). Budgets: B_mean, the median over all models of the mean
rule's minimal boost (the HELM analogue of the leaf board's pre-registered B, which is the median over the top-30
targets), and B_median, the median over all models of the median rule's minimal boost (the Brief allows "or larger").
Writes results/helm_r4.csv (one row per budget, m, draw, target). Prints the per-m ratios and the slopes.

Run: python3 r4_helm.py [--draws 40]  (needs results/r5_helm_points__{mean,median}.csv)
"""
import argparse
import csv
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r5_units as R5  # noqa: E402
from load_helm import load  # noqa: E402
from rules import verify  # noqa: E402

M_GRID = [5, 9, 13, 17, 21, 25, 29, 33, 37, 41, 45, 49, 53]  # odd subset sizes; m = 57 is the full board
RNG = np.random.default_rng(20261129)
FIELDS = ["budget", "B", "m", "draw", "t", "target", "org", "mean_feas", "median_feas", "mean_breadth", "median_breadth",
          "mean_bf", "median_bf"]


def bstar_median(rule):
    """Median over targets of the rule's minimal points-unit boost, from the R5 file (feasible targets only)."""
    with open(os.path.join(HERE, "results", f"r5_helm_points__{rule}.csv"), newline="") as f:
        vals = [float(r["bstar"]) for r in csv.DictReader(f) if r["bstar"] != ""]
    return float(np.median(vals)), len(vals)


def boot_slope(ms, ratios_by_draw_fn, clusters, rng, reps=1000):
    """Slope over m of the pooled ratio, resampling clusters (organisations) with replacement."""
    labels = sorted(set(clusters))
    cl = np.asarray(clusters)
    fam_idx = [np.where(cl == c)[0] for c in labels]
    out = []
    for _ in range(reps):
        pick = rng.integers(0, len(labels), size=len(labels))
        w = np.zeros(len(cl))
        for p in pick:
            w[fam_idx[p]] += 1
        vals = np.array([r for _, r in ratios_by_draw_fn(w)])
        ok = np.isfinite(vals)
        if ok.sum() >= 3:
            out.append(np.polyfit(ms[ok], vals[ok], 1)[0])
    return np.quantile(out, [0.025, 0.975]), len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=40)
    args = ap.parse_args()
    t0 = time.time()
    d = load()
    S, names = d["scores"], d["models"]
    top = 1.0
    T = S.shape[1]
    assert T % 2 == 1, "the full board must have an odd number of subjects"
    orgs = [nm.split()[0] for nm in names]
    budgets = []
    for rule in ["mean", "median"]:
        B, nfeas = bstar_median(rule)
        budgets.append((f"B_{rule}", B))
        print(f"budget B_{rule} = {B:.6f} (median minimal boost of the {rule} rule over {nfeas} feasible targets)",
              flush=True)
    rows = []
    for label, B in budgets:
        for m in M_GRID + [T]:
            ndraw = 1 if m == T else args.draws
            for dr in range(ndraw):
                cols = np.arange(T) if m == T else np.sort(RNG.choice(T, size=m, replace=False))
                Ss = S[:, cols]
                h = np.ones(m)
                for g in range(len(names)):
                    cap = R5.cap_at(Ss, g, B, top, h)
                    rec = {"budget": label, "B": f"{B:.6f}", "m": m, "draw": dr, "t": g, "target": names[g],
                           "org": orgs[g]}
                    for rule in ["mean", "median"]:
                        cost, br, feas, dvec = R5.solve(rule, Ss, g, cap, h, 1, None)
                        ok = bool(verify(Ss, g, dvec, rule, cap=cap)[0]) if feas else False
                        rec[rule + "_feas"] = int(feas and ok)
                        rec[rule + "_breadth"] = br if feas else np.nan
                        rec[rule + "_bf"] = br / m if feas else np.nan
                    rows.append(rec)
            print(label, "m", m, "done", round(time.time() - t0, 1), "s", flush=True)
    df = pd.DataFrame(rows)
    out = os.path.join(HERE, "results", "helm_r4.csv")
    df[FIELDS].to_csv(out, index=False)
    print("wrote", out, flush=True)

    org_list = [orgs[g] for g in range(len(names))]
    for label, B in budgets:
        per_m = {}
        for m in M_GRID + [T]:
            sub = df[(df.budget == label) & (df.m == m)]
            draws = sorted(sub.draw.unique())
            jf = np.zeros((len(draws), len(names)))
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

        point = ratio_by_m(np.ones(len(names)))
        ms = np.array([m for m, _ in point], dtype=float)
        print(f"R4 at {label} = {B:.4f}: pooled breadth-fraction ratio median/mean, jointly feasible targets")
        print("  " + ", ".join(f"m={m}: {r:.3f}" for m, r in point))
        slope = np.polyfit(ms, [r for _, r in point], 1)[0]
        ci_org, n_org = boot_slope(ms, ratio_by_m, org_list, RNG)
        ci_tgt, n_tgt = boot_slope(ms, ratio_by_m, list(range(len(names))), RNG)
        orgs_n = len(set(org_list))
        print(f"  slope over m: {slope:.5f}; organisation-cluster 95% CI [{ci_org[0]:.5f}, {ci_org[1]:.5f}] "
              f"({n_org} resamples, {orgs_n} organisations); target-bootstrap CI [{ci_tgt[0]:.5f}, {ci_tgt[1]:.5f}] "
              f"({n_tgt} resamples)", flush=True)
    print("done in", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
