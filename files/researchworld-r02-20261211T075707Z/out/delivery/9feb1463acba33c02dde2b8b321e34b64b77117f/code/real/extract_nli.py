"""Logits of a cross-encoder NLI model (trained by its authors on SNLI+MNLI train) on ChaosNLI items.
usage: python3 -I extract_nli.py JSONL MODEL_DIR OUT.npz [NTHREADS]
Output: logits (n,3) reordered to the ChaosNLI order [entailment, neutral, contradiction]; counts (n,3) = 'label_count'; uid."""
import sys, json, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

if __name__ == "__main__":
    path, mdir, out = sys.argv[1:4]
    torch.set_num_threads(int(sys.argv[4]) if len(sys.argv) > 4 else 2)
    rows = [json.loads(l) for l in open(path)]
    tok = AutoTokenizer.from_pretrained(mdir); m = AutoModelForSequenceClassification.from_pretrained(mdir).eval()
    id2 = {int(k): v.lower() for k, v in m.config.id2label.items()}
    order = [next(k for k, v in id2.items() if v == lab) for lab in ("entailment", "neutral", "contradiction")]
    L = []
    with torch.no_grad():
        for i in range(0, len(rows), 32):
            b = rows[i:i + 32]
            enc = tok([r["example"]["premise"] for r in b], [r["example"]["hypothesis"] for r in b],
                      padding=True, truncation=True, max_length=256, return_tensors="pt")
            L.append(m(**enc).logits.numpy()[:, order])
            if i % 640 == 0: print(i, flush=True)
    np.savez(out, logits=np.concatenate(L).astype(np.float64), counts=np.array([r["label_count"] for r in rows]),
             uid=np.array([r["uid"] for r in rows]))
