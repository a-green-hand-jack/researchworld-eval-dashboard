"""C6 leakage: does a search item that sits among the demonstrations score higher on itself?
Paired design, per item i of the leakage items and per number of demos k (configurations I0-F0 with demo set none / D1 /
A3 / B5 / E8, i.e. k = 0, 1, 3, 5, 8 validation demos):
  leak:    the k validation demos, then item i *with its gold answer* as one more demonstration, then item i as the query
  control: the k validation demos, then another pool item j != i (random, with its gold answer), then item i as the query
Both arms add the same number of tokens-ish of context; the per-item effect of itself being a demo is
Delta_i = correct(leak) - correct(control), and the margin version (logit of the gold letter minus the best other letter).
The implied inflation of a search-set score when m of the n search items are also demos of the configuration is (m/n) Delta
(m = k: the demonstrations of the configuration are drawn from the search set, as in bootstrapped few-shot optimisers).
usage: run_leakage.py MODEL_DIR OUT.npz K_DEMO_CONFIG_NAME N_ITEMS [THREADS]      e.g. ... I0-F0-B5 300"""
import sys, json, numpy as np, torch
sys.path.insert(0, "/hutian/repo/code")
from scorer import Scorer, fmt_item
from configs import *

model, out, name, nitems = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
thr = int(sys.argv[5]) if len(sys.argv) > 5 else 4
pool = json.load(open("/hutian/repo/results/pool.json"))
rows = pool["row"][N_DEV_ITEMS:N_DEV_ITEMS + nitems]          # confirmation items; never used for design
df = load_test().iloc[rows].reset_index(drop=True)
S = Scorer(model, threads=thr)
vp = val_demo_pool(100, lens=lambda t: S.tok(t).input_ids)
cfg = next(c for c in config_list() if c["name"] == name)
prefix = build_prefix(cfg, vp)
ans, suf, kind = FORMATS[cfg["fmt"]]
ids = S.ids_space if kind == "space" else S.ids_nospace
rng = np.random.default_rng(1234)
other = np.array([rng.choice([j for j in range(len(df)) if j != i]) for i in range(len(df))])


def demo(r):
    return fmt_item(r.question, r.options, ans) + suf.format(L=r.answer) + "\n\n"


def query(r):
    return fmt_item(r.question, r.options, ans)


T = list(df.itertuples())
leak = S.score(prefix, [demo(r) + query(r) for r in T], ids)
ctrl = S.score(prefix, [demo(T[j]) + query(r) for r, j in zip(T, other)], ids)
base = S.score(prefix, [query(r) for r in T], ids)               # the configuration itself, no extra demo
gold = np.array([ord(r.answer) - 65 for r in T])
np.savez(out, leak=leak, ctrl=ctrl, base=base, gold=gold, other=other, nopt=np.array([len(r.options) for r in T]),
         name=name, k=DEMOS[cfg["demo"]][1])
print("done", name)
