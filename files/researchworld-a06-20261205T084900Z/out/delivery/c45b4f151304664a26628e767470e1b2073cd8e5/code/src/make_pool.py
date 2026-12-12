"""Build the question pool: MMLU-Pro test (rev b189ec76), short questions, N=1000, seed 0.
Usage: make_pool.py DATA_PARQUET TOKENIZER_DIR OUT_PARQUET"""
import sys, numpy as np, pandas as pd
from transformers import AutoTokenizer
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from llmscore import fmt_question
data, tokdir, out = sys.argv[1:4]
MAXTOK, N, SEED, M = 130, 1000, 0, 12
tok = AutoTokenizer.from_pretrained(tokdir)
d = pd.read_parquet(data)
d["ntok"] = [len(x) for x in tok([fmt_question(r.question, list(r.options), "dot") for r in d.itertuples()]).input_ids]
f = d[d.ntok <= MAXTOK].reset_index(drop=True)
pool = f.sample(N, random_state=SEED).reset_index(drop=True)
pool["pool_idx"] = np.arange(N)
pool["is_reservoir"] = False
pool.loc[:M - 1, "is_reservoir"] = True      # first M pool questions are the demo reservoir R (random, seed 0)
pool = pool.drop(columns=["cot_content"])
pool["options"] = pool.options.map(list)
pool.to_parquet(out)
print(len(d), "test questions;", len(f), "with <=", MAXTOK, "tokens; pool", N, "mean tokens", pool.ntok.mean())
print(pool.category.value_counts().to_string())
