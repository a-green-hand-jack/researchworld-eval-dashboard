"""Parse the pinned MTEB results checkout into one long table (model, task, score, ...).

usage: python3 -I build_mteb.py RESULTS_DIR OUT_PARQUET
Per model we keep the single revision directory with the most task files (ties: latest
directory name); per (model, task) the score is main_score*100 on the 'test' split
(else the first of validation/dev/train), averaged over hf_subsets as MTEB does.
"""
import json, os, sys, glob
from multiprocessing import Pool
import pandas as pd

SPLIT_PREF = ["test", "validation", "dev", "train"]

def read_task(path):
    try:
        d = json.load(open(path))
        sc = d["scores"]
        split = next((s for s in SPLIT_PREF if s in sc), next(iter(sc)))
        v = [e["main_score"] for e in sc[split] if e.get("main_score") is not None]
        if not v:
            return None
        return os.path.basename(path)[:-5], 100.0 * sum(v) / len(v), split, d.get("task_name")
    except Exception:
        return None

def read_model(mdir):
    revs = [r for r in glob.glob(os.path.join(mdir, "*")) if os.path.isdir(r)]
    best = max(revs, key=lambda r: (len(glob.glob(os.path.join(r, "*.json"))), r), default=None)
    if best is None:
        return []
    meta = {}
    mp = os.path.join(best, "model_meta.json")
    if os.path.exists(mp):
        meta = json.load(open(mp))
    out = []
    for p in glob.glob(os.path.join(best, "*.json")):
        if p.endswith("model_meta.json"):
            continue
        t = read_task(p)
        if t:
            out.append(dict(model=os.path.basename(mdir), revision=os.path.basename(best), task=t[0], score=t[1],
                            split=t[2], release_date=meta.get("release_date"), n_params=meta.get("n_parameters"),
                            name=meta.get("name")))
    return out

if __name__ == "__main__":
    root, out = sys.argv[1:3]
    mdirs = sorted(glob.glob(os.path.join(root, "*")))
    with Pool(4) as p:
        rows = [r for rs in p.map(read_model, mdirs, chunksize=4) for r in rs]
    df = pd.DataFrame(rows)
    df.to_parquet(out)
    print(df.shape, df.model.nunique(), df.task.nunique())
