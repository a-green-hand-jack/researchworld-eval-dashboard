"""Release date of each MTEB model for the temporal split: `release_date` in its model_meta.json.

Read from the pinned MTEB results checkout, for the revision the matrix uses. Models without a release date
are reported and left out of the temporal split (not guessed from the git history, which records when the
results were added in bulk). Output: one row per model.
"""

import json
import os

import pandas as pd

SRC = "/hutian/data/mteb-results/results"
MODELS = "/hutian/work/data/mteb_models.csv"
OUT = "/hutian/work/data/mteb_model_dates.csv"


def release_date(model, revision):
    path = os.path.join(SRC, model, revision, "model_meta.json")
    if not os.path.exists(path):
        return ""
    with open(path) as f:
        return json.load(f).get("release_date") or ""


if __name__ == "__main__":
    models = pd.read_csv(MODELS)
    dates = pd.DataFrame({"model": models["model"],
                          "release_date": [release_date(m, r) for m, r in zip(models["model"], models["revision"])]})
    dates.to_csv(OUT, index=False)
    print("models", len(dates), "without a release date", (dates.release_date == "").sum())
