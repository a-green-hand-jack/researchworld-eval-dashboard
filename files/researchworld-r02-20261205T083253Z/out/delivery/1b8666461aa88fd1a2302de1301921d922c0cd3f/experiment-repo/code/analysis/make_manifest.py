"""results/MANIFEST.json (one entry per file: producing script, code commit, configuration, seeds, replicates, test points, sha256, rows) and results/MANIFEST.md (grouped, readable).
code_commit = last commit that touched the producing script or src/cpc (the code the result was computed with)."""
import os, re, json, glob, hashlib, subprocess
import pandas as pd
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
_deps_cache = {}
def _cpc_deps(path):
    """the script and the cpc modules it imports, transitively (so that a later edit of an unrelated module does not change the code commit of a result)"""
    seen, todo = set(), [path]
    while todo:
        p = todo.pop()
        if p in seen or not os.path.exists(p): continue
        seen.add(p); txt = open(p).read()
        for m in re.findall(r"from cpc\.(\w+) import|from \.(\w+) import|from \. import (\w+)|import cpc\.(\w+)|^\s*from (\w+) import", txt, flags=re.M):
            for n in m:
                if n and os.path.exists(f"code/src/cpc/{n}.py"): todo.append(f"code/src/cpc/{n}.py")
    return sorted(seen)
def code_commit(script):
    """newest commit that added or modified the script or a cpc module it uses, following renames file by file; '+edited' if the working copy differs from it"""
    best = (0, "")
    for p in _cpc_deps(script):
        r = git("log", "--follow", "-1", "--format=%ct %h", "--diff-filter=AM", "--", p)
        if r and int(r.split()[0]) > best[0]: best = (int(r.split()[0]), r.split()[1])
    dirty = any(git("status", "--porcelain", "--", p) for p in _cpc_deps(script))
    return (best[1] + ("+edited" if dirty else "")) if best[1] else "uncommitted"
