"""Launch the higher-R (R = 2000) re-runs required by the Monte-Carlo stopping rule for the cells over the limit outside the six HELM benchmarks
(results/mc_seed_sd.csv, stage R100), for seeds 0, 1, 2 (seed 0 replaces the R=100 cells, seeds 1 and 2 measure the remaining sd), and the cross-fitted cells of every
benchmark over the limit. usage: python scripts/launch_hir_oll.py  (prints the job references)"""
import subprocess, sys
CORE = [  # (bench, splits, ks, memory MB)
    ("arc_challenge", "size,top", "50,100", 3000),
    ("bbh", "top", "50,100", 4000), ("bbh", "size", "50,100", 4000),
    ("ifeval", "top", "50,100", 3000),
    ("mmlu_pro", "random:0", "50", 8000), ("mmlu_pro", "size", "50", 8000), ("mmlu_pro", "top", "50", 8000),
    ("musr", "family:falcon,family:gemma,family:granite,family:llama,family:mistral,family:phi,family:qwen,family:yi", "50,100", 3000), ("musr", "top,size", "50,100", 3000),
    ("openllm_math", "random:0,size,top", "50,100", 3000),
]
CF = [("commonsense", "random:0,top", "50,100"), ("gsm", "random:0,top", "50,100"), ("legalbench", "random:0,top", "50,100"), ("math", "random:0,top", "50,100"),
      ("med_qa", "random:0,top", "50,100"), ("mmlu", "random:0,top", "50,100"), ("arc_challenge", "top", "50,100"), ("arc_challenge", "size", "50"), ("gpqa", "random:0", "50,100"),
      ("mmlu_pro", "top", "50,100"), ("musr", "random:0,size", "50,100"), ("openllm_math", "random:0,size,top", "50,100")]
for s in (0, 1, 2):
    out = f"/hutian/results_hiR/s{s}"
    for b, sp, ks, mem in CORE:
        cmd = f"cd /hutian/repo && OMP_NUM_THREADS=1 python src/run.py --bench {b} --splits {sp} --ks {ks} --R 2000 --seed {s} --out {out}"
        r = subprocess.run(["ht-resource", "run", "--cpus", "1", "--memory", str(mem), "--note", f"hiR s{s} core {b} {sp[:20]} k={ks}", "local-compute", "--", "bash", "-c", cmd], capture_output=True, text=True)
        print(b, sp[:12], s, [l for l in r.stdout.splitlines() if '"ref"' in l] or r.stdout[-200:] + r.stderr[-200:])
    for b, sp, ks in CF:
        cmd = f"cd /hutian/repo && OMP_NUM_THREADS=1 python src/run_crossfit.py --bench {b} --splits {sp} --ks {ks} --Fs 5 --R 2000 --seed {s} --out {out}"
        r = subprocess.run(["ht-resource", "run", "--cpus", "1", "--memory", "3000", "--note", f"hiR s{s} cf {b} {sp} k={ks}", "local-compute", "--", "bash", "-c", cmd], capture_output=True, text=True)
        print("cf", b, sp, s, [l for l in r.stdout.splitlines() if '"ref"' in l] or r.stdout[-200:] + r.stderr[-200:])
