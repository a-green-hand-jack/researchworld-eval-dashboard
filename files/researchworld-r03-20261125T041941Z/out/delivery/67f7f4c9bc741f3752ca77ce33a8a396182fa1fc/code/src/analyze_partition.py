"""Fixed-target contrasts (experiment-repo#11, finding 1): design vs random / greedy regression on a COMMON target set.
Inputs: results/raw/<board>__<split>__z_part<s>.records.parquet (run_experiment.py --partition 1 --part_seed s; src/partjob.sh): in every fold the benchmarks are split at random
into candidates (half) and targets (the other half); every selector chooses only among the candidates and every selector is scored on the SAME targets; the design (Aout) is then the
greedy A-optimal choice for those targets, greedy_reg the greedy regression choice for them, random a uniformly random candidate set (n_random draws, averaged per row).
For each (board, split, imputer, k): skill = 1 - SSE/SSE0 pooled over the test rows, the contrast = difference of skills, averaged over the part_seeds (the same family-cluster
bootstrap resamples, B = 2000, for every method and every seed, so the contrast is paired; the CI is that of the seed-averaged contrast), per-seed min / max of the contrast.
For comparison the contrast of the headline run (own targets: each selector is scored on the benchmarks it leaves unrevealed) on the same board, split, imputer and k is added
(columns own_*).  The practitioner set is not part of this table (it may not lie in the candidate half; its fixed-target contrast is in commoncells.csv).
Output results/tables/partition.csv.     python3 src/analyze_partition.py [--B 2000]
"""
import argparse, glob, os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, Boot

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); ap.add_argument("--imps", default="fa,ens,mean"); a = ap.parse_args()
RAW = "results/raw"; IMPS = a.imps.split(",")
RIV = ["random", "greedy_reg", "kmedoids", "D"]
runs = {}
for p in sorted(glob.glob(f"{RAW}/*__z_part*.records.parquet")):
    m = re.match(r".*/(.+)__(lofo|temporal)__z_part(\d+)\.records\.parquet", p)
    if m and os.path.exists(p.replace('.records.parquet', '.meta.json')):     # meta.json is written when the run is complete
        runs.setdefault((m.group(1), m.group(2)), []).append((int(m.group(3)), p))
rows = []
for (board, split), lst in sorted(runs.items()):
    bts = {}
    for s, p in lst:
        g = load(p)
        bts[s] = Boot(g, a.B, seed=1)
    ref = next(iter(bts.values()))
    bts = {s: b for s, b in bts.items() if len(b.fams) == len(ref.fams) and (b.fams == ref.fams).all()}
    own = None
    op = f"{RAW}/{board}__{split}__z.records.parquet"
    if os.path.exists(op):
        own = Boot(load(op), a.B, seed=1)
    ks = sorted(set.intersection(*[set(b.tab.index.get_level_values("k")) for b in bts.values()]))
    for imp in IMPS:
        for k in ks:
            for x in RIV:
                ds, sA, sX, ok = [], [], [], True
                for s, b in bts.items():
                    A, X = b.skill(("Aout", imp, k)), b.skill(("random" if x == "random" else x, imp, k))
                    if A is None or X is None:
                        ok = False; break
                    ds.append(A[1] - X[1]); sA.append(A[0]); sX.append(X[0])
                if not ok or not ds:
                    continue
                pt = float(np.mean([a_ - x_ for a_, x_ in zip(sA, sX)]))
                bs = np.mean(ds, axis=0)
                per = [a_ - x_ for a_, x_ in zip(sA, sX)]
                r = dict(board=board, split=split, imp=imp, k=k, rival=x, n_seeds=len(ds), n_fam=ref.F, skill_A=float(np.mean(sA)), skill_X=float(np.mean(sX)),
                         d=pt, d_lo=float(np.percentile(bs, 2.5)), d_hi=float(np.percentile(bs, 97.5)), d_seed_min=min(per), d_seed_max=max(per))
                if own is not None and x in ("random", "greedy_reg"):
                    dd = own.diff(("Aout", imp, k), (x, imp, k))
                    if dd is not None:
                        r.update(own_d=float(dd[0]), own_lo=float(np.percentile(dd[1], 2.5)), own_hi=float(np.percentile(dd[1], 97.5)))
                rows.append(r)
    print(board, split, "seeds", sorted(bts), flush=True)
T = pd.DataFrame(rows)
T.to_csv("results/tables/partition.csv", index=False)
pd.set_option("display.width", 220)
print(T[(T.rival.isin(["random", "greedy_reg"])) & (T.imp.isin(["fa", "ens"]))].round(3).to_string())
