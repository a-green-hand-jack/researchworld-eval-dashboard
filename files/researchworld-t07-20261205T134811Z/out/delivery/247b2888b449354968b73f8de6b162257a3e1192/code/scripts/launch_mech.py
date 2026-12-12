"""Start the synthetic mechanism / cross-fitting study: one ibex job per (world, shift, block of replications). python code/scripts/launch_mech.py TAG [stylised|fitted]
stylised: weak1, rasch1, strong4 (Brief rev 9) and miss1 (misspecified; rev 10), 60 replications = 2 blocks of 30, n in 10, 25, 50, 100, N = 1000.
fitted: one world per benchmark (13), items and abilities fitted to the real matrix, 40 replications (2 blocks of 20 for bbh and mmlu_pro), n = nominal_n(f, N), f in 2, 5, 10%."""
import os, shutil, subprocess, sys
tag, which = sys.argv[1], sys.argv[2:] or ["stylised", "fitted"]
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert not subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip(), "dirty"
BENCH = ["ifeval", "musr", "gpqa", "gsm", "arc_challenge", "bbh", "mmlu_pro", "openllm_math", "commonsense", "legalbench", "math", "med_qa", "mmlu"]
jobs = []
if "stylised" in which:
    for world in ("weak1", "rasch1", "strong4", "miss1"):
        for shift in (0, 2):
            for blk in (0, 1):
                jobs.append((world, shift, blk, 30, f"--world {world} --shift {shift} --reps 30 --rep0 {30 * blk} --draws 4", f"{world}_{shift}_b{blk}", 4000, 7000))
if "fitted" in which:
    for b in BENCH:
        nb = 2 if b in ("bbh", "mmlu_pro") else 1; r = 40 // nb
        for shift in (0, 2):
            for blk in range(nb):
                jobs.append((f"fit:{b}", shift, blk, r, f"--world fit:{b} --shift {shift} --reps {r} --rep0 {r * blk} --draws 4 --fs 0.02 0.05 0.1 --priors 1 --m_src 100", f"fit_{b}_{shift}_b{blk}", 8000, 14000))
for world, shift, blk, r, args, name, mem, tmax in jobs:
    J = f"/hutian/jobs/{tag}_{name}"
    shutil.rmtree(J, ignore_errors=True); os.makedirs(f"{J}/data/raw")
    shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
    if world.startswith("fit:"):
        for f in (f"scores_{world[4:]}.jbl", f"models_{world[4:]}.jbl", "SHA256SUMS"):
            if os.path.exists(f"/hutian/data/raw/{f}"):
                shutil.copy(f"/hutian/data/raw/{f}", f"{J}/data/raw/")
    open(f"{J}/REVISION", "w").write(rev + "\n")
    cmd = f"python3 scripts/synthetic_mechanism.py {args} --out results/synthetic_mech/{name}.csv"
    subprocess.run(["ht-resource", "run", "ibex", "--cwd", J, "--note", f"{tag} mech {name}", "--cpus", "1", "--memory", str(mem), "--time", str(tmax), "--", "sh", "-c", cmd],
                   check=True, stdout=subprocess.DEVNULL)
    print("started", name, flush=True)
