"""Build the score matrices used by all experiments.

Usage: python prepare_data.py RAW_DIR OUT_DIR
  RAW_DIR/helm  : output of fetch_helm.py (HELM MMLU v1.13.0 release summaries)
  RAW_DIR/olb/contents.parquet : open-llm-leaderboard/contents @ 9c09a7ca...
Writes OUT_DIR/helm_mmlu.csv (models x 57 subjects, accuracy in points 0-100),
       OUT_DIR/helm_mmlu_neval.csv (number of test questions per subject),
       OUT_DIR/olb_v2.csv (4576 models x 6 normalised task scores, points 0-100) plus metadata columns.
"""
import sys, os, json, re
import numpy as np, pandas as pd

raw, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)

# ---- HELM MMLU: one table per subject in groups/json/mmlu_mmlu_subject:<subject>.json
gdir = os.path.join(raw, "helm", "groups", "json")
subs = sorted(f[len("mmlu_mmlu_subject:"):-5] for f in os.listdir(gdir) if f.startswith("mmlu_mmlu_subject:"))
cols, neval = {}, {}
for s in subs:
    d = json.load(open(os.path.join(gdir, f"mmlu_mmlu_subject:{s}.json")))
    hdr = [c["value"] for c in d["header"]]
    iem, ine = hdr.index("EM"), hdr.index("# eval")
    cols[s] = {r[0]["value"]: r[iem].get("value") for r in d["rows"]}
    neval[s] = {r[0]["value"]: r[ine].get("value") for r in d["rows"]}
H = pd.DataFrame(cols) * 100
N = pd.DataFrame(neval)
assert len(subs) == 57, len(subs)
print("HELM:", H.shape, "missing cells:", int(H.isna().sum().sum()))
H.to_csv(os.path.join(out, "helm_mmlu.csv"), index_label="model")
N.to_csv(os.path.join(out, "helm_mmlu_neval.csv"), index_label="model")

# ---- Open LLM Leaderboard v2 contents
d = pd.read_parquet(os.path.join(raw, "olb", "contents.parquet"))
tasks = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
keep = ["fullname", "Type", "Base Model", "Merged", "Flagged", "Official Providers", "#Params (B)", "Average ⬆️"] + tasks
o = d[keep].copy()
chk = np.abs(o[tasks].mean(axis=1) - o["Average ⬆️"]).max()
print("OLB:", o.shape, "max |mean(tasks) - Average| =", chk)
o.to_csv(os.path.join(out, "olb_v2.csv"), index=False)
