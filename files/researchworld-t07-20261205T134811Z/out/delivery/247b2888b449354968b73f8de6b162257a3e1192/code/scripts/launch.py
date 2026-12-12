"""Build self-contained job directories and start them on ibex.
python code/scripts/launch.py TAG BENCH [--regimes R X F] [--per-split] [--nsrc 10 30 100] [--dry]
Each job runs `python -m fewitems.run` for one benchmark (or one split) and writes results/raw (or raw_nsrc)."""
import argparse, os, shutil, subprocess, sys
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems.data import make_splits, load_bench, OPENLLM

ap = argparse.ArgumentParser()
ap.add_argument("tag"); ap.add_argument("bench")
ap.add_argument("--regimes", nargs="+", default=["R", "X", "S", "F"])
ap.add_argument("--per-split", action="store_true")
ap.add_argument("--nsrc", nargs="*", type=int, default=None)
ap.add_argument("--cpus", type=int, default=4)
ap.add_argument("--memory", type=int, default=12000)
ap.add_argument("--time", type=int, default=14000)
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
dirty = subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip()
if dirty:
    sys.exit("working tree dirty (code must be committed before launch):\n" + dirty)
X, names, _ = load_bench(a.bench, "/hutian/data/raw")
splits = [(sp.regime, sp.sid) for sp in make_splits(X, names, regimes=tuple(a.regimes))]
groups = [[s] for s in splits] if a.per_split else [splits]
for g in groups:
    name = f"{a.tag}_{a.bench}" + (f"_{g[0][0]}{g[0][1]}" if a.per_split else "")
    J = f"/hutian/jobs/{name}"
    shutil.rmtree(J, ignore_errors=True)
    os.makedirs(f"{J}/data/raw"); os.makedirs(f"{J}/results")
    shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree("code/scripts", f"{J}/scripts")
    for f in (f"scores_{a.bench}.jbl", f"models_{a.bench}.jbl", "SHA256SUMS"):
        if os.path.exists(f"/hutian/data/raw/{f}"):
            shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
    open(f"{J}/REVISION", "w").write(rev + "\n")
    cmds = []
    for reg, sid in g:
        base = f"python3 -m fewitems.run --bench {a.bench} --regimes {reg} --sids {sid} --threads {a.cpus}"
        if a.nsrc:
            cmds.append(f"{base} --designs random --nsrc {' '.join(map(str, a.nsrc))} --out results/raw_nsrc")
        else:
            cmds.append(f"{base} --out results/raw")
    cmd = f"export OMP_NUM_THREADS={a.cpus} OPENBLAS_NUM_THREADS={a.cpus} MKL_NUM_THREADS={a.cpus}; " + " && ".join(cmds)
    print(name, rev[:8], cmd, flush=True)
    if not a.dry:
        subprocess.run(["ht-resource", "run", "ibex", "--cwd", J, "--note", f"{a.tag} {a.bench}" + (f" {g[0][0]}{g[0][1]}" if a.per_split else ""),
                        "--cpus", str(a.cpus), "--memory", str(a.memory), "--time", str(a.time), "--", "sh", "-c", cmd], check=True)
