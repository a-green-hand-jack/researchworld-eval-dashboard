"""Config pools. Pool A: documented grid (instruction x answer cue [x demo set]).
Pool B: LLM-proposed instructions (the model itself, meta-prompted, as APE/OPRO/MIPRO do).
A config = (prefix_id, suffix_text); suffix = "\n"+instruction+END_USER+ASSIST+cue. Prefix = system+[demos]+question block."""
import json, sys, random, re
import torch, pandas as pd
sys.path.insert(0, "/hutian/repo/src")
from llm_matrix import Engine, block, LET

END_USER = "<|im_end|>\n<|im_start|>assistant\n"
INSTR_A = [
 "", "Answer with the letter of the correct option.", "Choose the best answer.",
 "Select the single correct option.", "Think carefully, then pick the right letter.",
 "Only one option is correct. Give its letter.", "You are an expert. Which option is correct?",
 "Pick the most accurate answer.", "Respond with just the letter.", "Identify the correct choice.",
 "Which option best answers the question?", "Be precise: output the correct letter.",
]
CUE_A = ["The answer is ", "Answer: ", "Correct option: ", "Final answer (letter only): ", "I choose option ", "The correct letter is "]

def pool_a():
    cfgs = []
    for i, ins in enumerate(INSTR_A):
        for j, cue in enumerate(CUE_A):
            cfgs.append(dict(pool="A", prefix="p0", name=f"A_i{i}_c{j}", suffix=("\n" + ins if ins else "") + END_USER + cue))
    return cfgs

def pool_b(instrs, cue="The answer is "):
    return [dict(pool="B", prefix="p0", name=f"B_{k}", suffix="\n" + s + END_USER + cue) for k, s in enumerate(instrs)]

META = ("You write short instructions that are placed right after a multiple-choice question, to help a language model "
        "pick the correct option letter. Write ONE new instruction of at most 15 words. {style} Output only the instruction.")
STYLES = ["Be direct.", "Mention careful reasoning.", "Mention being an expert.", "Mention eliminating wrong options.",
          "Mention the answer format (a single letter).", "Use a polite tone.", "Use a strict, imperative tone.",
          "Mention the subject knowledge needed.", "Mention double-checking.", "Be creative and unusual.",
          "Mention the exam context.", "Keep it as short as possible."]

def propose(engine, n, seed=0):
    tok, m = engine.tok, engine.m
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    out = []
    while len(out) < n * 2:
        msgs = []
        for _ in range(8):
            st = random.Random(seed * 1000 + len(out) + _).choice(STYLES)
            msgs.append(tok.apply_chat_template([{"role": "user", "content": META.format(style=st)}], tokenize=False, add_generation_prompt=True))
        tok.padding_side = "left"
        enc = tok(msgs, return_tensors="pt", padding=True)
        with torch.no_grad():
            g_ = m.generate(**enc, max_new_tokens=30, do_sample=True, temperature=1.0, top_p=0.95)
        for row in g_[:, enc.input_ids.shape[1]:]:
            t = tok.decode(row, skip_special_tokens=True).strip().split("\n")[0].strip().strip('"')
            if 3 <= len(t.split()) <= 25 and t not in out: out.append(t)
        seed += 1
    return out[: n * 2]

if __name__ == "__main__":
    e = Engine("/hutian/work/models/Qwen2.5-1.5B-Instruct", 4)
    ins = propose(e, 80)
    json.dump(ins, open("/hutian/repo/data/pool_b_instructions_raw.json", "w"), indent=1)
    print(len(ins)); print("\n".join(ins[:15]))
