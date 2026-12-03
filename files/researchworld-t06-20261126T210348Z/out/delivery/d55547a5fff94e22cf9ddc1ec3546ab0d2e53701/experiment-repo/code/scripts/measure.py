"""Run a script and report its CPU time and peak resident memory (children of this process).

usage: python3 measure.py <label> <script.py> [args...]   (run from code/scripts; appends to ../../results/compute_measured.csv)
"""
import csv, os, resource, subprocess, sys, time

label, cmd = sys.argv[1], sys.argv[2:]
t0 = time.time()
rc = subprocess.run([sys.executable, "-I", "-u"] + cmd, stdout=subprocess.DEVNULL).returncode
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "results", "compute_measured.csv")
new = not os.path.exists(out)
with open(out, "a", newline="") as f:
    w = csv.writer(f)
    if new: w.writerow(["label", "command", "exit", "wall_s", "cpu_user_s", "cpu_sys_s", "peak_rss_mb"])
    w.writerow([label, " ".join(cmd), rc, round(time.time() - t0, 1), round(ru.ru_utime, 1), round(ru.ru_stime, 1),
                round(ru.ru_maxrss / 1024, 0)])
sys.exit(rc)
