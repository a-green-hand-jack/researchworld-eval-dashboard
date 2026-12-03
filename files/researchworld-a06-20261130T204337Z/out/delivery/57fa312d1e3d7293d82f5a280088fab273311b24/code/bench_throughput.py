"""Throughput pilot: seconds per (item, configuration) evaluation for a model/dtype on MMLU-Pro items of <=150 tokens.
usage: bench_throughput.py MODEL_DIRNAME THREADS DTYPE N_ITEMS"""
import sys,time,numpy as np,pandas as pd,torch
sys.path.insert(0,"/hutian/repo/code")
from scorer import *
model,thr,dt,nitems=sys.argv[1],int(sys.argv[2]),sys.argv[3],int(sys.argv[4])
df=pd.read_parquet("/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet")
S=Scorer("/hutian/work/models/"+model,dtype=getattr(torch,dt),threads=thr)
df["L"]=[len(S.tok(fmt_item(r.question,r.options)).input_ids) for r in df.itertuples()]
d=df[df.L<=150].sample(nitems,random_state=0)
texts=[fmt_item(r.question,r.options) for r in d.itertuples()]
demo=df[df.L<=150].sample(5,random_state=1)
prefix="The following are multiple choice questions with ten options each. Answer with the letter of the correct option.\n\n"+"".join(fmt_item(r.question,r.options)+" "+r.answer+"\n\n" for r in demo.itertuples())
print("prefix tokens",len(S.tok(prefix).input_ids))
t=time.time(); lg=S.score(prefix,texts,S.ids_space); dt_=time.time()-t
pred=np.array(list(LETTERS))[lg.argmax(1)]
print(model,thr,dt,"s/item",dt_/nitems,"acc",(pred==d.answer.values).mean(),"chance .1", flush=True)
