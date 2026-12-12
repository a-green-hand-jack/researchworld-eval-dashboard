"""Run German value-table shards in parallel on one node. usage: ibex_tables.py NPROC  (WORK from SHAPSTAB_WORK)"""
import os, sys, subprocess
from multiprocessing import Pool
here = os.path.dirname(os.path.abspath(__file__))

def run(task):
    m, lo, hi = task
    r = subprocess.run([sys.executable, "-I", os.path.join(here, "tables.py"), "german", m, str(lo), str(hi)], capture_output=True, text=True)
    print(m, lo, hi, "rc", r.returncode, r.stdout.strip().splitlines()[-1:] , r.stderr.strip()[-300:], flush=True)
    return r.returncode

if __name__ == "__main__":
    tasks = [("mlp", lo, lo + 5) for lo in range(0, 20, 5)]
    with Pool(int(sys.argv[1])) as p:
        rcs = list(p.imap_unordered(run, tasks))
    print("HUTIAN_DONE", sum(rc != 0 for rc in rcs), "failed of", len(tasks))
