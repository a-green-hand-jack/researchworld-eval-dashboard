"""Check of the recorded per-run seconds against a re-timing: the first instance of each protocol-F shap_default cell (all budgets x 20 repeats) was re-run
alone on one core (run/timing_campaign.sh, `gridprobe`; same seeds, so the same runs) and its seconds compared with the delivered chunk.
Writes results/compute_probe_check.csv (cell, recorded_s, retimed_s, ratio, n_stalls: calls > 10x the median of their budget and > 60 s).
usage: python3 run/compute_probe_check.py $SHAPREL_OUT PROBE_RUNS_DIR ../results"""
import glob, os, sys
import numpy as np, pandas as pd

out, probe, res = sys.argv[1:4]
rows = []
for f in sorted(glob.glob(os.path.join(probe, "*_shap_default_F_0-1.npz"))):
    b = os.path.basename(f)[:-len("_0-1.npz")]
    o = np.load(sorted(glob.glob(os.path.join(out, "runs", b + "_0-*.npz")))[0]); p = np.load(f)
    assert (p["grid"] == o["grid"]).all() and p["inst"][0] == o["inst"][0]
    s = o["secs"][0].astype(float); q = p["secs"][0].astype(float)
    med = np.median(s, axis=1, keepdims=True)
    rows.append(dict(cell=b.replace("_shap_default_F", ""), recorded_s=s.sum(), retimed_s=q.sum(), ratio=s.sum() / q.sum(),
                     n_stalls=int(((s > 10 * med) & (s > 60)).sum())))
d = pd.DataFrame(rows).round(2)
d.to_csv(os.path.join(res, "compute_probe_check.csv"), index=False)
print(d.to_string(index=False))
k = d.n_stalls == 0
print("without stalled cells: recorded", d[k].recorded_s.sum().round(1), "retimed", d[k].retimed_s.sum().round(1), "ratio", (d[k].recorded_s.sum() / d[k].retimed_s.sum()).round(3))
