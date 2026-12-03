"""Declare the item pool: MMLU-Pro test items whose question+10 options is <= MAXLEN Qwen tokens
(sub-population declared in the paper), P of them in a fixed random order (blocks of 200 are random subsets)."""
import sys, json, numpy as np
sys.path.insert(0, "/hutian/repo/code")
from transformers import AutoTokenizer
from scorer import fmt_item
from configs import load_test, REVISION
MAXLEN, P, SEED = 100, 2000, 0
tok = AutoTokenizer.from_pretrained("/hutian/work/models/Qwen2.5-1.5B-Instruct")
df = load_test()
L = np.array([len(tok(fmt_item(r.question, r.options)).input_ids) for r in df.itertuples()])
elig = np.flatnonzero(L <= MAXLEN)
order = np.random.default_rng(SEED).permutation(elig)[:P]
json.dump(dict(revision=REVISION, maxlen=MAXLEN, eligible=int(len(elig)), P=P, seed=SEED,
               question_id=[int(df.question_id.iloc[i]) for i in order], row=[int(i) for i in order],
               mean_tokens=float(L[order].mean())), open("/hutian/repo/results/pool.json", "w"))
print(len(elig), P, L[order].mean())
