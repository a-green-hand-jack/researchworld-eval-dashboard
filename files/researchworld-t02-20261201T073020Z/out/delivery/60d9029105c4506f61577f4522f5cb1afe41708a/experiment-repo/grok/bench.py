import sys, time, json, torch
sys.path.insert(0, "/hutian/repo")
from grok.core import run_batch
p, d, f, S, steps, thr = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
n = int(round(f * p * p))
cfg = dict(p=p, d=d, n=n, budget=steps, threads=thr, stop="val", head_dim=int(sys.argv[7]) if len(sys.argv) > 7 else 16)
t = time.perf_counter(); c = time.process_time()
out = run_batch(cfg, list(range(S)))
w = time.perf_counter() - t; cp = time.process_time() - c
print(json.dumps(dict(p=p, d=d, n=n, S=S, steps=steps, threads=thr, wall_per_step_ms=1e3 * w / steps, cpu_per_step_ms=1e3 * cp / steps,
      final_val=[float(o["traj"]["val_acc"][-1]) for o in out], final_train=[float(o["traj"]["train_acc"][-1]) for o in out], load=open('/proc/loadavg').read().split()[0])))
