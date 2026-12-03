"""Table 4 (C6): ranking of the target models by the estimated full-benchmark score, per regime, at one budget, against the random subset mean.

Inputs: results/rank.csv (level of the random mean, unweighted mean over benchmarks) and results/rank_vs_random.csv
(16_rank_vs_random.py; bench == ALL rows: mean over benchmarks of the per-benchmark difference to srs|mean on the same splits, 95% bootstrap
interval over benchmarks, `_pos` = benchmarks with a positive difference). Positive = better ranking than the random mean.
The interval is printed (on the line under the mean difference) only when at least 8 benchmarks contribute (k_bench >= 8); otherwise only the mean difference.
Columns: within-target-set Spearman; pairwise accuracy for model pairs whose true accuracies differ by 0.02-0.05; top-10% hit rate; benchmarks with a
positive Spearman difference over benchmarks run.
usage: python3 figures/tab_ranking.py [RESULTS_DIR] [OUT_DIR] [n]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[3]) if len(sys.argv) > 3 else 50
rk = load.read("rank.csv", rdir)
rv = load.read("rank_vs_random.csv", rdir)
rv = rv[(rv.bench == "ALL") & (rv.n == N)]
BUNDLES = [("neyman", "diff_src", "diff-src"), ("srs", "pred_lr", "low-rank only"),
           ("srs", "ridge", "ridge"), ("srs", "gpirt_lr", "gp-IRT shrinkage")]
COLS = [("spearman_within", "Spearman"), ("pair_acc_.02-.05", "Pair acc. .02--.05"), ("topk_hit", "Top-10\\% hit")]


def num(x):
    """signed difference without the leading zero (|difference| < 1): +.006, $-$.146"""
    return f"{x:+.3f}".replace("-", "$-$").replace("0.", ".")


def cell(d, c):
    return num(d[c + "_d"])


def interval(d, c):
    return f"[{num(d[c + '_d_lo'])},\\,{num(d[c + '_d_hi'])}]"


def with_ci(d, c):
    """difference and, when at least 8 benchmarks contribute, its interval on the same line; no multiplicity adjustment"""
    t = cell(d, c)
    if d.k_bench >= 8:
        t += " " + interval(d, c)
    return t


rows = []
for regime in ("iid", "frontier", "family"):
    base = rk[(rk.regime == regime) & (rk.n == N) & (rk.selection == "srs") & (rk.estimator == "mean")]
    if base.empty:
        continue
    m = base[[c for c, _ in COLS]].mean()
    rows.append(f"\\emph{{{regime}}}: random mean, level & " + " & ".join(f"{m[c]:.3f}" for c, _ in COLS) + f" & $k={len(base)}$ \\\\")
    for sel, est, name in BUNDLES:
        d = rv[(rv.regime == regime) & (rv.method == f"{sel}|{est}")]
        if d.empty:
            continue
        d = d.iloc[0]
        rows.append(f"\\quad {name} & " + " & ".join(with_ci(d, c) for c, _ in COLS)
                    + f" & {int(d['spearman_within_d_pos'])}/{int(d.k_bench)} \\\\")
    rows.append("\\addlinespace")
tex = ["{\\setlength{\\tabcolsep}{2pt}", "\\begin{tabular}{@{}lcccc@{}}", "\\toprule",
       "Method (difference to random mean) & " + " & ".join(h for _, h in COLS) + " & $\\Delta\\rho>0$ \\\\",
       "\\midrule"] + rows[:-1] + ["\\bottomrule", "\\end{tabular}}"]
open(os.path.join(out, "tab_ranking.tex"), "w").write("\n".join(tex) + "\n")
