import sys, time, numpy as np, torch
sys.path.insert(0, "/work/code")
from common import *
from scorer import Scorer
from transformers import AutoTokenizer, AutoModelForCausalLM
name = sys.argv[1]; quant = sys.argv[2] == "q"
tok = AutoTokenizer.from_pretrained("/work/models/" + name)
te, va = load()
model = AutoModelForCausalLM.from_pretrained("/work/models/" + name, dtype=torch.float32)
full = model  # keep reference for naive check
sc = Scorer(model, tok, va, quant=quant)
order, L = pool_order(te, tok)
print("eligible", len(order), "of", len(te), "frac", len(order) / len(te))
# naive check on 2 questions, a few configs, with unquantised full model
ref = AutoModelForCausalLM.from_pretrained("/work/models/" + name, dtype=torch.float32).eval()
sets = demo_sets(va); sfx = suffix_texts()
for qi in order[:2]:
    r = te.iloc[qi]; res = sc.score_question(qblock(r))
    for d, s in [(0, 0), (2, 7), (5, 35)]:
        txt = demo_text(va, sets[d]) + qblock(r) + sfx[s]
        ids = tok(demo_text(va, sets[d]), return_tensors="pt").input_ids
        ids = torch.cat([ids, tok(qblock(r), return_tensors="pt").input_ids, tok(sfx[s], return_tensors="pt").input_ids], 1)
        with torch.inference_mode():
            lg = ref(ids).logits[0, -1][sc.lid].numpy()
        print(d, s, "maxabs diff", np.abs(lg - res[d, s]).max(), "ref argmax", lg.argmax(), "fast argmax", res[d, s].argmax())
# accuracy + timing on 20 questions
t = time.time(); acc = []
for qi in order[2:22]:
    r = te.iloc[qi]; res = sc.score_question(qblock(r)); acc.append(res.argmax(-1) == r.answer_index)
el = time.time() - t
acc = np.array(acc)  # (20,6,36)
print("sec/question", el / 20, "mean acc", acc.mean(), "by demo", acc.mean((0, 2)).round(3))
