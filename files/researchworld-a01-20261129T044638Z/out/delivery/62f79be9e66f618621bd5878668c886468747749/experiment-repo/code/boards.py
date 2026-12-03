"""Boards used in the experiments: matrix, official rule, targets, incumbent sets."""
import numpy as np, pandas as pd
import data, invest as iv

def helm():
    b, _ = data.helm_mmlu()
    S = b.S; official = S.mean(1)                    # HELM's overall MMLU score = unweighted mean of the 57 subjects
    return dict(name="helm_mmlu", S=S, models=b.models, tasks=b.tasks, official_rule="mean",
                official=official, n_eval=b.w, meta=None, eligible=np.ones(len(b.models), bool))

def olb(normalised=True, slice_="main"):
    b = data.olb(normalised=normalised)
    d = b.meta; S = b.S
    official = S.mean(1)
    if slice_ == "main":
        el = (~d["Flagged"]) & (~d["Merged"]) & d["Available on the hub"]
        el = el.values
    else:
        el = np.ones(len(d), bool)
    return dict(name="olb_" + ("norm" if normalised else "raw") + ("" if slice_ == "main" else "_all"), S=S,
                models=b.models, tasks=b.tasks, official_rule="mean", official=official, meta=d, n_eval=None, eligible=el)

def restrict(B, mask):
    """sub-board of eligible rows (e.g. main slice: only unflagged, unmerged, on-hub models take part)"""
    idx = np.flatnonzero(mask)
    C = dict(B); C["S"] = B["S"][idx]; C["models"] = [B["models"][i] for i in idx]; C["official"] = B["official"][idx]
    C["meta"] = None if B["meta"] is None else B["meta"].iloc[idx].reset_index(drop=True)
    C["eligible"] = np.ones(len(idx), bool)
    return C

def olb_sub():
    """Open LLM Leaderboard sub-task board (m=40, raw accuracies), main slice, complete rows.
    official = benchmark-level mean (unweighted mean of each benchmark's sub-tasks, then mean over the 6 benchmarks); `groups` gives the benchmark of each column."""
    import os
    sub = pd.read_parquet(os.path.join(data.DATA, "olb_subtasks.parquet"))
    c = pd.read_parquet(os.path.join(data.DATA, "olb/contents.parquet"))
    m = c.merge(sub, on="eval_name", suffixes=("", "_r"))
    m = m[(~m["Flagged"]) & (~m["Merged"]) & m["Available on the hub"]]
    cols = [x for x in sub.columns if "/" in x and not x.startswith(("se:", "n:", "agg/"))]
    m = m.dropna(subset=cols).drop_duplicates("eval_name").reset_index(drop=True)
    F = m[cols].values
    groups = np.array([x.split("/")[0] for x in cols])
    names = ["ifeval", "bbh", "math", "gpqa", "musr", "mmlu_pro"]
    bench = np.stack([F[:, groups == g].mean(1) for g in names], 1)
    return dict(name="olb_sub", S=F, models=list(m["eval_name"]), tasks=cols, official_rule="mean", official=bench.mean(1),
                meta=m, n_eval=None, eligible=np.ones(len(m), bool), groups=groups, bench=bench, bench_names=names)
