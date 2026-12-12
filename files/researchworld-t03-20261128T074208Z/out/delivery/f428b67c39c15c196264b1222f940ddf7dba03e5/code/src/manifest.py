"""results/raw/*.json -> results/tables/cells_manifest.csv: one row per completed cell (settings, reference, accuracy, wall time). Usage: python src/manifest.py"""
import os, glob, json
import pandas as pd
R = os.path.join(os.path.dirname(__file__), "..", "results")
rows = []
for f in sorted(glob.glob(os.path.join(R, "raw", "*.json"))):
    j = json.load(open(f)); a = j["args"]
    rows.append(dict(cell=j["cell"], tag=a["tag"], dataset=a["dataset"], model=a["model"], mseed=a["mseed"], n_inst=a["n"], R=a["R"], explainers=a["explainers"],
                     budgets=" ".join(map(str, j["budgets"])), ref=j["ref"], test_acc=round(j["acc"], 4), wall_s=round(j["wall_s"]), procs=j["procs"],
                     cpu_s_upper=round(j["wall_s"] * j["procs"])))
d = pd.DataFrame(rows); d.to_csv(os.path.join(R, "tables", "cells_manifest.csv"), index=False); print(d.to_string()); print("total cpu_s_upper", d.cpu_s_upper.sum())
