"""Load the Open LLM Leaderboard `contents` table as a models x benchmarks matrix (m = 6).

Scores are the leaderboard's normalised benchmark scores in [0, 100] (chance level mapped to 0); the
official aggregate `Average` is their unweighted mean, checked exactly on load. Rows are the board's
entries: a model can appear more than once (different precision or submission), and each row is kept as
its own entry, as the board ranks them. `slice="main"` drops merged, flagged and not-on-hub entries,
the main slice of the study; `slice="all"` keeps every row.
"""
import os

import numpy as np
import pandas as pd

DEFAULT_PATH = os.environ.get("OLLB_PARQUET", "/hutian/work/data/contents_train.parquet")
BENCHMARKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]


def load(path=DEFAULT_PATH, slice="main"):
    df = pd.read_parquet(path)
    assert np.allclose(df[BENCHMARKS].mean(axis=1), df["Average ⬆️"], atol=1e-6)
    if slice == "main":
        keep = (~df["Merged"]) & (~df["Flagged"]) & df["Available on the hub"]
        df = df[keep]
    elif slice != "all":
        raise ValueError(slice)
    df = df.reset_index(drop=True)
    meta = df[["fullname", "Average ⬆️", "Submission Date", "Precision", "#Params (B)", "Type"]].rename(
        columns={"Average ⬆️": "average"})
    return {"scores": df[BENCHMARKS].to_numpy(dtype=float), "tasks": BENCHMARKS,
            "models": df["fullname"].tolist(), "meta": meta, "top": 100.0}


if __name__ == "__main__":
    d = load()
    print(d["scores"].shape, "tasks:", d["tasks"])
    order = np.argsort(-d["scores"].mean(axis=1))
    for i in order[:5]:
        print(f"{d['models'][i]:60s} mean={d['scores'][i].mean():.3f}")
