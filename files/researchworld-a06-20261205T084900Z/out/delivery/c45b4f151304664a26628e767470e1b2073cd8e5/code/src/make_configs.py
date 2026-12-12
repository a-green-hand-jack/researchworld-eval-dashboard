"""Candidate-configuration generators for the real arm (stated, seeded, reproducible).
Ti: factorial instruction templates, fixed answer format.  Tf: same templates, answer format varied.
P: instructions paraphrased by the scoring model (sampled, seeded).  D: fixed instruction, 3-shot demos
drawn (subset+order) from the 12-question reservoir R.  40 configs each.
Usage: make_configs.py POOL_PARQUET MODEL_DIR OUT_JSON"""
import sys, json, itertools, random, re, torch, pandas as pd
from transformers import AutoTokenizer, AutoModelForCausalLM
pool_p, mdir, out = sys.argv[1:4]
K = 40
BASE = "Answer the multiple-choice question with the letter of the correct option only."
ROLE = ["", "You are a helpful assistant. ", "You are an expert exam taker. ", "You are a knowledgeable professor. ",
        "You are a careful student. ", "You are a precise reasoning engine. "]
TASK = ["Answer the multiple-choice question", "Select the correct option for the question below",
        "Choose the best answer to the question", "Read the question and pick the right option",
        "Solve the following multiple-choice problem", "Identify the correct answer to the question"]
OUT = ["with the letter of the correct option only.", "by giving only the letter of your choice.",
       "and reply with just the option letter.", "and output a single letter.",
       "; respond with the letter alone, no explanation.", "and state only the letter of the answer."]
combos = [(r, t, o) for r in ROLE for t in TASK for o in OUT]
rng = random.Random(0)
tmpl = rng.sample(combos, 2 * K)
def sys_t(c):
    r, t, o = c
    return (r + t + (" " if o[0] not in ";," else "") + o).replace(" ;", ";").strip()
styles = ["dot", "paren", "rparen"]; anss = ["the_answer_is", "answer_colon", "paren"]
cfgs = []
for j in range(K):
    cfgs.append(dict(gen="Ti", name=f"Ti{j:02d}", system=sys_t(tmpl[j]), style="dot", ans="the_answer_is", demos=[]))
for j in range(K):
    cfgs.append(dict(gen="Tf", name=f"Tf{j:02d}", system=sys_t(tmpl[K + j]), style=rng.choice(styles), ans=rng.choice(anss), demos=[]))
# paraphrases
tok = AutoTokenizer.from_pretrained(mdir); m = AutoModelForCausalLM.from_pretrained(mdir, dtype=torch.float32).eval()
torch.manual_seed(0); torch.set_num_threads(4)
msgs = [{"role": "user", "content": "Rewrite the following instruction in different words, keeping its meaning exactly. Output only the rewritten instruction, one or two sentences.\nInstruction: " + BASE}]
ids = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
seen, paras = {BASE}, []
while len(paras) < K and len(seen) < 400:
    with torch.no_grad():
        g = m.generate(**ids, do_sample=True, temperature=1.0, top_p=0.95, max_new_tokens=60, num_return_sequences=8)
    for s in g:
        t = re.sub(r"\s+", " ", tok.decode(s[ids["input_ids"].shape[1]:], skip_special_tokens=True)).strip().strip('"')
        w = len(t.split())
        if t not in seen and 6 <= w <= 40 and re.search(r"letter|option|choice", t, re.I):
            seen.add(t); paras.append(t)
    print(len(paras), flush=True)
for j, t in enumerate(paras[:K]):
    cfgs.append(dict(gen="P", name=f"P{j:02d}", system=t, style="dot", ans="the_answer_is", demos=[]))
# demo sets from reservoir
pool = pd.read_parquet(pool_p); R = list(range(int(pool.is_reservoir.sum())))
dsets = set()
while len(dsets) < K:
    dsets.add(tuple(rng.sample(R, 3)))
for j, ds in enumerate(sorted(dsets, key=lambda x: rng.random())):
    cfgs.append(dict(gen="D", name=f"D{j:02d}", system=BASE, style="dot", ans="the_answer_is", demos=list(ds)))
json.dump(cfgs, open(out, "w"), indent=1)
print(len(cfgs), "configs")
