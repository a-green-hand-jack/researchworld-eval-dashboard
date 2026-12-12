import sys, time, numpy as np, pandas as pd, torch
sys.path.insert(0,"/work/code")
from engine import *
S = Scorer("/work/models/Qwen2.5-1.5B-Instruct", threads=4)
t = pd.read_parquet("/work/data/mmlu_pro/data/test-00000-of-00001.parquet").sample(40, random_state=3)
qids=[S.encode_q(r.question,list(r.options)) for r in t.itertuples()]
prefix="The following are multiple choice questions. Answer with the letter of the correct option.\n\n"
t0=time.time(); a,_=S.score(prefix,qids); t1=time.time()-t0
print("fp32",t1, sum(map(len,qids))/t1,"tok/s", flush=True)
S.model = torch.ao.quantization.quantize_dynamic(S.model, {torch.nn.Linear}, dtype=torch.qint8)
S.model.eval()
t0=time.time()
try:
    b,_=S.score(prefix,qids); t2=time.time()-t0
    print("int8",t2, sum(map(len,qids))/t2,"tok/s", "agree argmax", (a.argmax(1)==b.argmax(1)).mean(), "corr", np.corrcoef(a.ravel(),b.ravel())[0,1])
except Exception as e: print("err",repr(e)[:300])
