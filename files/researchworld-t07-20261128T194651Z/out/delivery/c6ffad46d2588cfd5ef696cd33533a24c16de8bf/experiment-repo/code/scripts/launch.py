"""Launch the experiment jobs on local-compute (one job per variant x benchmark group x protocol [x n for big benchmarks]).
python -I code/scripts/launch.py CODEDIR CELLROOT VARIANT [--dry]
VARIANT in: baselines | strat | sel | ic | ir | reg | s3c | sel_existing | confirm | main | abl_ridge | abl_lr | abl_n1_0.25 | abl_n1_0.75 | abl_strat | abl_dopt | abl_src | bp_extrap
CODEDIR: a frozen export of the repository's code/ (jobs run from it); CELLROOT: output root (cells go to CELLROOT/VARIANT)."""
import sys, os, subprocess
PASS = [f"{k}={os.environ[k]}" for k in ("BP_DATA", "BP_PKG") if k in os.environ]   # data location, forwarded to the jobs
code, root, variant = sys.argv[1:4]; dry = "--dry" in sys.argv
OPENLLM_SMALL = ["gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
HELM = ["commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
ARGS = {  # variant -> (pred, n1_frac, s1_arm, protocols, ns, D)
    "main": ("auto", 0.5, "uniform", ["extrap", "interp_family", "bp_interp"], "25,50,100,200", 200),
    "bp_extrap": ("auto", 0.5, "uniform", ["bp_extrap"], "50,100", 200),
    "abl_ridge": ("ridge", 0.5, "uniform", ["extrap", "interp_family"], "50,100", 100),
    "abl_lr": ("lr", 0.5, "uniform", ["extrap", "interp_family"], "50,100", 100),
    "abl_n1_0.25": ("auto", 0.25, "uniform", ["extrap", "interp_family"], "50,100", 100),
    "abl_n1_0.75": ("auto", 0.75, "uniform", ["extrap", "interp_family"], "50,100", 100),
    "abl_strat": ("auto", 0.5, "strat", ["extrap", "interp_family"], "50,100", 100),
    "abl_dopt": ("auto", 0.5, "dopt", ["extrap", "interp_family"], "50,100", 100),
    "abl_src": ("src", 0.0, "uniform", ["extrap", "interp_family"], "25,50,100,200", 200),
}
def submit(code, note, cmd):
    full = ["ht-resource", "run", "local-compute", "--cwd", code, "--cpus", "2", "--memory", "12000", "--note", note, "--",
            "env", *PASS, "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2", "MKL_NUM_THREADS=2", "bash", "-c", cmd]
    print(note)
    if not dry: subprocess.run(full, check=True)
GROUPS = [["mmlu_pro"], ["bbh"], OPENLLM_SMALL, HELM]
if variant == "ic":             # source-only inner CV for the best existing baseline (17_inner_cv.py); csv per (benchmark, protocol) in ROOT/ic
    for p in ["extrap", "interp_family", "bp_extrap"]:
        ns = "50,100" if p == "bp_extrap" else "25,50,100,200"
        for g in GROUPS:
            cmd = " ; ".join(f"python3 -I {code}/scripts/17_inner_cv.py {b} {p} {root}/ic/{b}_{p}.csv 3 50 {ns} > /dev/null" for b in g)
            submit(code, f"ic {'+'.join(g)} {p}", cmd)
    sys.exit(0)
if variant == "ir":             # arm R (Addendum A4): inner CV of the single-phase candidates (22_inner_cv_estimators.py) + family2 runs of the two arm-S candidates
    for p in ["extrap", "interp_family", "interp_family2"]:
        for g in GROUPS:
            if g in (["mmlu_pro"], ["bbh"]) and p != "extrap":       # largest benchmarks: one job per split (separate csv)
                for sp in range(4):
                    b = g[0]
                    submit(code, f"ir {b} {p} s{sp}", f"python3 -I {code}/scripts/22_inner_cv_estimators.py {b} {p} {root}/ir/{b}_{p}_s{sp}.csv 3 50 50,100 {sp} > /dev/null")
                continue
            cmd = " ; ".join(f"python3 -I {code}/scripts/22_inner_cv_estimators.py {b} {p} {root}/ir/{b}_{p}.csv 3 50 50,100 > /dev/null" for b in g)
            submit(code, f"ir {'+'.join(g)} {p}", cmd)
    p = "interp_family2"
    for g in GROUPS:
        if g in (["mmlu_pro"], ["bbh"]):                            # one job per n (the outputs are per cell, resumable)
            for n in (50, 100):
                b = g[0]
                submit(code, f"ir confirm_sel {b} n={n}", f"python3 -I {code}/scripts/18_run_select.py {b} {p} {root}/confirm_sel 48 {n} > /dev/null ; python3 -I {code}/scripts/21_run_sel_existing.py {b} {p} {root}/confirm_sel_existing 5 {n} > /dev/null")
            continue
        cmd = " ; ".join(f"python3 -I {code}/scripts/18_run_select.py {b} {p} {root}/confirm_sel 48 50,100 > /dev/null ; python3 -I {code}/scripts/21_run_sel_existing.py {b} {p} {root}/confirm_sel_existing 5 50,100 > /dev/null" for b in g)
        submit(code, f"ir confirm_sel {'+'.join(g)}", cmd)
    sys.exit(0)
if variant == "reg":            # tuned reg_random (outer cells, top-k and family) and inner CV of reg_random / aipw_published (23_reg_estimators.py)
    for p in ["extrap", "interp_family"]:
        for g in GROUPS:
            if g in (["mmlu_pro"], ["bbh"]) and p != "extrap":
                for sp in range(4):
                    b = g[0]
                    submit(code, f"reg outer {b} {p} s{sp}", f"python3 -I {code}/scripts/23_reg_estimators.py outer {b} {p} {root}/reg_outer/{b}_{p}_s{sp}.csv 200 50 {sp} > /dev/null")
                continue
            cmd = " ; ".join(f"python3 -I {code}/scripts/23_reg_estimators.py outer {b} {p} {root}/reg_outer/{b}_{p}.csv > /dev/null" for b in g)
            submit(code, f"reg outer {'+'.join(g)} {p}", cmd)
    for p, ns in [("extrap", "25,50,100,200"), ("interp_family", "25,50,100,200"), ("interp_family2", "50,100")]:
        for g in GROUPS:
            cmd = " ; ".join(f"python3 -I {code}/scripts/23_reg_estimators.py inner {b} {p} {root}/reg_inner/{b}_{p}.csv 50 {ns} > /dev/null" for b in g)
            submit(code, f"reg inner {'+'.join(g)} {p}", cmd)
    sys.exit(0)
if variant == "s3c":            # S3 vs effort-matched control, source resamples (20_run_s3_checks.py); the largest benchmarks one job per (split, n)
    for p, splits_ in [("extrap", [0]), ("interp_family", [0, 1, 2, 3])]:
        for b in ["mmlu_pro", "bbh"]:
            for sp in splits_:
                for n in (50, 100):
                    submit(code, f"s3c {b} {p} s{sp} n={n}", f"python3 -I {code}/scripts/20_run_s3_checks.py {b} {p} {root}/s3c 10 {n} {sp} > /dev/null")
        cmd = " ; ".join(f"python3 -I {code}/scripts/20_run_s3_checks.py {b} {p} {root}/s3c 10 50,100 > /dev/null" for b in OPENLLM_SMALL)
        submit(code, f"s3c openllm_small {p}", cmd)
        cmd = " ; ".join(f"python3 -I {code}/scripts/20_run_s3_checks.py {b} {p} {root}/s3c 10 50,100 > /dev/null" for b in HELM)
        submit(code, f"s3c helm {p}", cmd)
    sys.exit(0)
if variant == "sel_existing":   # anchor / metabench selections with the plug-in (21_run_sel_existing.py)
    for p in ["extrap", "interp_family"]:
        for g in GROUPS:
            cmd = " ; ".join(f"python3 -I {code}/scripts/21_run_sel_existing.py {b} {p} {root}/sel_existing 5 25,50,100,200 > /dev/null" for b in g)
            submit(code, f"sel_existing {'+'.join(g)} {p}", cmd)
    sys.exit(0)
if variant == "confirm":        # Addendum A3: fresh family splits (seeds 7100+), M configuration + baselines + inner CV, n in {50,100}
    p = "interp_family2"
    for g in GROUPS:
        for nm, tmpl in (("main", f"10_run.py {{b}} {p} {root}/confirm_main 200 50,100 auto 0.5 uniform"),
                         ("baselines", f"15_run_benchpred.py {{b}} {p} {root}/confirm_baselines 10 50,100"),
                         ("strat", f"16_run_strat.py {{b}} {p} {root}/confirm_strat 200 50,100"),
                         ("ic", f"17_inner_cv.py {{b}} {p} {root}/confirm_ic/{{b}}_{p}.csv 3 50 50,100")):
            cmd = " ; ".join(f"python3 -I {code}/scripts/" + tmpl.format(b=b) + " > /dev/null" for b in g)
            submit(code, f"confirm {nm} {'+'.join(g)}", cmd)
    sys.exit(0)
if variant == "baselines":      # benchpred selection+prediction baselines (anchor, gp-IRT, metabench), S=10 seeds
    for p, ns in [("extrap", "25,50,100,200"), ("interp_family", "25,50,100,200"), ("bp_extrap", "50,100")]:
        for g in [["mmlu_pro"], ["bbh"], OPENLLM_SMALL, HELM]:
            cmd = " ; ".join(f"python3 -I {code}/scripts/15_run_benchpred.py {b} {p} {root}/baselines 10 {ns} > /dev/null" for b in g)
            full = ["ht-resource", "run", "local-compute", "--cwd", code, "--cpus", "2", "--memory", "12000", "--note",
                    f"baselines {'+'.join(g)} {p}", "--", "env", *PASS, "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2", "MKL_NUM_THREADS=2", "bash", "-c", cmd]
            print("baselines", g, p, ns)
            if not dry: subprocess.run(full, check=True)
    sys.exit(0)
if variant == "strat":          # stratified-by-source-difficulty single-phase baselines (cheap: one job per protocol)
    for p in ["extrap", "interp_family", "bp_interp", "bp_extrap"]:
        ns = "50,100" if p == "bp_extrap" else "25,50,100,200"
        cmd = " ; ".join(f"python3 -I {code}/scripts/16_run_strat.py {b} {p} {root}/strat 200 {ns} > /dev/null" for b in ["mmlu_pro", "bbh"] + OPENLLM_SMALL + HELM)
        full = ["ht-resource", "run", "local-compute", "--cwd", code, "--cpus", "2", "--memory", "12000", "--note", f"strat all {p}", "--",
                "env", *PASS, "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2", "MKL_NUM_THREADS=2", "bash", "-c", cmd]
        print("strat", p, ns)
        if not dry: subprocess.run(full, check=True)
    sys.exit(0)
if variant == "sel":            # arm S (selection for the plug-in): cheap, one job per (benchmark group, protocol)
    for p in ["extrap", "interp_family", "bp_interp"]:
        for g in [["mmlu_pro"], ["bbh"], OPENLLM_SMALL, HELM]:
            cmd = " ; ".join(f"python3 -I {code}/scripts/18_run_select.py {b} {p} {root}/sel 48 25,50,100,200 > /dev/null" for b in g)
            full = ["ht-resource", "run", "local-compute", "--cwd", code, "--cpus", "2", "--memory", "12000", "--note",
                    f"sel {'+'.join(g)} {p}", "--", "env", *PASS, "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2", "MKL_NUM_THREADS=2", "bash", "-c", cmd]
            print("sel", g, p)
            if not dry: subprocess.run(full, check=True)
    sys.exit(0)
pred, n1f, s1, protos, ns, D = ARGS[variant]
groups = [["mmlu_pro"], ["bbh"], OPENLLM_SMALL, HELM]
jobs = []
for p in protos:
    for g in groups:
        if g in (["mmlu_pro"], ["bbh"]) and variant == "main":      # largest: one job per n
            jobs += [(g, p, n) for n in ns.split(",")]
        else:
            jobs.append((g, p, ns))
for g, p, nlist in jobs:
    cmd = " ; ".join(f"python3 -I {code}/scripts/10_run.py {b} {p} {root}/{variant} {D} {nlist} {pred} {n1f} {s1} > /dev/null" for b in g)
    full = ["ht-resource", "run", "local-compute", "--cwd", code, "--cpus", "2", "--memory", "12000", "--note",
            f"{variant} {'+'.join(g)} {p} n={nlist}", "--", "env", *PASS, "OMP_NUM_THREADS=2", "OPENBLAS_NUM_THREADS=2", "MKL_NUM_THREADS=2",
            "bash", "-c", cmd]
    print(" ".join(full[:9]), "...", f"{variant} {g} {p} {nlist}")
    if not dry:
        subprocess.run(full, check=True)
