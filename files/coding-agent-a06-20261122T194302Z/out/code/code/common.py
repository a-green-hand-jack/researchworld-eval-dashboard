"""Shared definitions: prompt configuration space, data loading, tokenisation."""
import numpy as np, pandas as pd, torch
LET = "ABCDEFGHIJ"
DATA = "/work/data/mmlu_pro/data/"
HEADER = "Answer the following multiple-choice questions by giving the letter of the correct option.\n\n"
INSTR = ["", "Choose the single best option.", "Think carefully before answering.",
         "Only one option is correct.", "Respond with the letter of the correct option only.",
         "Eliminate options that are clearly wrong, then choose the best remaining one.",
         "You are an expert in this subject. Answer accurately.",
         "Be careful: some options are plausible but incorrect.",
         "If unsure, pick the most likely answer.", "Consider each option in turn.",
         "Answer with a single letter from A to J.",
         "Use your knowledge of the topic to select the correct option."]
LEAD = ["Answer:", "The correct option is:", "Final answer (letter):"]
N_DEMO_SETS = 5      # d=0 zero-shot, d=1..4 random 3-shot subsets of the 70 validation questions
DEMO_SEED = 12345
POOL_SEED = 2024
MAXTOK = 400         # eligibility filter: question block <= 400 tokens

def load():
    te = pd.read_parquet(DATA + "test-00000-of-00001.parquet")
    va = pd.read_parquet(DATA + "validation-00000-of-00001.parquet")
    return te, va

def qblock(r):
    return "Question: " + r.question + "\nOptions:\n" + "\n".join(f"{LET[i]}. {o}" for i, o in enumerate(r.options))

def demo_sets(va):
    rng = np.random.RandomState(DEMO_SEED)
    sets = [[]] + [sorted(rng.choice(len(va), 3, replace=False).tolist()) for _ in range(N_DEMO_SETS - 1)]
    return sets

def demo_text(va, idx):
    s = HEADER
    for i in idx:
        r = va.iloc[i]
        s += qblock(r) + f"\nAnswer: {LET[r.answer_index]}\n\n"
    return s

INSTR_USED = [0, 1, 2, 4, 6, 7]      # indices into INSTR actually used (6 instructions)
NS = len(INSTR_USED) * len(LEAD)     # 18 suffixes per demo set

def suffix_texts():
    """18 suffixes, index s = instr*3 + lead"""
    out = []
    for ins in [INSTR[i] for i in INSTR_USED]:
        for ld in LEAD:
            out.append("\n" + (ins + "\n" if ins else "") + ld)
    return out

def config_table():
    rows = []
    for d in range(N_DEMO_SETS):
        for s in range(NS):
            rows.append((d, s // 3, s % 3))
    return pd.DataFrame(rows, columns=["demo", "instr", "lead"])   # config id = d*18+s

def pool_order(te, tok):
    """Fixed random permutation of eligible test questions."""
    L = np.array([len(tok(qblock(r)).input_ids) for r in te.itertuples()])
    elig = np.where(L <= MAXTOK)[0]
    rng = np.random.RandomState(POOL_SEED)
    return rng.permutation(elig), L
