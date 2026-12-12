"""One ibex job per benchmark replaying all its held-out splits (K10 ingredients; see k10_replay.py). python3 code/scripts/launch_k10.py TAG BENCH [--cpus 12 --memory 24000]
Needs the stored cubes (results/raw) and the benchmark data; writes results/k10_raw/*.npz in the job directory."""
import argparse, os, shutil, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems.data import make_splits, load_bench

ap = argparse.ArgumentParser()
ap.add_argument("tag"); ap.add_argument("bench"); ap.add_argument("--cpus", type=int, default=12); ap.add_argument("--memory", type=int, default=24000); ap.add_argument("--time", type=int, default=14000)
a = ap.parse_args()
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
dirty = subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip()
if dirty:
    sys.exit("working tree dirty (code must be committed before launch):\n" + dirty)
X, names, _ = load_bench(a.bench, "/hutian/data/raw")
splits = [(sp.regime, sp.sid) for sp in make_splits(X, names, regimes=("R", "X", "S", "F"))]
J = f"/hutian/jobs/{a.tag}_{a.bench}"
shutil.rmtree(J, ignore_errors=True); os.makedirs(f"{J}/data/raw"); os.makedirs(f"{J}/results/raw"); os.makedirs(f"{J}/results/k10_raw")
shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
for f in (f"scores_{a.bench}.jbl", f"models_{a.bench}.jbl", "SHA256SUMS"):
    if os.path.exists(f"/hutian/data/raw/{f}"):
        shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
for reg, sid in splits:
    shutil.copy(f"results/raw/{a.bench}_{reg}{sid}.npz", f"{J}/results/raw/")
open(f"{J}/REVISION", "w").write(rev + "\n")
cmds = [f"(python3 scripts/k10_replay.py --bench {a.bench} --regimes {reg} --sids {sid} --threads 1)" for reg, sid in splits]
cmd = "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; " + " & ".join(cmds) + " & wait"
print(a.tag, a.bench, rev[:8], len(cmds), "processes", flush=True)
subprocess.run(["ht-resource", "run", os.environ.get("RES", "ibex"), "--cwd", J, "--note", f"{a.tag} {a.bench}", "--cpus", str(a.cpus), "--memory", str(a.memory)]
               + ([] if os.environ.get("RES") == "local-compute" else ["--time", str(a.time)]) + ["--", "sh", "-c", cmd], check=True, stdout=subprocess.DEVNULL, stderr=None)
