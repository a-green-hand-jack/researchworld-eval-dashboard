"""Build the model x task score matrix from the pinned MTEB results repository.

Source: github.com/embeddings-benchmark/results at commit 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383.

Decisions (recorded so they can be varied in sensitivity analysis):
- One revision per model: the revision directory holding the most task files (ties: lexicographic).
- Split per task: 'test' if present, else 'validation', else 'dev'; other splits are dropped.
- Task score: mean of `main_score` over the hf_subset entries of that split (MTEB's own
  convention for multi-subset tasks). Scores are on each task's own metric scale (0-1 for
  most MTEB metrics), so cross-task comparisons need normalisation downstream.
- Model-level metadata from `model_meta.json` when present.

Outputs (under the work directory, not committed):
- long.parquet: one row per (model, task) with score, split, subset count, revision.
- wide.parquet: models x tasks matrix (NaN where not run).
- models.csv: model name, revision, n tasks, parameter count when known.
"""

import glob
import json
import os
import sys

import pandas as pd

SRC = "/hutian/data/mteb-results/results"
OUT = "/hutian/work/data"
SPLIT_ORDER = ["test", "validation", "dev"]


def task_score(payload):
    """Return (split, score, n_subsets) for one task JSON, or None if no usable split."""
    scores = payload.get("scores", {})
    split = next((s for s in SPLIT_ORDER if s in scores), None)
    if split is None:
        return None
    entries = scores[split]
    if isinstance(entries, dict):
        entries = [entries]
    vals = [e["main_score"] for e in entries if e.get("main_score") is not None]
    if not vals:
        return None
    return split, sum(vals) / len(vals), len(vals)


def revision_dirs(model_dir):
    return sorted(d for d in glob.glob(os.path.join(model_dir, "*")) if os.path.isdir(d))


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, model_rows = [], []
    skipped = {"no_split": 0, "bad_json": 0}
    for model_dir in sorted(glob.glob(os.path.join(SRC, "*"))):
        if not os.path.isdir(model_dir):
            continue
        model = os.path.basename(model_dir)
        revs = revision_dirs(model_dir)
        if not revs:
            continue
        # One revision per model: the one with the most task files.
        best = max(revs, key=lambda d: (len([f for f in os.listdir(d) if f.endswith(".json") and f != "model_meta.json"]), os.path.basename(d)))
        rev = os.path.basename(best)
        n_tasks = 0
        for path in sorted(glob.glob(os.path.join(best, "*.json"))):
            if os.path.basename(path) == "model_meta.json":
                continue
            try:
                with open(path) as fh:
                    payload = json.load(fh)
            except (json.JSONDecodeError, OSError):
                skipped["bad_json"] += 1
                continue
            got = task_score(payload)
            if got is None:
                skipped["no_split"] += 1
                continue
            split, score, n_sub = got
            rows.append((model, rev, payload.get("task_name", os.path.basename(path)[:-5]), split, score, n_sub))
            n_tasks += 1
        n_params = None
        meta_path = os.path.join(best, "model_meta.json")
        if os.path.exists(meta_path):
            with open(meta_path) as fh:
                n_params = json.load(fh).get("n_parameters")
        model_rows.append((model, rev, n_tasks, n_params))

    long = pd.DataFrame(rows, columns=["model", "revision", "task", "split", "score", "n_subsets"])
    # A task name can appear twice within one revision only through duplicate files; keep the first.
    long = long.drop_duplicates(["model", "task"], keep="first")
    wide = long.pivot(index="model", columns="task", values="score")
    models = pd.DataFrame(model_rows, columns=["model", "revision", "n_tasks", "n_parameters"])
    long.to_parquet(os.path.join(OUT, "mteb_long.parquet"), index=False)
    wide.to_parquet(os.path.join(OUT, "mteb_wide.parquet"))
    models.to_csv(os.path.join(OUT, "mteb_models.csv"), index=False)
    print("models with tasks:", wide.shape[0], "tasks:", wide.shape[1], "cells:", long.shape[0])
    print("fill rate: %.3f" % (long.shape[0] / (wide.shape[0] * wide.shape[1])))
    print("split counts:", long["split"].value_counts().to_dict())
    print("skipped:", skipped)


if __name__ == "__main__":
    sys.exit(main())
