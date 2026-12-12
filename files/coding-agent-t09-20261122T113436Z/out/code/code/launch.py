"""Launch the full grid. usage: python launch.py [blocks...]  (default all). Results -> results/raw. Resumable (finished worlds skipped)."""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from gate import runner, experiments as X
blocks = sys.argv[1:] or ["real", "scale", "degree", "family", "nuis", "edgeq", "cap"]
R = 300
jobs = [j for b in blocks for j in X.block(b, R=R)]
print(len(jobs), "jobs; code revision", runner.code_revision(), flush=True)
# pre-warm the Louvain caches of the real graphs sequentially (avoids concurrent writes)
from gate import dgp
seen = set()
for j in jobs:
    s = j["spec"]
    k = (s["graph"]["kind"], s.get("cluster_cap", 1 / 40), s.get("edge_q", 0.0), s["seed"] if s.get("edge_q", 0) else 0)
    if s["graph"]["kind"] in ("stanford", "egofb") and k not in seen:
        seen.add(k); dgp.World(s); print("warmed", k, flush=True)
t = time.time(); runner.run_all(jobs, procs=4); print("ALL DONE", time.time() - t, flush=True)
