"""Prompt-configuration grid: 6 instructions (of the 8 defined; the last two are unused) x 8 demonstration sets = 48 configurations."""
import numpy as np, pandas as pd
from engine import fmt_question

INSTRUCTIONS = [
    "",
    "The following are multiple choice questions. Answer with the letter of the correct option.",
    "You are an expert in the subject of each question. Think carefully and select the single best answer. Respond with only the letter of your answer.",
    "Each question below has up to ten options labelled A to J, and exactly one of them is correct. Choose the correct option and output its letter.",
    "Read the question and all options. Rule out options that are clearly wrong, then give the letter of the best remaining option.",
    "Answer the exam question. Output format: a single capital letter.",
    "You are a careful graduate-level examiner answering difficult multi-subject exam questions. Give the letter of the correct choice and nothing else.",
    "Task: multiple-choice question answering across many academic and professional subjects. Be precise and answer with the correct letter.",
]
N_INSTR = 6   # instructions used in the grid: INSTRUCTIONS[:6]
# number of demonstrations in demo sets 1..7 (set 0 = zero-shot)
DEMO_K = [0, 1, 2, 3, 3, 4, 5, 5]
DEMO_SEED = 7

def demo_pool():
    return pd.read_parquet("/work/data/mmlu_pro/data/validation-00000-of-00001.parquet")

def demo_sets():
    v = demo_pool(); rng = np.random.default_rng(DEMO_SEED)
    sets = []
    for k in DEMO_K:
        idx = rng.choice(len(v), size=k, replace=False).tolist() if k else []
        sets.append(idx)
    return sets

def prefix_text(i, d, _v=None, _sets=None):
    v = _v if _v is not None else demo_pool(); sets = _sets if _sets is not None else demo_sets()
    demo = "".join(fmt_question(v.iloc[j].question, list(v.iloc[j].options)) + f"Answer: {v.iloc[j].answer}\n\n" for j in sets[d])
    ins = INSTRUCTIONS[i]
    return (ins + "\n\n" if ins else "") + demo

def config_id(i, d): return i * 8 + d
