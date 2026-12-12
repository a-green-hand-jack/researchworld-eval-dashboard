"""Build the MTEB model x task score matrix from a checkout of embeddings-benchmark/results.

usage: extract_mteb.py RESULTS_DIR OUT_CSV
Rules (fixed before any modelling):
 * model = directory name under results/ ('org__name' -> 'org/name');
 * revision = the revision directory holding the most task files (ties: lexicographic last);
 * task score = mean of `main_score` over all hf_subsets of the first available split in
   test > validation > dev > train, times 100;
 * model_meta.json and non-task files are skipped.
"""
import json, os, sys, csv
root, out = sys.argv[1], sys.argv[2]
PREF = ["test", "validation", "dev", "train"]
rows = []
for model in sorted(os.listdir(root)):
    mdir = os.path.join(root, model)
    if not os.path.isdir(mdir):
        continue
    revs = [r for r in os.listdir(mdir) if os.path.isdir(os.path.join(mdir, r))]
    if not revs:
        continue
    cnt = {r: len([f for f in os.listdir(os.path.join(mdir, r)) if f.endswith(".json") and f != "model_meta.json"]) for r in revs}
    rev = sorted(revs, key=lambda r: (cnt[r], r))[-1]
    rdir = os.path.join(mdir, rev)
    for f in sorted(os.listdir(rdir)):
        if not f.endswith(".json") or f == "model_meta.json":
            continue
        try:
            d = json.load(open(os.path.join(rdir, f)))
            sc = d["scores"]
            split = next((s for s in PREF if s in sc), None)
            if split is None:
                continue
            vals = [e["main_score"] for e in sc[split] if "main_score" in e and e["main_score"] is not None]
            if not vals:
                continue
            rows.append((model.replace("__", "/"), rev, d.get("task_name", f[:-5]), split, len(vals), 100.0 * sum(vals) / len(vals)))
        except Exception as e:
            print("skip", model, f, repr(e)[:80], file=sys.stderr)
with open(out, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["model", "revision", "task", "split", "n_subsets", "score"])
    w.writerows(rows)
print(len(rows), "rows")
