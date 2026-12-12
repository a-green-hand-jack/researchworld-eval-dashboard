"""Anchor for the label-noise rate: disagreement of MT-Bench human labels with GPT-4 labels and with each other
(same question, turn, model pair).  Writes results/e5_anchor.json"""
import json, numpy as np, pandas as pd
from fliplib import data
import itertools
h = pd.read_parquet(f"{data.DATA_DIR}/mt_human.parquet", columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
g = pd.read_parquet(f"{data.DATA_DIR}/mt_gpt4.parquet", columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
def lab(df):
    sw = df.model_a > df.model_b
    w = df.winner.str.startswith("tie").map({True: "tie", False: None})
    first = np.where(sw, df.model_b, df.model_a)
    win = np.where(df.winner == "model_a", df.model_a, np.where(df.winner == "model_b", df.model_b, "tie"))
    out = df[["question_id", "turn"]].copy()
    out["p1"] = np.minimum(df.model_a, df.model_b); out["p2"] = np.maximum(df.model_a, df.model_b)
    out["lab"] = win
    return out
H, Gp = lab(h), lab(g)
key = ["question_id", "turn", "p1", "p2"]
m = H.merge(Gp, on=key, suffixes=("_h", "_g"))
res = dict(n_human=len(H), n_matched_with_gpt4=len(m), human_vs_gpt4_disagreement=float((m.lab_h != m.lab_g).mean()),
           human_vs_gpt4_disagreement_excl_tie_either=float((m.lab_h != m.lab_g)[(m.lab_h != "tie") & (m.lab_g != "tie")].mean()))
# human-human: all pairs of judges on the same item
dis = tot = 0
for _, grp in H.groupby(key):
    l = grp.lab.values
    for x, y in itertools.combinations(l, 2):
        tot += 1; dis += x != y
res["human_human_pairs"] = tot; res["human_vs_human_disagreement"] = dis / tot
print(res); json.dump(res, open("results/e5_anchor.json", "w"), indent=1)
