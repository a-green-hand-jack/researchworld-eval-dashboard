import sys, numpy as np
sys.path.insert(0, "/work/code")
from simlib import *
w = SynthWorld(K=90, tau=0.2)
for n in (100, 400, 1600):
    recs = run_cell(w, n, 90, "grid", 300, 5, B=500)
    for k in ["m5c", "m5"]:
        print(n, k, {a: round(float(b), 4) for a, b in summarize(recs, k).items()}, flush=True)
