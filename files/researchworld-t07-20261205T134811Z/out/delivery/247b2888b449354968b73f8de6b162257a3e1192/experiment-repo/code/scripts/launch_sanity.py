"""One ibex job per development benchmark: the five random-regime folds of scripts/sanity_published.py as parallel processes.
python3 code/scripts/launch_sanity.py TAG [BENCH ...]"""
import os, shutil, subprocess, sys
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems.data import DEV
tag, benches = sys.argv[1], sys.argv[2:] or DEV
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert not subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip(), "dirty"
for b in benches:
    J = f"/hutian/jobs/{tag}_{b}"
    shutil.rmtree(J, ignore_errors=True); os.makedirs(f"{J}/data/raw"); os.makedirs(f"{J}/results")
    shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
    for f in (f"scores_{b}.jbl", f"models_{b}.jbl", "SHA256SUMS"):
        if os.path.exists(f"/hutian/data/raw/{f}"):
            shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
    open(f"{J}/REVISION", "w").write(rev + "\n")
    cmd = "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; " + " & ".join(f"(python3 scripts/sanity_published.py --bench {b} --sids {i} --threads 1 --out results/sanity_raw)" for i in range(5)) + " & wait"
    subprocess.run(["ht-resource", "run", "ibex", "--cwd", J, "--note", f"{tag} sanity {b}", "--cpus", "5", "--memory", "16000", "--time", "14000", "--", "sh", "-c", cmd],
                   check=True, stdout=subprocess.DEVNULL)
    print("started", b, flush=True)
