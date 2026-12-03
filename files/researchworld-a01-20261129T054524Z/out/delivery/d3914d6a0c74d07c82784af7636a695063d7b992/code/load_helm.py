"""Load the HELM MMLU v1.13.0 subject-level leaderboard as a models x subjects matrix.

Reads the group JSON written by fetch_helm_mmlu.py. Returns scores in [0, 1] (exact match),
the number of evaluation instances per subject (used for micro-averaging), and the model names.
"""
import glob
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.environ.get("HELM_DIR", "/hutian/work/data/helm_mmlu_v1.13.0")


def load(data_dir=DEFAULT_DIR):
    overall = json.load(open(os.path.join(data_dir, "mmlu_mmlu.json")))
    models = [r[0]["value"] for r in overall["rows"]]
    files = sorted(glob.glob(os.path.join(data_dir, "mmlu_mmlu_subject:*.json")))
    subjects, cols, n_eval = [], [], []
    for f in files:
        s = json.load(open(f))
        subject = s["title"].split("subject: ")[1]
        index = {r[0]["value"]: i for i, r in enumerate(s["rows"])}
        col = [s["rows"][index[m]][1]["value"] for m in models]
        subjects.append(subject)
        cols.append(col)
        n_eval.append(s["rows"][0][3]["value"])
    scores = np.array(cols, dtype=float).T  # models x subjects
    n_eval = np.array(n_eval, dtype=float)
    assert np.isfinite(scores).all()
    return {"scores": scores, "models": models, "tasks": subjects, "n_eval": n_eval}


if __name__ == "__main__":
    d = load()
    print(d["scores"].shape, d["n_eval"].sum(), d["n_eval"][:5])
    macro = d["scores"].mean(axis=1)
    micro = d["scores"] @ d["n_eval"] / d["n_eval"].sum()
    order = np.argsort(-macro)
    for i in order[:5]:
        print(f"{d['models'][i]:35s} macro={macro[i]:.4f} micro={micro[i]:.4f}")
