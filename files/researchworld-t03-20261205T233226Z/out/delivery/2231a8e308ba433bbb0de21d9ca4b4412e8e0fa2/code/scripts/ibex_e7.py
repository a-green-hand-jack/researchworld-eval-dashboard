"""Run German E7 refit shards in parallel on one cluster node. usage: ibex_e7.py NPROC MODEL STEP LO HI  (WORK from SHAPSTAB_WORK, data from SHAPSTAB_RAW)
Shards of STEP instances of the first 50 population instances between LO and HI (see e7_refit.py)."""
import os, sys, subprocess
from multiprocessing import Pool
here = os.path.dirname(os.path.abspath(__file__))


def run(task):
    m, lo, hi = task
    r = subprocess.run([sys.executable, "-I", os.path.join(here, "e7_refit.py"), "german", m, "50", str(lo), str(hi)], capture_output=True, text=True)
    print(m, lo, hi, "rc", r.returncode, r.stdout.strip().splitlines()[-1:], r.stderr.strip()[-300:], flush=True)
    return r.returncode


if __name__ == "__main__":
    nproc, m, step, lo0, hi0 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    tasks = [(m, lo, min(lo + step, hi0)) for lo in range(lo0, hi0, step)]
    with Pool(int(nproc)) as p:
        rcs = list(p.imap_unordered(run, tasks))
    print("HUTIAN_DONE", sum(rc != 0 for rc in rcs), "failed of", len(tasks))
