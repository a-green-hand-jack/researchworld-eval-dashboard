"""Re-runs one stored cell (r15 grid n=50 m=15, R=200 first replicates) with the current code and checks identity with the stored v1 replicates
(simlib was extended by M8 after the v1 run; M8 draws no random numbers, so M0-M6 must be bit-identical)."""
import sys, pickle, numpy as np
sys.path.insert(0, "/work/code")
from run_experiments import make_world
from simlib import run_cell
d = pickle.load(open("/work/results/raw/r15__grid__n50__m15.pkl", "rb")); key, kind, n, m, R = d["task"]
w = make_world("r15"); recs = run_cell(w, n, m, "grid", 200, d["seed"], do_cond=True)
bad = 0
for a, b in zip(recs, d["recs"][:200]):
    for k in ["m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m5c", "m6", "truth"]:
        if not np.allclose(np.array(a[k], float), np.array(b[k], float), atol=1e-12): bad += 1
print("replicates compared: 200; mismatching fields:", bad, "; m8 present in new run:", "m8" in recs[0], "; in stored:", "m8" in d["recs"][0])
