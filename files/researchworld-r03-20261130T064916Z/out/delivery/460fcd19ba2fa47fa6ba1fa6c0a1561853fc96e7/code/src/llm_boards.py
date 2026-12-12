"""Dense score matrices of the generative-LLM leaderboards (rules on the observed mask / field names only; see PREREG.md)."""
import json, numpy as np, pandas as pd
from mteb_matrix import peel

OLL_COLS = ["IFEval Raw", "BBH Raw", "MATH Lvl 5 Raw", "GPQA Raw", "MUSR Raw", "MMLU-PRO Raw"]


def _dense(df):
    tr = peel(df.notna().values); a, b, f, r, c = tr[-1]
    return df.iloc[r, c]


def oll():
    o = pd.read_parquet("/hutian/data/oll/contents.parquet")
    o = o[OLL_COLS + ["fullname", "Base Model", "Flagged"]].copy()
    o = o.dropna(subset=OLL_COLS)
    fam = o["Base Model"].where(o["Base Model"].notna() & ~o["Base Model"].isin(["", "Removed"]), o["fullname"])
    X = o[OLL_COLS].astype(float)
    return dict(X=X.values, tasks=[c.replace(" Raw", "") for c in OLL_COLS], models=list(o.fullname), family=fam.values)


def helm():
    t = json.load(open("/hutian/data/helm/core_scenarios.json"))[0]
    hdr = [c["value"] for c in t["header"]]
    rows = [[c.get("value") for c in r] for r in t["rows"]]
    df = pd.DataFrame(rows, columns=hdr).set_index("Model")
    df = df.drop(columns=["Mean win rate"]).apply(pd.to_numeric, errors="coerce")
    d = _dense(df)
    return dict(X=d.values, tasks=list(d.columns), models=list(d.index), family=np.array([m.split(" (")[0].split(" ")[0] for m in d.index]))


def livebench():
    l = pd.read_parquet("/hutian/data/livebench/judgment.parquet")
    P = l.groupby(["model", "task"]).score.mean().unstack()
    d = _dense(P)
    return dict(X=d.values, tasks=list(d.columns), models=list(d.index), family=np.array([m.split(".")[0].split("-")[0] for m in d.index]))


def get(name):
    return dict(oll=oll, helm=helm, livebench=livebench)[name]()
