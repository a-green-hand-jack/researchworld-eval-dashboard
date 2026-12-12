"""Submit every experiment of the study as a job on `local-compute` (ht-resource run). Each job calls run_real.py / synth.py /
theory_real.py and writes into results/raw. `python launch_all.py --list` prints the commands only (the README's command list)."""
import subprocess, sys, shlex
R = "python3 -u run_real.py"
ENV = "env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2"
jobs = []   # (cpus, memory_mb, command)
def add(cmd, cpus=2, mem=4000): jobs.append((cpus, mem, cmd))

SEEDS = [0, 1, 2]
# --- main: dense MTEB blocks (random-model and leave-family-out holdout; all targets, and fixed 30% target set for paired comparisons)
for ds in ["mteb_eng_v2", "mteb_eng_v1", "mteb_multi"]:
    for s in SEEDS:
        add(f"{R} {ds} random --seed {s}")
        add(f"{R} {ds} random --seed {s} --target-frac 0.3")
        add(f"{R} {ds} group --seed {s} --target-frac 0.3")
# --- HELM Lite (10 scenarios, 5 folds) and Open LLM Leaderboard (6 benchmarks, 5 folds; random / family / temporal holdout)
for s in SEEDS:
    for sch in ["random", "group"]:
        add(f"{R} helm_lite {sch} --folds 5 --seed {s}")
        add(f"{R} helm_lite {sch} --folds 5 --seed {s} --target-frac 0.3")
for sch in ["random", "group", "time"]:
    add(f"{R} olb {sch} --folds 5 --seed 0", 4, 16000)
    add(f"{R} olb {sch} --folds 5 --seed 0 --target-frac 0.3", 4, 16000)
# --- sparse history: full MTEB matrix (428 models x tasks with >=40 models), and masked history on the dense blocks
SP = "--sels random,hub,maxvar,stratified,pivqr,medoids,greedyA_fa,greedyA_emp,greedyA_avail"   # + per-model design among the tasks a model has
for sch in ["random", "group"]:
    add(f"{R} mteb_sparse {sch} --seed 0 {SP}", 4, 16000)
    for s in SEEDS:
        add(f"{R} mteb_sparse {sch} --seed {s} --target-frac 0.3 {SP}", 4, 16000)
for ds in ["mteb_eng_v2", "mteb_eng_v1"]:
    for hm in [0.3, 0.6, 0.8]:
        for s in [0, 1]:
            add(f"{R} {ds} random --seed {s} --target-frac 0.3 --hist-mask {hm} --sels random,greedyA_fa,lomo_fa,pivqr,hub,medoids")
# --- C4: category-restricted targets (targets = one task type, selection among the other types)
for t in ["Classification", "Clustering", "Retrieval", "STS"]:
    for s in [0, 1]:
        add(f"{R} mteb_eng_v2 random --seed {s} --target-type {t} --sels random,greedyA_fa,greedyA_tgt,lomo_fa,pivqr,hub,medoids,stratified")
# --- C6 ablations: history size M, benchmark pool N, predictor rank r, ridge tau
for ds in ["mteb_eng_v2", "mteb_eng_v1"]:
    for m in [20, 40, 70]:
        for s in [0, 1]:
            add(f"{R} {ds} random --seed {s} --target-frac 0.3 --max-train {m} --sels random,greedyA_fa,lomo_fa,pivqr,hub,medoids")
for n in [10, 20, 30]:
    for s in [0, 1]:
        add(f"{R} mteb_eng_v2 random --seed {s} --target-frac 0.3 --sub-bench {n} --sels random,greedyA_fa,lomo_fa,pivqr,hub,medoids")
for r in [1, 2, 3, 4, 6, 8, 12]:
    for s in [0, 1]:
        add(f"{R} mteb_eng_v2 random --seed {s} --target-frac 0.3 --preds mean,fa --grid 'fa={r}' --tag +fixr{r} --sels random,greedyA_fa,medoids")
for t in [0.01, 0.1, 0.3, 1.0, 3.0]:
    for s in [0, 1]:
        add(f"{R} mteb_eng_v2 random --seed {s} --target-frac 0.3 --preds mean,ridge --grid 'ridge={t}' --tag +fixtau{t} --sels random,greedyA_fa,medoids")
# --- baseline: soft-impute matrix completion (separate, k-restricted run)
for ds in ["mteb_eng_v2", "mteb_eng_v1"]:
    for s in SEEDS:
        add(f"{R} {ds} random --seed {s} --target-frac 0.3 --preds mean,fa,ridge,knn,softimpute --ks 1,2,3,5,8,12,20 --sels random,greedyA_fa,medoids,hub --tag +softimp")
for s in SEEDS:
    add(f"{R} helm_lite random --folds 5 --seed {s} --target-frac 0.3 --preds mean,fa,ridge,knn,softimpute --ks 1,2,3,5 --sels random,greedyA_fa,medoids,hub --tag +softimp")
# --- theory
add("python3 -u synth.py /hutian/repo/results/raw --seeds 20", 4, 8000)
add("python3 -u theory_real.py /hutian/repo/results")

def out_stem(cmd):
    """results/raw file stem a run_real.py command writes (mirrors run_real.py's tag), or None for the other scripts."""
    import re
    if "run_real.py" not in cmd: return None
    t = shlex.split(cmd); g = lambda f: t[t.index(f) + 1] if f in t else None
    return (f"{t[3]}__{t[4]}" + ("" if g('--target-frac') is None else '+tgt%g' % float(g('--target-frac'))) + ("" if g('--target-type') is None else '+type_' + g('--target-type'))
            + ("" if g('--max-train') is None else '+M%d' % int(g('--max-train'))) + ("" if not g('--hist-mask') else '+hist%g' % float(g('--hist-mask')))
            + ("" if not g('--sub-bench') else '+N%d' % int(g('--sub-bench'))) + (g('--tag') or "") + f"__s{g('--seed')}")

if __name__ == "__main__":
    if "--missing" in sys.argv:      # resubmit only the runs whose raw output does not exist yet (after a failure); --skip PATTERN omits running ones
        import os
        skip = sys.argv[sys.argv.index('--skip') + 1] if '--skip' in sys.argv else None
        jobs[:] = [j for j in jobs if out_stem(j[2]) and not os.path.exists(f"/hutian/repo/results/raw/{out_stem(j[2])}__cases.parquet") and not (skip and skip in j[2])]
    if "--list" in sys.argv:
        for c, m, cmd in jobs: print(cmd)
        sys.exit()
    start = int(sys.argv[sys.argv.index('--start') + 1]) if '--start' in sys.argv else 0
    for c, m, cmd in jobs[start:]:
        note = cmd.replace("python3 -u ", "")[:140]
        subprocess.run(["ht-resource", "run", "local-compute", "--cwd", "/hutian/repo/code", "--cpus", str(c), "--memory", str(m), "--note", note, "--", "bash", "-c", f"{ENV} {cmd}"], check=True, capture_output=True)
    print(len(jobs), "jobs submitted")
