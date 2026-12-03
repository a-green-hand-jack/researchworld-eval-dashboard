"""Extract a long table (model, revision, task, split) -> main_score from the pinned MTEB results checkout.

usage: python3 data/extract_mteb.py <results_dir> <out_dir>
Outputs: mteb_long.parquet, mteb_meta.csv
"""
import json, os, sys, math
import numpy as np, pandas as pd
from multiprocessing import Pool

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)


def parse(path):
    try:
        d = json.load(open(path))
    except Exception as e:
        return [("ERR", path, str(e))]
    rows = []
    sc = d.get("scores", {})
    for split, subs in sc.items():
        if not isinstance(subs, list) or not subs:
            continue
        ms, sds, langs, nrep = [], [], set(), []
        for s in subs:
            m = s.get("main_score")
            if m is None or (isinstance(m, float) and math.isnan(m)):
                continue
            ms.append(m)
            for l in s.get("languages", []) or []:
                langs.add(l)
            spe = s.get("scores_per_experiment")
            if spe:
                key = next((k for k, v in s.items() if k != "main_score" and isinstance(v, (int, float)) and abs(v - m) < 1e-9 and k in spe[0]), None)
                if key:
                    vals = [e[key] for e in spe if key in e]
                    if len(vals) > 1:
                        sds.append(float(np.std(vals, ddof=1)))
                        nrep.append(len(vals))
        if ms:
            rows.append(dict(task=d.get("task_name"), split=split, n_subsets=len(ms), main_score=float(np.mean(ms)),
                             rep_sd=float(np.mean(sds)) if sds else np.nan, n_rep=int(np.mean(nrep)) if nrep else 0,
                             eval_time=d.get("evaluation_time"), co2=d.get("kg_co2_emissions"),
                             mteb_version=d.get("mteb_version"), langs="|".join(sorted(langs)),
                             dataset_revision=d.get("dataset_revision")))
    return rows


def work(args):
    mdir, rev = args
    p = os.path.join(root, mdir, rev)
    res, meta = [], None
    for f in sorted(os.listdir(p)):
        if not f.endswith(".json"):
            continue
        if f == "model_meta.json":
            try:
                meta = json.load(open(os.path.join(p, f)))
            except Exception:
                meta = None
            continue
        for r in parse(os.path.join(p, f)):
            if isinstance(r, tuple):
                res.append(dict(model_dir=mdir, revision=rev, task="ERR:" + f, split="ERR"))
            else:
                r.update(model_dir=mdir, revision=rev)
                res.append(r)
    return mdir, rev, meta, res


if __name__ == "__main__":
    jobs = [(m, r) for m in sorted(os.listdir(root)) if os.path.isdir(os.path.join(root, m))
            for r in sorted(os.listdir(os.path.join(root, m))) if os.path.isdir(os.path.join(root, m, r))]
    print(len(jobs), "model-revision dirs", flush=True)
    rows, metas = [], []
    with Pool(2) as pool:
        for i, (m, r, meta, res) in enumerate(pool.imap(work, jobs, chunksize=2)):
            rows += res
            md = dict(model_dir=m, revision=r, n_files=len(res))
            if meta:
                md.update({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in meta.items()})
            metas.append(md)
            if i % 50 == 0:
                print(i, len(rows), flush=True)
    df = pd.DataFrame(rows)
    df.to_parquet(os.path.join(out, "mteb_long.parquet"))
    pd.DataFrame(metas).to_csv(os.path.join(out, "mteb_meta.csv"), index=False)
    print("done", df.shape, flush=True)
