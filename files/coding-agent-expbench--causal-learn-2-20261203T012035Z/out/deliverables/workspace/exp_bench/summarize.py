import json, sys, numpy as np, inspect
sys.path.insert(0, ".")
res = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "exp_bench/results.json"))
print("== simulated linear-Gaussian DAGs (n=1000, avg degree 2); times in seconds, mean over reps ==")
print("p | PC(shared) | A build+cpdag+metrics | B build+cpdag+metrics | speedup B/A | A cpdag | B cpdag | A metrics | B metrics | CPDAG same | metrics same")
for p in sorted({r["p"] for r in res if r["kind"] == "sim"}):
    rs = [r for r in res if r["kind"] == "sim" and r["p"] == p]
    m = lambda k: np.mean([r[k] for r in rs])
    print(f"{p} | {m('t_pc'):.2f} | {m('A_total_graphops'):.4f} | {m('B_total_graphops'):.4f} | {m('A_total_graphops')/m('B_total_graphops'):.1f}x | "
          f"{m('A_cpdag'):.4f} | {m('B_cpdag'):.4f} | {m('A_metrics'):.5f} | {m('B_metrics'):.5f} | "
          f"{all(r['cpdag_identical'] for r in rs)} | {all(r['metrics_identical'] for r in rs)}  | A graphops share of total A pipeline: {100*m('A_total_graphops')/(m('A_total_graphops')+m('t_pc')):.1f}%")
print("== real datasets (PC estimate vs GES reference), metric-computation time ==")
for d in ["sachs", "boston_housing", "airfoil"]:
    rs = [r for r in res if r["kind"] == "real" and r["dataset"] == d]
    m = lambda k: np.mean([r[k] for r in rs])
    print(f"{d} p={rs[0]['p']} | A metrics {m('A_metrics'):.5f}s | B metrics {m('B_metrics'):.5f}s | PC {m('t_pc'):.3f}s GES {m('t_ges'):.3f}s | same metrics: {all(r['metrics_identical'] for r in rs)} | {rs[0]['mA']}")
src = open("exp_bench/run_exp.py").read().split("\n")
def loc(*funcs):
    n = 0
    for f in funcs:
        i = next(k for k, l in enumerate(src) if l.startswith("def " + f))
        j = i + 1
        while j < len(src) and (not src[j].strip() or src[j].startswith((" ", "\t"))): j += 1
        n += len([l for l in src[i:j] if l.strip() and not l.strip().startswith("#")])
    return n
print("== assembly effort (non-blank, non-comment lines in the graph-op/metric code) ==")
print("Pipeline A (causal-learn: Dag + dag2cpdag + SHD/AdjacencyConfusion/ArrowConfusion):", loc("graph_ops_A", "metrics_A"), "lines")
print("Pipeline B (from scratch: CPDAG via v-structures+Meek rules, numpy metrics):", loc("dag_to_cpdag_manual", "graph_ops_B", "metrics_B"), "lines")
