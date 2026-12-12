import sys, time, numpy as np, pandas as pd
from llama_cpp import Llama
sys.path.insert(0,"/work/code")
from engine import fmt_question, LETTERS
path=sys.argv[1]
t = pd.read_parquet("/work/data/mmlu_pro/data/test-00000-of-00001.parquet").sample(60, random_state=1)
v = pd.read_parquet("/work/data/mmlu_pro/data/validation-00000-of-00001.parquet")
llm = Llama(model_path=path, n_ctx=4096, n_threads=4, n_batch=512, logits_all=False, verbose=False)
demo = "".join(fmt_question(r.question, list(r.options)) + f"Answer: {r.answer}\n\n" for r in v.head(3).itertuples())
prefix = "<|im_start|>system\nYou are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>\n<|im_start|>user\nThe following are multiple choice questions. Answer with the letter of the correct option.\n\n"+demo
pids = llm.tokenize(prefix.encode(), add_bos=False, special=True)
lid = [llm.tokenize(l.encode(), add_bos=False)[0] for l in LETTERS]
llm.eval(pids); st = llm.save_state()
t0=time.time(); ntok=0; correct=0
for r in t.head(8).itertuples():
    q = llm.tokenize((fmt_question(r.question, list(r.options))+"<|im_end|>\n<|im_start|>assistant\nAnswer: ").encode(), add_bos=False, special=True)
    llm.load_state(st); llm.eval(q); ntok+=len(q)
    lg = np.ctypeslib.as_array(llm._ctx.get_logits(), shape=(llm._n_vocab,))[lid]
    n=len(r.options); correct += int(np.argmax(lg[:n])==r.answer_index)
dt=time.time()-t0
print(path.split('/')[-1], "tok/s", ntok/dt, "acc", correct/8)
