import sys, time, numpy as np, pandas as pd, torch
sys.path.insert(0, "/work/code")
from engine import *
model = sys.argv[1]; thr = int(sys.argv[2])
t = pd.read_parquet("/work/data/mmlu_pro/data/test-00000-of-00001.parquet").sample(60, random_state=1)
S = Scorer(model, threads=thr)
qids = [S.encode_q(r.question, list(r.options)) for r in t.itertuples()]
print("avg q tokens", np.mean([len(x) for x in qids]))
v = pd.read_parquet("/work/data/mmlu_pro/data/validation-00000-of-00001.parquet")
demo = "".join(fmt_question(r.question, list(r.options)) + f"Answer: {r.answer}\n\n" for r in v.head(3).itertuples())
prefix = "The following are multiple choice questions. Answer with the letter of the correct option.\n\n" + demo
t0 = time.time(); lg, P = S.score(prefix, qids); dt = time.time() - t0
n = np.array([len(o) for o in t.options]); lg2 = lg.copy()
for i, k in enumerate(n): lg2[i, k:] = -1e9
acc = (lg2.argmax(1) == t.answer_index.values).mean()
print(model, "prefix", P, "time", dt, "tok/s", sum(len(x) for x in qids) / dt, "acc", acc)
# correctness check against no-cache full forward on 3 questions
for k in range(3):
    ids = S.encode_prefix(prefix) + qids[k]
    with torch.no_grad(): l = S.model(torch.tensor([ids])).logits[0, -1, S.letter_ids].numpy()
    print(np.abs(l - lg[k]).max())
