"""One local job per benchmark for the adaptive reference. RES=local-compute python3 code/scripts/launch_adaptive.py TAG BENCH [BENCH ...]"""
import os, shutil, subprocess, sys, glob
tag, benches = sys.argv[1], sys.argv[2:]
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert not subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip(), "dirty"
for b in benches:
    J = f"/hutian/jobs/{tag}_{b}"
    shutil.rmtree(J, ignore_errors=True)
    for d in ("data/raw", "results/raw"):
        os.makedirs(f"{J}/{d}")
    shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
    for f in (f"scores_{b}.jbl", f"models_{b}.jbl", "SHA256SUMS"):
        if os.path.exists(f"/hutian/data/raw/{f}"):
            shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
    for f in glob.glob(f"results/raw/{b}_[RXSF][0-9].npz"):
        shutil.copy(f, f"{J}/results/raw/")
    shutil.copy("results/freeze.json", f"{J}/results/freeze.json")
    open(f"{J}/REVISION", "w").write(rev + "\n")
    subprocess.run(["ht-resource", "run", os.environ.get("RES", "local-compute"), "--cwd", J, "--note", f"{tag} adaptive {b}", "--cpus", "2", "--memory", "12000", "--",
                    "sh", "-c", f"export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2; python3 scripts/adaptive_reference.py {b} --out results/adaptive_raw"], check=True, stdout=subprocess.DEVNULL)
    print("started", b, flush=True)
