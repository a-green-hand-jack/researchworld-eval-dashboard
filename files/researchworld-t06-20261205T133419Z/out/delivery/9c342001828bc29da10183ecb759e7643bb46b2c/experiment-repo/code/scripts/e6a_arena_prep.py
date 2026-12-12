"""E6a-ii data: Arena-55k battles that the potsawee/chatbot-arena-llm-judges data cover (49,938 single-turn battles), with the crowd
label and the label of each of the 17 LLM judges (`winner_pred` of `llm-judges-prob-avg`, the verdict from the two presentation orders' averaged probabilities;
it is the argmax of prob_A/prob_B/prob_C except for exact A=B ties, which it calls a tie).  Raw files: $FLIP_DATA/arena55k.csv and $FLIP_DATA/potsawee/{train.single-turn.json, judges/<judge>.jsonl}
(HF commit 638a7e3be3078e55d2eb0b789d34749747822c49; the dataset declares no licence, see results/README.md).
Writes $FLIP_CACHE/arena55k_judges.parquet (one row per battle: id, model_a, model_b, prompt cluster, crowd, <judge> columns; code 0 = A wins, 1 = B wins, 2 = tie)."""
import glob, json, os
import numpy as np, pandas as pd
from fliplib import data

D = data.DATA_DIR
out = os.environ.get("FLIP_CACHE", "votes_cache")
os.makedirs(out, exist_ok=True)
df = pd.read_csv(f"{D}/arena55k.csv", usecols=["id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie"])
df["crowd"] = np.where(df.winner_model_a == 1, 0, np.where(df.winner_model_b == 1, 1, 2))
df["cluster"] = pd.factorize(df.prompt)[0]
pj = pd.DataFrame(json.load(open(f"{D}/potsawee/train.single-turn.json"))).set_index("id")
pj["pcrowd"] = np.where(pj.winner_model_a == 1, 0, np.where(pj.winner_model_b == 1, 1, 2))
df = df[df.id.isin(pj.index)].reset_index(drop=True)
assert (pj.loc[df.id, "pcrowd"].values == df.crowd.values).all() and (pj.loc[df.id, "model_a"].values == df.model_a.values).all(), "potsawee crowd labels differ from Arena-55k"
print("battles in both:", len(df), "of", len(pj), "potsawee and 57477 Arena-55k")
code = {"A": 0, "B": 1, "C": 2}
for f in sorted(glob.glob(f"{D}/potsawee/judges/*.jsonl")):
    j = pd.read_json(f, lines=True).drop_duplicates("id").set_index("id")
    name = os.path.basename(f)[:-6]
    assert j.llm_judge.iloc[0] == name and len(j) == len(pj)
    pred = j.loc[df.id, "winner_pred"].map({"A": 0, "B": 1, "tie": 2}).values
    assert not np.isnan(pred.astype(float)).any()
    df[name] = pred
df.drop(columns=["prompt", "winner_model_a", "winner_model_b", "winner_tie"]).to_parquet(f"{out}/arena55k_judges.parquet")
print(df.drop(columns=["prompt"]).shape, [c for c in df.columns if c not in ("id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie", "crowd", "cluster")])
