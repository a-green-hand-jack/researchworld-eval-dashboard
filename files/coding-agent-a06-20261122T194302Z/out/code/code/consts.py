"""results/tables/consts.json: compute/time constants and synthetic-world correlations."""
import re, json, sys, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from simlib import SynthWorld
C = {}
last = [l for l in open("/work/logs_1p5b.txt") if "chunk" in l and "done" in l]
# the 1.5B log counts the whole run (job was stopped after chunk 1975); elapsed seconds of the last chunk
C["llm_hours_15"] = float(re.search(r"elapsed (\d+)s", [l for l in last if "chunk 1975" in l][0]).group(1)) / 3600
last5 = [l for l in open("/work/logs_0p5b.txt") if "chunk 1975" in l]
C["llm_hours_05"] = float(re.search(r"elapsed (\d+)s", last5[0]).group(1)) / 3600
C["sim_hours"] = float(pd.read_csv("/work/results/tables/compute.csv").hours.sum())
rng = np.random.default_rng(0)
for se in (0.3, 1.0):
    A = SynthWorld(se=se, tau=0.1, seed=11).draw(5000, rng)[:, :30]; Cc = np.corrcoef(A.T); C[f"synth_corr_se{se}"] = float((Cc.sum() - 30) / (30 * 29))
t2 = open("/work/results/logs/test_cond2.txt").read(); mm = re.search(r"cond cover ([0-9.]+).*hybrid cover ([0-9.]+)", t2)
C["gauss_cond_cover_pct"] = 100 * float(mm.group(1)); C["gauss_hyb_cover_pct"] = 100 * float(mm.group(2))
json.dump(C, open("/work/results/tables/consts.json", "w"), indent=1); print(C)
