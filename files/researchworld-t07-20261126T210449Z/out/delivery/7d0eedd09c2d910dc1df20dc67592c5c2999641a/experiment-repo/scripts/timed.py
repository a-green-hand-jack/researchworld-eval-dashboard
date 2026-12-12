#!/usr/bin/env python3
"""Run a command and print its wall-clock time, CPU time and peak memory (resident set of the largest child).
usage: python3 scripts/timed.py LABEL COMMAND [ARGS...]"""
import resource, subprocess, sys, time
t = time.time()
rc = subprocess.call(sys.argv[2:])
u = resource.getrusage(resource.RUSAGE_CHILDREN)
print(f"TIMED {sys.argv[1]} exit={rc} wall_s={time.time() - t:.0f} cpu_s={u.ru_utime + u.ru_stime:.0f} maxrss_mb={u.ru_maxrss / 1024:.0f}", flush=True)
sys.exit(rc)
