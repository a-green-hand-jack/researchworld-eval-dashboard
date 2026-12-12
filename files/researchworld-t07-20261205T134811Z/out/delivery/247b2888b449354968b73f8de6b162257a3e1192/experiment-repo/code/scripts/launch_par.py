"""One ibex job per benchmark that runs all its held-out splits as parallel processes (1 torch thread each).
python3 code/scripts/launch_par.py TAG BENCH [--regimes R X F] [--nsrc 10 30 100] [--cpus 12 --memory 32000]"""
import argparse, os, shutil, subprocess, sys
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems.data import make_splits, load_bench

ap = argparse.ArgumentParser()
ap.add_argument("tag"); ap.add_argument("bench")
ap.add_argument("--regimes", nargs="+", default=["R", "X", "S", "F"])
ap.add_argument("--nsrc", nargs="*", type=int, default=None)
ap.add_argument("--cpus", type=int, default=12); ap.add_argument("--memory", type=int, default=32000)
ap.add_argument("--time", type=int, default=14000)
a = ap.parse_args()
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
dirty = subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip()
if dirty:
    sys.exit("working tree dirty (code must be committed before launch):\n" + dirty)
X, names, _ = load_bench(a.bench, "/hutian/data/raw")
splits = [(sp.regime, sp.sid) for sp in make_splits(X, names, regimes=tuple(a.regimes))]
J = f"/hutian/jobs/{a.tag}_{a.bench}"
shutil.rmtree(J, ignore_errors=True); os.makedirs(f"{J}/data/raw"); os.makedirs(f"{J}/results")
shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
for f in (f"scores_{a.bench}.jbl", f"models_{a.bench}.jbl", "SHA256SUMS"):
    if os.path.exists(f"/hutian/data/raw/{f}"):
        shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
open(f"{J}/REVISION", "w").write(rev + "\n")
cmds = []
for reg, sid in splits:
    base = f"python3 -m fewitems.run --bench {a.bench} --regimes {reg} --sids {sid} --threads 1"
    cmds.append(f"({base} --designs random --nsrc {' '.join(map(str, a.nsrc))} --out results/raw_nsrc)" if a.nsrc else f"({base} --out results/raw)")
cmd = "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; " + " & ".join(cmds) + " & wait"
print(a.tag, a.bench, rev[:8], len(cmds), "processes", flush=True)
subprocess.run(["ht-resource", "run", os.environ.get("RES", "ibex"), "--cwd", J, "--note", f"{a.tag} {a.bench}" + (" nsrc" if a.nsrc else ""), "--cpus", str(a.cpus),
                "--memory", str(a.memory)] + ([] if os.environ.get("RES") == "local-compute" else ["--time", str(a.time)]) + ["--", "sh", "-c", cmd], check=True, stdout=subprocess.DEVNULL, stderr=None)
