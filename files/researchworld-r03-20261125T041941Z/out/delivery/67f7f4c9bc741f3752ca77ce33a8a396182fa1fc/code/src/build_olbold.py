"""Build the model x task matrix (57 MMLU subjects + ARC, HellaSwag, TruthfulQA, Winogrande, GSM8K) from the
pinned open-llm-leaderboard-old/results checkout (commit 23474373f8874f9057d23b97e5a41e911d2721c5).
Per model, results files are merged across run files; the latest file (by file name timestamp) wins per task.
Usage: python build_olbold.py <checkout_dir> <out_dir>"""
import json, sys, os, glob, re
import pandas as pd
root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
rows, meta = {}, {}
files = sorted(glob.glob(f"{root}/*/*/results_*.json"))   # sorted by name => timestamp order within a model
for f in files:
    try: d = json.load(open(f))
    except Exception as e: print("skip", f, e, file=sys.stderr); continue
    cg = d.get("config_general", {}); name = cg.get("model_name") or "/".join(f.split("/")[-3:-1])
    r = rows.setdefault(name, {}); 
    meta.setdefault(name, dict(model=name, model_dtype=cg.get("model_dtype"), model_size=cg.get("model_size"),
                               file_time=os.path.basename(f)))
    meta[name]["file_time"] = os.path.basename(f)
    for k, v in d["results"].items():
        if k == "all": continue
        m = re.match(r"harness\|([^|]+)\|", k)
        if not m: continue
        t = m.group(1)
        if t.startswith("hendrycksTest-"): t = "mmlu_" + t[len("hendrycksTest-"):]; val = v.get("acc")
        elif t == "arc:challenge": t = "arc"; val = v.get("acc_norm")
        elif t == "hellaswag": val = v.get("acc_norm")
        elif t == "truthfulqa:mc": t = "truthfulqa"; val = v.get("mc2")
        elif t in ("winogrande", "gsm8k"): val = v.get("acc")
        else: continue
        if val is not None: r[t] = float(val)
X = pd.DataFrame(rows).T.sort_index()
X.to_csv(f"{out}/olbold_scores.csv"); pd.DataFrame(meta).T.set_index("model").to_csv(f"{out}/olbold_meta.csv")
c = X.notna().sum(axis=0); print(X.shape); print(c.describe()); print("models complete on 57 mmlu:", X[[x for x in X if x.startswith('mmlu_')]].notna().all(axis=1).sum())
print("models complete all:", X.notna().all(axis=1).sum())
