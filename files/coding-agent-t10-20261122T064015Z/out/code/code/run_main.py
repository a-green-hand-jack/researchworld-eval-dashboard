"""Launch G1 (main grid), G2 (N sweep), G3 (shift) of DESIGN.md. Usage: run_main.py [workers] [reps]"""
import sys, os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(__file__))
import runner as R
import sources as S
workers = int(sys.argv[1]) if len(sys.argv) > 1 else 32
reps = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
NS = [50, 100, 200, 500, 1000, 2000]
small = {"forest": [50, 100, 200], "ballots": [50, 100, 200]}
g1_sources = (S.PPI_SETS + ["plankton", "ballots"] + S.DERIVED +
              ["galaxies@oc3", "galaxies@uc3", "alphafold@oc3", "census_healthcare@oc3", "forest@oc3",
               "gene_expression@exp", "census_education@exp", "census_income@exp"] +
              [f"synB_b{b}" for b in (1, 2, 0.5, 0.25)] + [f"synG_c{c}" for c in (0, 0.5, 1, 2)])
g1 = [(s, n, 5000) for s in g1_sources for n in small.get(s.split("@")[0], NS)]
g2 = [(s, 500, N) for s in ["synB_b2", "synG_c1", "galaxies@oc3", "gene_expression@exp", "galaxies"]
      for N in [50, 250, 500, 2000, 5000, 50000] if not (N == 5000)]   # N=5000 cells already in G1
g3 = [("plankton_shift", n, 5000) for n in (100, 500, 2000)]
tasks = []
for exp, cells in [("G1", g1), ("G2", g2), ("G3", g3)]:
    tasks += R.make_tasks(exp, cells, reps, f"/work/results/raw/{exp}")
print(len(g1), len(g2), len(g3), "cells;", len(tasks), "tasks", flush=True)
R.run_pool(tasks, workers)
