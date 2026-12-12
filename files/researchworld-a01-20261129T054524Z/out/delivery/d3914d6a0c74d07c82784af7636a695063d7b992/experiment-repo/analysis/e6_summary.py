"""E6 summary: P(first) of the optimal plan at B* by board and rule, and the confidence-margin variant (mean rule).

Headline numbers are means over targets with a 95% percentile bootstrap CI (targets resampled with replacement,
2000 resamples, seed 0). The Monte Carlo error of each target's P(first) is in the per-target files and is small
next to the target-to-target spread; it is not added to the CI. Reads results/e6_<board>__<rule>.csv and
results/e6m_<board>__mean.csv (run e6_pfirst.py and e6_margin.py first). Writes results/e6_summary.csv and
results/e6_summary.txt.
"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from r5_units import RULES  # noqa: E402

BOOT = 2000
RES = os.path.join(HERE, "results")


def ci(x):
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(x), (BOOT, len(x)))
    means = x[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return x.mean(), lo, hi


def read(path, **filt):
    with open(path, newline="") as f:
        return [row for row in csv.DictReader(f) if all(row[k] == v for k, v in filt.items())]


def main():
    lines, out = [], []
    lines.append("E6 P(first) of the optimal plan at B* (points unit), Monte Carlo over score noise")
    lines.append("board rule n mean_P [95% CI] median_P share_P>=0.9 mean_MC_se")
    for board in ["helm", "ollb", "ollb_sub"]:
        for rule in RULES[board]:
            path = os.path.join(RES, f"e6_{board}__{rule}.csv")
            if not os.path.exists(path):
                continue
            rows = read(path)
            p = np.array([float(r["p_first"]) for r in rows])
            mc = np.array([float(r["mc_se"]) for r in rows])
            mean, lo, hi = ci(p)
            share = ci((p >= 0.9).astype(float))
            lines.append(f"{board} {rule} {len(p)} {mean:.3f} [{lo:.3f}, {hi:.3f}] {np.median(p):.3f} "
                         f"{share[0]:.3f} [{share[1]:.3f}, {share[2]:.3f}] {mc.mean():.4f}")
            out.append({"section": "B*", "board": board, "rule": rule, "n": len(p), "mean": f"{mean:.4f}",
                        "ci_lo": f"{lo:.4f}", "ci_hi": f"{hi:.4f}", "median": f"{np.median(p):.4f}",
                        "share_p_ge_0.9": f"{share[0]:.4f}"})
    lines.append("")
    lines.append("E6 confidence variant: mean rule, margin of c standard errors per rival (e6_margin.py)")
    lines.append("board c n mean_P [95% CI] margin_ok cost_ratio_mean [95% CI] cost_ratio_median")
    for board in ["helm", "ollb_sub"]:
        path = os.path.join(RES, f"e6m_{board}__mean.csv")
        if not os.path.exists(path):
            continue
        for c in sorted({r["c"] for r in read(path)}, key=float):
            rows = [r for r in read(path) if r["c"] == c and r["p_first"] != ""]
            p = np.array([float(r["p_first"]) for r in rows])
            # targets already first with no investment (B* = 0) have no cost ratio
            ratio = np.array([float(r["cost_c"]) / float(r["cost_points"]) for r in rows
                              if float(r["cost_points"]) > 0])
            ok = np.array([int(r["margin_ok"]) for r in rows], dtype=float)
            mean, lo, hi = ci(p)
            rm, rlo, rhi = ci(ratio)
            lines.append(f"{board} {c} {len(p)} {mean:.3f} [{lo:.3f}, {hi:.3f}] {ok.mean():.3f} "
                         f"{rm:.3f} [{rlo:.3f}, {rhi:.3f}] {np.median(ratio):.3f}")
            out.append({"section": f"margin c={c}", "board": board, "rule": "mean", "n": len(p),
                        "mean": f"{mean:.4f}", "ci_lo": f"{lo:.4f}", "ci_hi": f"{hi:.4f}",
                        "median": f"{np.median(p):.4f}", "margin_ok": f"{ok.mean():.4f}",
                        "cost_ratio_mean": f"{rm:.4f}", "cost_ratio_ci": f"[{rlo:.4f}, {rhi:.4f}]"})
    with open(os.path.join(RES, "e6_summary.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    keys = ["section", "board", "rule", "n", "mean", "ci_lo", "ci_hi", "median", "share_p_ge_0.9", "margin_ok",
            "cost_ratio_mean", "cost_ratio_ci"]
    with open(os.path.join(RES, "e6_summary.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(out)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
