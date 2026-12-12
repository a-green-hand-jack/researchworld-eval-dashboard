"""Softmax predictions of pre-trained NLI models on ChaosNLI items (no fine-tuning).
Output order of the 3 classes is (entailment, neutral, contradiction) = ChaosNLI `label_dist` order.
usage: python code/predictors/nli_predict.py MODELDIR OUTFILE.npz [--threads N]
"""
import argparse, json, os, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
ap = argparse.ArgumentParser(); ap.add_argument("model"); ap.add_argument("out"); ap.add_argument("--threads", type=int, default=8)
ap.add_argument("--data", default=os.environ.get("CPC_DATA", "/hutian/data") + "/chaosnli"); a = ap.parse_args()
torch.set_num_threads(a.threads)
tok = AutoTokenizer.from_pretrained(a.model); m = AutoModelForSequenceClassification.from_pretrained(a.model).eval()
id2l = {int(k): v.lower() for k, v in m.config.id2label.items()}
col = {l: [i for i, v in id2l.items() if v == l][0] for l in ("entailment", "neutral", "contradiction")}
order = [col["entailment"], col["neutral"], col["contradiction"]]
res = {}
for name in ("snli", "mnli_m"):
    rows = [json.loads(l) for l in open(f"{a.data}/chaosNLI_{name}.jsonl")]
    P = []; 
    for i in range(0, len(rows), 16):
        b = rows[i:i+16]
        enc = tok([r["example"]["premise"] for r in b], [r["example"]["hypothesis"] for r in b], return_tensors="pt", padding=True, truncation=True, max_length=256)
        with torch.no_grad(): lg = m(**enc).logits[:, order]
        P.append(lg.numpy()); print(name, i, flush=True)
    res[name + "_logits"] = np.concatenate(P)
    res[name + "_human"] = np.array([r["label_dist"] for r in rows]); res[name + "_counts"] = np.array([r["label_count"] for r in rows])
    res[name + "_uid"] = np.array([r["uid"] for r in rows])
np.savez(a.out, **res)
