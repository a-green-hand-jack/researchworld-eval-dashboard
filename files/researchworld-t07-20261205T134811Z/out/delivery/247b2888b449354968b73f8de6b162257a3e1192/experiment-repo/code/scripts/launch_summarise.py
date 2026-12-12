"""One ibex job per benchmark that turns its raw cubes (results/raw, and results/raw_nsrc if present) into results/interim/<bench>.pkl
(the per-benchmark summaries with the families x draws bootstrap). python3 code/scripts/launch_summarise.py TAG BENCH [BENCH ...] [--B 200]"""
import os, shutil, subprocess, sys, glob
args = sys.argv[1:]
B = "200"
if "--B" in args:
    i = args.index("--B"); B = args[i + 1]; del args[i:i + 2]
tag, benches = args[0], args[1:]
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert not subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip(), "dirty"
for b in benches:
    J = f"/hutian/jobs/{tag}_{b}"
    shutil.rmtree(J, ignore_errors=True); os.makedirs(f"{J}/data/raw"); os.makedirs(f"{J}/results/raw"); os.makedirs(f"{J}/results/interim")
    shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
    for f in (f"scores_{b}.jbl", f"models_{b}.jbl", "SHA256SUMS"):
        if os.path.exists(f"/hutian/data/raw/{f}"):
            shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
    for f in glob.glob(f"results/raw/{b}_[RXSF][0-9].npz"):
        shutil.copy(f, f"{J}/results/raw/")
    if glob.glob(f"results/raw_nsrc/{b}_[RXSF][0-9]_s*.npz"):
        os.makedirs(f"{J}/results/raw_nsrc")
        for f in glob.glob(f"results/raw_nsrc/{b}_[RXSF][0-9]_s*.npz"):
            shutil.copy(f, f"{J}/results/raw_nsrc/")
    open(f"{J}/REVISION", "w").write(rev + "\n")
    cmd = f"export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; python3 scripts/build_results.py --benchmarks {b} --summarise-only --jobs 1 --B {B} --syn /nonexistent"
    subprocess.run(["ht-resource", "run", os.environ.get("RES", "ibex"), "--cwd", J, "--note", f"{tag} summarise {b}", "--cpus", "2", "--memory", "24000"] + ([] if os.environ.get("RES") == "local-compute" else ["--time", "14000"]) + ["--", "sh", "-c", cmd],
                   check=True, stdout=subprocess.DEVNULL)
    print("started", b, flush=True)
