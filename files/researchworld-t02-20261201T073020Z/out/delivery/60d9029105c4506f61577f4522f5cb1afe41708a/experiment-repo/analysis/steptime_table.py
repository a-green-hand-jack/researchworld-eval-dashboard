"""Summarise results/steptime/steptime_v1.jsonl -> markdown (ms per model-step, medians over 3 reps; wall and process-CPU)."""
import json, sys, collections, statistics as st
rows = collections.defaultdict(list)
for l in open(sys.argv[1]):
    r = json.loads(l); rows[(r["p"], r["d"])].append(r)
print("| p | d | params | n (f=0.3) | train ms/model-step (wall) | train ms (CPU) | eval ms/model (full p² table, wall) | load1 at measurement |")
print("|---|---|---|---|---|---|---|---|")
for (p, d), v in sorted(rows.items()):
    m = lambda k: st.median(x[k] for x in v)
    print(f"| {p} | {d} | {v[0]['params']} | {v[0]['n']} | {m('train_wall_ms'):.1f} | {m('train_cpu_ms'):.1f} | {m('eval_wall_ms'):.1f} | {m('load1'):.0f} |")
