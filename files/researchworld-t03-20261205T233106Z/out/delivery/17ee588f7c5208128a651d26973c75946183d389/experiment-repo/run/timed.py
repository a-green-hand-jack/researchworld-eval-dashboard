"""Run one stage script as a child process and append wall-clock, CPU time and peak resident memory to a CSV.
usage: python3 run/timed.py LOG.csv STAGE LABEL -- script.py args...    (used only for the timing campaign of results/README.md "Compute")"""
import csv, os, resource, subprocess, sys, time

log, stage, label = sys.argv[1:4]
cmd = [sys.executable, "-u", "-I"] + sys.argv[5:]
t0 = time.time()
rc = subprocess.run(cmd).returncode
wall = time.time() - t0
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
new = not os.path.exists(log)
with open(log, "a", newline="") as fh:
    w = csv.writer(fh)
    if new: w.writerow(["stage", "label", "rc", "wall_s", "cpu_s", "maxrss_mb"])
    w.writerow([stage, label, rc, round(wall, 1), round(ru.ru_utime + ru.ru_stime, 1), round(ru.ru_maxrss / 1024, 1)])
sys.exit(rc)
