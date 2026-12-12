"""Start the synthetic validation: one ibex job per (world, shift). python code/scripts/launch_syn.py TAG"""
import os, shutil, subprocess, sys
tag = sys.argv[1]
only = set(sys.argv[2:])  # optional "world:shift" filters
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert not subprocess.check_output(["git", "status", "--porcelain", "code"]).decode().strip(), "dirty"
for world in ("rasch", "2pl", "3d"):
    for shift in (0, 2):
        if only and f"{world}:{shift}" not in only:
            continue
        J = f"/hutian/jobs/{tag}_{world}_{shift}"
        shutil.rmtree(J, ignore_errors=True); os.makedirs(J)
        shutil.copytree("code/fewitems", f"{J}/fewitems", ignore=shutil.ignore_patterns("__pycache__")); shutil.copytree("code/scripts", f"{J}/scripts")
        open(f"{J}/REVISION", "w").write(rev + "\n")
        cmd = f"python3 scripts/synthetic.py --world {world} --shift {shift} --reps 40 --draws 5 --out results/synthetic/{world}_{shift}.csv"
        subprocess.run(["ht-resource", "run", "ibex", "--cwd", J, "--note", f"{tag} synthetic {world} shift {shift}", "--cpus", "4", "--memory", "8000",
                        "--time", "10000", "--", "sh", "-c", cmd], check=True, stdout=subprocess.DEVNULL)
        print("started", world, shift, flush=True)
