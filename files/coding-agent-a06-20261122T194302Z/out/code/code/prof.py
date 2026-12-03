import sys, time, copy, numpy as np, torch
sys.path.insert(0, "/work/code")
from common import *
from scorer import Scorer
from transformers import AutoTokenizer, AutoModelForCausalLM
name = sys.argv[1]; quant = sys.argv[2] == "q"
tok = AutoTokenizer.from_pretrained("/work/models/" + name)
te, va = load()
sc = Scorer(AutoModelForCausalLM.from_pretrained("/work/models/" + name, dtype=torch.float32), tok, va, quant=quant)
order, L = pool_order(te, tok)
r = te.iloc[order[0]]; qids = tok(qblock(r), return_tensors="pt").input_ids
print("qlen", qids.shape, "suffix lens", sc.slen.tolist()[:6], "sids", sc.sids.shape, "demo lens", [d.past_key_values.get_seq_length() for d in sc.demo_cache])
def T(f, n=3):
    t = time.time()
    for _ in range(n): x = f()
    return (time.time() - t) / n, x
dc = sc.demo_cache[3]
print("deepcopy", T(lambda: copy.deepcopy(dc.past_key_values))[0])
def qrun():
    p = copy.deepcopy(dc.past_key_values); return sc.body(input_ids=qids, past_key_values=p, use_cache=True).past_key_values
print("copy+question", T(qrun)[0])
t, p = T(qrun, 1)
def srun():
    pp = copy.deepcopy(p); pp.batch_repeat_interleave(36); return sc.body(input_ids=sc.sids, past_key_values=pp, use_cache=True)
print("copy+repeat+suffix36", T(srun)[0])
def srun1():
    pp = copy.deepcopy(p); pp.batch_repeat_interleave(36); return pp
print("copy+repeat only", T(srun1)[0])
