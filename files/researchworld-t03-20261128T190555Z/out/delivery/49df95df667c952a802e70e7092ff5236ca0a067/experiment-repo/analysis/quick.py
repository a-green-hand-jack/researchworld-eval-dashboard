import sys, glob, os
import numpy as np
from cellstats import *
root = sys.argv[1]
for cell in sorted(glob.glob(f"{root}/*")):
    if not os.path.exists(f"{cell}/ref.npz"): continue
    meta, ref, runs = load_cell(cell)
    print(os.path.basename(cell), "d", meta["d"], "auc %.3f" % meta["auc"], "ref", set(ref["kind"]))
    for (arm, m), z in sorted(runs.items(), key=lambda t: (t[0][0], t[0][1] or 0)):
        st = inst_stats(z["phi"].astype(float), ref["phi"])
        print(f"  {arm:8s} m={m!s:5s} evals/B={z['evals'].mean()/meta['nb']:6.0f} s={z['secs'].mean():.3f} "
              f"exact1={st['exact1'].mean():.3f} exact3={st['exact3'].mean():.3f} rec3={st['rec3'].mean():.3f} rec5={st['rec5'].mean():.3f} "
              f"agree3={st['agree3'].mean():.3f} nog3={np.nanmean(st['nog3']):.3f} rl2={st['rl2'].mean():.3f}")
