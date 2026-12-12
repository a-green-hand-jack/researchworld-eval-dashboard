"""BigCodeBench board (experiment-repo#11, finding 2): model x task-group pass rates from the per-task pass/fail matrices of the BigCodeBench leaderboard.
Sources (all HF, pinned): bigcode/bigcodebench-perf (per-task 0/1 pass matrices 'complete' and 'instruct', 153 / 126 models x 1140 tasks), bigcode/bigcodebench-results
(model, release date), bigcode/bigcodebench @b74c0d0bf70d (task -> libraries).  The 1140 tasks are split into disjoint groups: each task goes to its rarest library
(ties: alphabetical); libraries that are the rarest library of >= 20 tasks are a group, the remaining tasks form one group per library domain (groups of < 15 tasks join other:General) (analysis/lib2domain.json of
github.com/bigcode-project/bigcodebench @09dd993f46c3) of that library.  Each column is the pass rate of a model on the tasks of a group.
python3 -I src/build_bcb.py <perf dir> <results parquet> <dataset parquet> <lib2domain.json> [out dir=data_proc]"""
import ast, collections, json, sys
import pandas as pd

perf, res, ds, l2d, out = sys.argv[1:6] if len(sys.argv) > 5 else (*sys.argv[1:5], "data_proc")
d = pd.read_parquet(ds); libs = {t: ast.literal_eval(x) for t, x in zip(d.task_id, d.libs)}
l2d = json.load(open(l2d))
cnt = collections.Counter(l for x in libs.values() for l in x)
prim = {t: min(x, key=lambda l: (cnt[l], l)) for t, x in libs.items()}
size = collections.Counter(prim.values())
grp = {t: (p if size[p] >= 20 else "other:" + l2d.get(p, "General")) for t, p in prim.items()}
small = {g for g, n in collections.Counter(grp.values()).items() if n < 15}       # a group of < 15 tasks is merged into other:General
grp = {t: ("other:General" if g in small else g) for t, g in grp.items()}
print(collections.Counter(grp.values()).most_common())
for v in ("complete", "instruct"):
    P = pd.read_parquet(f"{perf}/{v}.parquet").set_index("Model")
    X = pd.DataFrame({g: P[[t for t in P.columns if grp.get(t) == g]].mean(axis=1) for g in sorted(set(grp.values()))})
    X.to_csv(f"{out}/bcb_{v}_scores.csv"); print(v, X.shape, X.isna().sum().sum())
pd.read_parquet(res).to_csv(f"{out}/bcb_models.csv", index=False)
json.dump({g: sorted(t for t in grp if grp[t] == g) for g in sorted(set(grp.values()))}, open(f"{out}/bcb_groups.json", "w"))
