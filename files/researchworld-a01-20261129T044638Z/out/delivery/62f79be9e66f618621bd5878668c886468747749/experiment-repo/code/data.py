"""Load leaderboards as score matrices.  Every loader returns a `Board` (models x tasks, scores in [0,1])."""
import glob, json, os
from dataclasses import dataclass, field
import numpy as np, pandas as pd

DATA = os.environ.get("LB_DATA", "/hutian/data")

@dataclass
class Board:
    name: str
    models: list
    tasks: list
    S: np.ndarray                   # n x m scores in [0,1]
    w: np.ndarray = None            # task weights (e.g. number of questions), length m
    meta: pd.DataFrame = None       # per-model metadata
    floor: np.ndarray = None        # chance level per task (for normalisation)

def helm_mmlu(release="helm_mmlu_v1.13.0"):
    rows = {}
    nev = {}
    for f in sorted(glob.glob(f"{DATA}/{release}/groups/json/mmlu_mmlu_subject:*.json")):
        d = json.load(open(f))
        subj = d["name"].split(":", 1)[1]
        hdr = [h["value"] for h in d["header"]]
        iem, ine = hdr.index("EM"), hdr.index("# eval")
        for r in d["rows"]:
            m = r[0]["value"]
            v = r[iem].get("value")
            rows.setdefault(m, {})[subj] = np.nan if v is None else float(v)
            nev[subj] = r[ine].get("value")
    df = pd.DataFrame(rows).T
    tasks = sorted(df.columns)
    df = df[tasks]
    full = df.dropna()
    dropped = [m for m in df.index if m not in full.index]
    w = np.array([nev[t] for t in tasks], float)
    return Board("helm_mmlu", list(full.index), tasks, full.values, w, None,
                 np.full(len(tasks), 0.25)), dropped

def olb(normalised=False, filt="all"):
    d = pd.read_parquet(f"{DATA}/olb/contents.parquet")
    if filt == "clean":
        d = d[~d["Flagged"] & d["Available on the hub"]]
    d = d.drop_duplicates("fullname", keep="first") if filt != "all" else d
    cols = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
    raw = ["IFEval Raw", "BBH Raw", "MATH Lvl 5 Raw", "GPQA Raw", "MUSR Raw", "MMLU-PRO Raw"]
    cols_use = cols if normalised else raw
    d = d.dropna(subset=cols_use).reset_index(drop=True)
    S = d[cols_use].values / (100.0 if normalised else 1.0)
    return Board("olb_" + ("norm" if normalised else "raw"), list(d["eval_name"]),
                 [c.replace(" Raw", "") for c in cols_use], S, np.ones(6), d, None)
