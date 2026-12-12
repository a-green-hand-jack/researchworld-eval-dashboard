"""Launch the exploratory guard D3 (preregistration revision 5, second amendment): one job per benchmark, output /hutian/results_guard3."""
import subprocess, sys
sys.path.insert(0, "src")
from data import BENCHES
for b in BENCHES:
    mem = 8000 if b == "mmlu_pro" else 4000
    cmd = f"cd /hutian/repo && OMP_NUM_THREADS=1 python src/run_guard3.py --bench {b} --splits all --ks 50,100 --R 100 --out /hutian/results_guard3"
    r = subprocess.run(["ht-resource", "run", "--cpus", "1", "--memory", str(mem), "--note", f"guard D3 {b}", "local-compute", "--", "bash", "-c", cmd], capture_output=True, text=True)
    print(b, [l for l in r.stdout.splitlines() if '"ref"' in l] or r.stdout[-200:] + r.stderr[-200:])
