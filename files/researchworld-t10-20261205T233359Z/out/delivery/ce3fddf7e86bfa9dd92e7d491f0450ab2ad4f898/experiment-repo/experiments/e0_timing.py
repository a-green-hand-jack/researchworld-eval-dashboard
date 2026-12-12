"""E0: wall-clock seconds per repetition (all 36 arms, mean + 9 quantile levels, G=800 grid, K=5) at the largest n, one process, one thread.
usage: e0_timing.py <source> <n> <N> <reps>  -> appends a row to results/e0_timing.csv"""
import sys, os, time, csv, platform
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("NUMBA_NUM_THREADS", "1")
from calppi.pools import get_source
from calppi.sim import run_cell, ARMS
src, n, N, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
s = get_source(src)
run_cell(s, min(n, 200), min(N, 500), 1, seed=99)          # compile / warm-up
t = time.time(); run_cell(s, n, N, reps, seed=1); sec = (time.time() - t) / reps
t = time.time(); run_cell(s, n, N, reps, seed=1, quant=False); sec_mean = (time.time() - t) / reps
path = os.path.join(RESULTS, "e0_timing.csv")
new = not os.path.exists(path)
with open(path, "a", newline="") as fh:
    w = csv.writer(fh)
    if new: w.writerow(["source", "n", "N", "reps_timed", "sec_per_rep_mean_and_quantiles", "sec_per_rep_mean_only", "n_arms", "host_load_note"])
    w.writerow([src, n, N, reps, round(sec, 3), round(sec_mean, 3), len(ARMS), f"{platform.node()} shared host, 1 thread"])
print(src, n, N, sec, sec_mean)