RULES = [  # (regex on path, script, producer note)
    (r"results/synth/.*_(cov|slice|gap)\.parquet", "code/experiments/run_synth.py", "per replicate x method (x scheme x slice)"),
    (r"results/synth/.*_cfg\.json", "code/experiments/run_synth.py", "cell configuration"),
    (r"results/synth_eps/.*_(cov|slice|gap)\.parquet", "code/experiments/run_synth.py", "zero-replacement sensitivity: same cell and seeds, other eps"),
    (r"results/synth_eps/.*_cfg\.json", "code/experiments/run_synth.py", "cell configuration with eps"),
    (r"results/size/.*\.parquet", "code/experiments/run_size.py", "per replicate x test point x method: region sizes under three measures"),
    (r"results/size/.*_cfg\.json", "code/experiments/run_size.py", "size-run configuration"),
    (r"results/real/.*_(chat|splits)\.(npz|parquet)", "code/experiments/run_real.py", "real-data split runs (fixed predictor, repeated fit/cal/test splits)"),
    (r"results/real/.*_cfg\.json", "code/experiments/run_real.py", "real-data run configuration"),
    (r"results/real_(gap|slices)_.*\.csv", "code/analysis/real_summary.py", "bootstrap over items, three-way outcome"),
    (r"results/bridge/.*", "code/experiments/run_bridge.py", "C5 CIFAR-10 LAC/APS/RAPS bridge"),
    (r"results/summary_(cov|slice|gap)\.csv", "code/analysis/synth_summary.py", "synthetic summaries over replicates"),
    (r"results/summary_size.*\.csv", "code/analysis/c2_summary.py", "size summaries over replicates"),
    (r"results/claims/.*", "code/analysis/make_claim_tables.py", "one table per claim, with configuration columns"),
    (r"results/fig1/.*", "code/experiments/fig1_regions.py", "Fig. 1 regions (D=3)"),
    (r"results/c3_ci_study\.csv", "code/experiments/c3_ci_study.py", "CI study with known truth"),
    (r"results/c5_p5_check\.json", "code/experiments/c5_p5_check.py", "P5 exact check"),
    (r"results/check_p2_d2\.json", "code/experiments/check_p2_d2.py", "P2 exact (D=2) vs Monte Carlo"),
    (r"results/eps_.*", "code/analysis/eps_summary.py", "zero-replacement sensitivity summaries"),
    (r"results/size_real/.*\.parquet", "code/experiments/run_real_size.py", "real data: per split x item x method region sizes under three measures"),
    (r"results/size_real/.*_cfg\.json", "code/experiments/run_real_size.py", "real-data size-run configuration"),
    (r"results/boundary_reach\.csv", "code/analysis/boundary_reach.py", "C2 mechanism: share of regions that reach the simplex boundary"),
    (r"results/volume_validation\.csv", "code/experiments/validate_volume.py", "importance-sampling volumes vs grid / naive Monte Carlo / large-N"),
    (r"results/predictors/(logits_ep\d+\.npy|y_test\.npy|log\.json)", "code/predictors/train_cifar10.py", "CIFAR-10 CNN logits on the 10,000 test images (trained on the 50,000 train images)"),
    (r"results/predictors/.*\.npz", "code/predictors/nli_predict.py", "NLI model softmax outputs on ChaosNLI items"),
]
out = []
for f in sorted(glob.glob("results/**/*", recursive=True)):
    if os.path.isdir(f) or f.startswith("results/MANIFEST"): continue
    if os.environ.get("MANIFEST_SKIP") and re.search(os.environ["MANIFEST_SKIP"], f): continue   # interim deliveries: leave out results still being recomputed
    rule = next((r for r in RULES if re.fullmatch(r[0], f)), None)
    e = dict(file=f, bytes=os.path.getsize(f), sha256=hashlib.sha256(open(f, "rb").read()).hexdigest()[:16],
             script=rule[1] if rule else "?", what=rule[2] if rule else "?", code_commit=code_commit(rule[1]) if rule else "?")
    base = re.sub(r"_(cov|slice|gap|cfg)\.(parquet|json)$", "", f) if "synth" in f else None
    cfgf = (base + "_cfg.json") if base else (f.replace(".parquet", "_cfg.json") if f.endswith(".parquet") else None)
    if cfgf and os.path.exists(cfgf):
        j = json.load(open(cfgf)); e["config"] = j
        if "cfg" in j: e["seed"] = f"SeedSequence([cell_seed={j['cfg']['cell_seed']}, rep]) for rep in {j.get('rep0', 0)}..{j.get('rep0', 0) + j['reps'] - 1}; slice-null permutations SeedSequence([cell_seed, rep, 99])"
        if "cfg" in j: e["replicates"] = j["reps"]; e["test_points_per_replicate"] = j["cfg"]["n_test"]
        elif "seed" in j: e["seed"] = j["seed"]; e["replicates"] = j.get("R")
    if f.endswith((".parquet", ".csv")):
        try: e["rows"] = len(pd.read_parquet(f) if f.endswith(".parquet") else pd.read_csv(f))
        except Exception: pass
    out.append(e)
json.dump(out, open("results/MANIFEST.json", "w"), indent=1)
groups = {}
for e in out: groups.setdefault((os.path.dirname(e["file"]), e["script"], e["what"]), []).append(e)
with open("results/MANIFEST.md", "w") as fh:
    fh.write("# Manifest of `results/`\nGenerated by `code/analysis/make_manifest.py`; per-file entries (sha256, bytes, rows, configuration, seed, code commit) are in `MANIFEST.json`.\n\n| directory | files | producing script | what | code commit |\n|---|---|---|---|---|\n")
    for (d, s, w), L in groups.items(): fh.write(f"| `{d}/` | {len(L)} | `{s}` | {w} | {', '.join(sorted({x['code_commit'] for x in L}))} |\n")
print(len(out), "files;", sum(e["script"] == "?" for e in out), "unmapped")
