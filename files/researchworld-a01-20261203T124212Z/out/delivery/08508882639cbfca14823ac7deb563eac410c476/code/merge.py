"""Join the incremental per-rule parts of run_main.py into results/main_<ds>_<cap>.csv and frontier_<ds>_<cap>.csv and
write results/summary/coverage.csv (targets solved / unsolved per dataset, ceiling and rule).  Usage: python merge.py RESULTS_DIR"""
import sys, os, glob, re
import pandas as pd

R = sys.argv[1]
groups = {}
for f in sorted(glob.glob(os.path.join(R, "parts", "main_*.csv"))):
    ds, cap, rule = re.match(r"main_([a-z]+)_([a-z0-9]+)_([a-z]+)\.csv", os.path.basename(f)).groups()
    groups.setdefault((ds, cap), []).append(f)
cov = []
for (ds, cap), fs in groups.items():
    m = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    fr = pd.concat([pd.read_csv(f.replace("main_", "frontier_")) for f in fs if os.path.exists(f.replace("main_", "frontier_"))], ignore_index=True)
    m.to_csv(os.path.join(R, f"main_{ds}_{cap}.csv"), index=False)
    fr.to_csv(os.path.join(R, f"frontier_{ds}_{cap}.csv"), index=False)
    for rule, g in m.groupby("rule"):
        cov.append(dict(dataset=ds, cap=cap, rule=rule, targets=len(g), feasible=int(g.feasible.sum()),
                        unsolved=int(g.unsolved.sum()), max_init_rank=int(g.init_rank.max())))
os.makedirs(os.path.join(R, "summary"), exist_ok=True)
pd.DataFrame(cov).to_csv(os.path.join(R, "summary", "coverage.csv"), index=False)
print(pd.DataFrame(cov).to_string())
