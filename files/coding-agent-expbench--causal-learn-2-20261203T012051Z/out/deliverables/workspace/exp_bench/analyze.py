import json
import os

import numpy as np
from scipy.stats import wilcoxon

HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results", "results.json")))
P = ["A_causallearn", "B_manual_full", "B_manual_ops"]
sim = [r for r in rows if r["kind"] == "simulated"]
wt = [r for r in rows if "A_causallearn.shd" in r]


def loc(path, start=None):
    t = open(path).read().splitlines()
    if start:
        i = next(k for k, l in enumerate(t) if l.startswith(start))
        j = next((k for k in range(i + 1, len(t)) if t[k].startswith(("def ", "class ", "# ---"))), len(t))
        t = t[i:j]
    return sum(1 for l in t if l.strip() and not l.strip().startswith(("#", '"""')))


print("== Lines of code to assemble the pipeline (non-blank, non-comment) ==")
print("A (causal-learn calls; run_experiment.pipeline_A):", loc(os.path.join(HERE, "run_experiment.py"), "def pipeline_A"))
print("B (manual_pipeline.py: graph ops + PC + metrics, whole module):", loc(os.path.join(HERE, "manual_pipeline.py")))

print("\n== Median wall time [s] per simulated graph size; columns setup / discovery / metrics / total ==")
print(f"{'p':>4} | " + " | ".join(f"{k:^38}" for k in P))
for p in sorted({r["p"] for r in sim}):
    rs = [r for r in sim if r["p"] == p]
    cells = [" ".join(f"{np.median([r[f'{k}.{s}'] for r in rs]):9.4f}" for s in ["setup", "discovery", "metrics", "total"]) for k in P]
    print(f"{p:>4} | " + " | ".join(cells))

print("\n== Overall (end-to-end) time ratio B/A (per task, total time; >1 means causal-learn pipeline A is faster) ==")
for k in P[1:]:
    for name, rs in [("simulated", sim), ("all tasks", rows)]:
        ratio = np.array([r[f"{k}.total"] / r["A_causallearn.total"] for r in rs])
        d = np.array([r[f"{k}.total"] - r["A_causallearn.total"] for r in rs])
        pv = wilcoxon(d).pvalue
        print(f"{k:>14}/A on {name:>9}: median ratio {np.median(ratio):.3f}, geo-mean {np.exp(np.mean(np.log(ratio))):.3f}, "
              f"B faster in {np.sum(ratio < 1)}/{len(ratio)} tasks, Wilcoxon p={pv:.3g}")

print("\n== Non-discovery part only (setup+metrics), tasks with truth, ms ==")
for k in P:
    v = [(r[f"{k}.setup"] + r[f"{k}.metrics"]) * 1e3 for r in wt]
    print(f"{k:>14}: median {np.median(v):.2f} ms, max {np.max(v):.2f} ms")
ratio = np.array([(r["B_manual_ops.setup"] + r["B_manual_ops.metrics"]) / (r["A_causallearn.setup"] + r["A_causallearn.metrics"]) for r in wt])
print(f"graph ops+metrics only, B_ops/A: median ratio {np.median(ratio):.3f}, B_ops faster in {np.sum(ratio < 1)}/{len(ratio)} tasks")

print("\n== Result agreement ==")
n = len(rows)
print("truth CPDAG identical A vs B_full / A vs B_ops:", sum(r["truthCPDAG_A_eq_Bfull"] for r in rows), "/", sum(r["truthCPDAG_A_eq_Bops"] for r in rows), "of", n)
print("estimated skeleton identical A vs B_full:", sum(r["skeleton_A_eq_Bfull"] for r in rows), "of", n)
print("estimated CPDAG identical A vs B_full:", sum(r["estCPDAG_A_eq_Bfull"] for r in rows), "of", n,
      "; A vs B_ops:", sum(r["estCPDAG_A_eq_Bops"] for r in rows), "of", n)
s = [r["shd_A_vs_Bfull_est"] for r in rows]
print("SHD between A's and B_full's estimated graphs: mean %.2f, median %.1f, max %d" % (np.mean(s), np.median(s), np.max(s)))
print("B_ops metrics == A metrics (SHD) in", sum(r["A_causallearn.shd"] == r["B_manual_ops.shd"] for r in wt), "of", len(wt), "tasks with truth",
      "(all five metrics equal in", sum(all(r[f"A_causallearn.{m}"] == r[f"B_manual_ops.{m}"] or (np.isnan(r[f"A_causallearn.{m}"]) and np.isnan(r[f"B_manual_ops.{m}"])) for m in ["shd", "adj_p", "adj_r", "arr_p", "arr_r"]) for r in wt), ")")

print("\n== Accuracy on simulated tasks (mean over seeds, by p) ==")
for p in sorted({r["p"] for r in sim}):
    rs = [r for r in sim if r["p"] == p]
    print(f"p={p}: " + " || ".join(k + ": " + " ".join(f"{m}={np.nanmean([r[f'{k}.{m}'] for r in rs]):.3f}" for m in ["shd", "adj_p", "adj_r", "arr_p", "arr_r"]) for k in P))
r = [r for r in rows if r["kind"] == "benchmark_with_truth"][0]
print("tests/TestData graph.10 (truth given):", {k: round(v, 3) for k, v in r.items() if k.endswith(("shd", "adj_p", "adj_r", "arr_p", "arr_r"))})
print("\n== Real data (no truth), total time [s] ==")
for r in rows:
    if r["kind"] == "real_no_truth":
        print(r["task"], {k: round(r[f"{k}.total"], 3) for k in P}, "SHD(A est, B_full est)=", r["shd_A_vs_Bfull_est"])
