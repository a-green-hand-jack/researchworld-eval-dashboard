"""Evaluation cost of each (model, task) cell of the dense block, from the pinned MTEB results (seconds).

Same revision rule and task-name key as build_mteb_matrix.py. The cost is the top-level `evaluation_time` of the
task's result file. It is measured on the machine that ran the model, so it mixes hardware with task size; the
analysis uses the per-task median over the block's models as the cost of a benchmark (cost_per_task.csv).

Output: /hutian/work/data/mteb_cost_block.parquet (models x tasks of the block, NaN where not run) and
cost_per_task.csv (task, median seconds, number of models).
"""

import glob
import json
import os
import sys

import pandas as pd

sys.path.insert(0, "/hutian/repo/src")
from common import load_block  # noqa: E402

SRC = "/hutian/data/mteb-results/results"
OUT = "/hutian/work/data"


def revision_for(model_dir):
    revs = sorted(d for d in glob.glob(os.path.join(model_dir, "*")) if os.path.isdir(d))
    if not revs:
        return None
    return max(revs, key=lambda d: (len([f for f in os.listdir(d) if f.endswith(".json") and f != "model_meta.json"]),
                                    os.path.basename(d)))


def main():
    block, _ = load_block(min_models=100)
    rows = {}
    for model in block.index:
        rev = revision_for(os.path.join(SRC, model))
        vals = {}
        for path in glob.glob(os.path.join(rev, "*.json")):
            if os.path.basename(path) == "model_meta.json":
                continue
            try:
                with open(path) as fh:
                    payload = json.load(fh)
            except (json.JSONDecodeError, OSError):
                continue
            task = payload.get("task_name", os.path.basename(path)[:-5])
            t = payload.get("evaluation_time")
            if task in block.columns and t is not None and task not in vals:
                vals[task] = float(t)
        rows[model] = vals
    cost = pd.DataFrame.from_dict(rows, orient="index").reindex(index=block.index, columns=block.columns)
    cost.to_parquet(os.path.join(OUT, "mteb_cost_block.parquet"))
    per_task = pd.DataFrame({"task": cost.columns, "median_seconds": cost.median(axis=0).values,
                             "n_models": cost.notna().sum(axis=0).values})
    per_task.to_csv(os.path.join(OUT, "cost_per_task.csv"), index=False)
    print("cells with cost:", int(cost.notna().sum().sum()), "of", cost.size)
    print(per_task.describe().round(2).to_string())


if __name__ == "__main__":
    sys.exit(main())
