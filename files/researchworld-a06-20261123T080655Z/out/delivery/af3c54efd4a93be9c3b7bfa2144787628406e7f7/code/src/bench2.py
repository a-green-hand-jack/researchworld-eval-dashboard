import sys, time, numpy as np, pandas as pd
sys.path.insert(0, "/hutian/repo/src")
from scorer import *
path, quant = sys.argv[1], {"f": False, "q": True, "w8": "w8"}[sys.argv[2]]
NQ = int(sys.argv[3]) if len(sys.argv) > 3 else 96
t0 = time.time(); S = Scorer(path, quant, chat="Instruct" in path); print("load", time.time() - t0, flush=True)
df = pd.read_parquet("/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet")
cats = ["psychology", "biology", "economics", "business", "health", "history", "philosophy", "computer science", "other"]
rng = np.random.default_rng(0)
d = df[df.category.isin(cats)]
d = d.iloc[rng.permutation(len(d))[:NQ]]
items = [(q, list(o)) for q, o in zip(d.question, d.options)]
ntok = [len(S.tok(fmt_question(*it)).input_ids) for it in items]; print("mean q tokens", np.mean(ntok), flush=True)
pre = "The following is a multiple-choice question. Answer with the letter of the correct option.\n\n"
t = time.time(); lg = S.score(pre, items, bs=8); dt = time.time() - t
acc = (lg.argmax(1) == d.answer_index.values).mean()
print(path, sys.argv[2], "s/pair", dt / len(items), "tok/s", sum(ntok) / dt, "acc", acc, flush=True)
