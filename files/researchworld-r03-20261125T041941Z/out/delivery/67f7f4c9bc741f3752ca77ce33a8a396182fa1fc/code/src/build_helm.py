"""HELM Lite v1.13.0 board: model x (scenario or sub-scenario), main metric of each table (F1 / EM / Equivalent (CoT) / BLEU-4).
Columns: NarrativeQA, NaturalQA open and closed book, OpenbookQA, MMLU (5 subjects), MATH (7 subjects, CoT), GSM8K, LegalBench (5 subsets), MedQA, WMT14 (5 pairs) = 28.
python3 src/build_helm.py <dir with the groups/*.json files of release v1.13.0> -> data_proc/helm_scores.csv   (source: storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/groups/)
"""
import json, os, sys, re
import pandas as pd
src = sys.argv[1]
G = ["narrative_qa", "natural_qa_openbook_longans", "natural_qa_closedbook", "openbookqa", "mmlu", "math_chain_of_thought", "gsm", "legalbench", "med_qa", "wmt_14"]
cols = {}
for g in G:
    d = json.load(open(f"{src}/{g}.json"))
    for ti, t in enumerate(d):
        if len(d) > 1 and ti == 0:      # the aggregate table of a multi-table group
            continue
        title = t["title"]
        lab = g + (":" + re.sub(r"[ ,]+", "_", re.sub(r"use_.*", "", re.sub(r"^(subject|subset|source_language): ", "", title))).strip("_") if title and len(d) > 1 else (":" + title if title else ""))
        col = {}
        for r in t["rows"]:
            v = r[1]["value"] if isinstance(r[1], dict) else r[1]
            col[r[0]["value"] if isinstance(r[0], dict) else r[0]] = v
        cols[lab] = pd.to_numeric(pd.Series(col), errors="coerce")
X = pd.DataFrame(cols)
X.columns = [re.sub(r"_target_language:_en|:mode: .*|_level:_1", "", c) for c in X.columns]
os.makedirs("data_proc", exist_ok=True)
X.to_csv("data_proc/helm_scores.csv")
print(X.shape, "dense rows", int(X.notna().all(axis=1).sum())); print(list(X.columns))
