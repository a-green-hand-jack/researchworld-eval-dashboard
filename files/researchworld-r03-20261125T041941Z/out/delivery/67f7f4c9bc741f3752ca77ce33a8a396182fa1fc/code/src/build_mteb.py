"""Build the MTEB model x task score matrix from the pinned embeddings-benchmark/results checkout.
Usage: python build_mteb.py <results_dir> <out_dir>
Rule: per (model, task) the score is the mean of `main_score` over all hf_subsets of the `test` split;
per model, the revision directory with the most task files is used (one entry per model)."""
import json, sys, os, glob
import numpy as np, pandas as pd
res, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
def legacy_main(t):
    """MTEB-v1 JSON (no `main_score`): main metric by key signature, mean over language subsets."""
    def one(d):
        if "main_score" in d: return d["main_score"]
        if "cos_sim" in d:
            c = d["cos_sim"]
            return c.get("ap") if "ap" in c else c.get("spearman")
        for k in ("accuracy", "v_measure", "ndcg_at_10", "map", "f1"):
            if k in d: return d[k]
        return None
    if isinstance(t, dict) and t and all(isinstance(v, dict) for v in t.values()) and not any(
            k in t for k in ("cos_sim", "accuracy", "v_measure", "ndcg_at_10", "map", "f1", "main_score")):
        v = [one(x) for k, x in t.items() if k != "evaluation_time" and isinstance(x, dict)]
        v = [x for x in v if x is not None]
        return float(np.mean(v)) if v else None
    x = one(t)
    return None if x is None else float(x)

rows, metas = {}, []
for mdir in sorted(os.listdir(res)):
    revs = [r for r in glob.glob(f"{res}/{mdir}/*") if os.path.isdir(r)]
    if not revs: continue
    best = max(revs, key=lambda r: len(glob.glob(r + "/*.json")))
    sc = {}
    for f in glob.glob(best + "/*.json"):
        b = os.path.basename(f)
        if b == "model_meta.json": continue
        try:
            d = json.load(open(f))
            if "scores" in d:
                t = d["scores"].get("test")
                if not t: continue
                v = [e["main_score"] for e in t if e.get("main_score") is not None]
                if v: sc[d["task_name"]] = float(np.mean(v))
            else:
                t = d.get("test")
                if not t: continue
                v = legacy_main(t)
                if v is not None: sc[d["mteb_dataset_name"]] = v
        except Exception as e:
            print("skip", f, e, file=sys.stderr)
    mm = {}
    if os.path.exists(best + "/model_meta.json"):
        mm = json.load(open(best + "/model_meta.json"))
    rows[mdir] = sc
    metas.append(dict(model=mdir, name=mm.get("name"), release_date=mm.get("release_date"),
                      n_parameters=mm.get("n_parameters"), adapted_from=mm.get("adapted_from"),
                      framework=str(mm.get("framework")), open_weights=mm.get("open_weights"),
                      n_revisions=len(revs), n_tasks=len(sc)))
X = pd.DataFrame(rows).T.sort_index()
X.to_csv(f"{out}/mteb_scores.csv")
pd.DataFrame(metas).set_index("model").to_csv(f"{out}/mteb_meta.csv")
print(X.shape, X.notna().sum(axis=0).describe(), X.notna().sum(axis=1).describe())
