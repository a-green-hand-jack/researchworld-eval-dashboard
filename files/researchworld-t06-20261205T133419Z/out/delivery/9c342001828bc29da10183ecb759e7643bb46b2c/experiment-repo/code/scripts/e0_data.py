"""E0: dataset statistics (Table 1 input). Writes results/e0_datasets.csv"""
import numpy as np, pandas as pd, sys
from fliplib import data, bt, registry

rows = []
def add(v, subset="", name=""):
    d, C, M = v.design(); s, N = bt.sN(C)
    pair = N.copy()
    # unordered pair totals
    key = np.minimum(d.ga, d.gb) * d.K + np.maximum(d.ga, d.gb)
    uk, inv = np.unique(key, return_inverse=True); pt = np.bincount(inv, N)
    beta = bt.fit(d, s, N, 0.1)
    rows.append(dict(dataset=name or v.label, subset=subset, n_votes=len(v), n_models=d.K, n_groups=d.G,
                     n_pairs=len(uk), pairs_ge10=int((pt >= 10).sum()), pairs_ge100=int((pt >= 100).sum()),
                     tie_share=C[:, 2].sum() / C.sum(), n_clusters=M.shape[0],
                     votes_per_cluster=len(v) / M.shape[0], min_model_votes=float(min(
                         np.bincount(v.a, minlength=d.K) + np.bincount(v.b, minlength=d.K))),
                     home_adv=float(beta[d.K]) if d.use_home else np.nan,
                     theta_sd=float(beta[:d.K].std())))

UNIT = dict(arena55k="one battle (one prompt, one pairwise preference by one anonymous user)",
            arena140k="one battle (one prompt, one preference; evaluation session = cluster)",
            mtbench_human="one expert judgment of one question-turn for one model pair",
            mtbench_gpt4="one GPT-4 judgment of one question-turn for one model pair",
            nba="one regular-season game (home team first; home advantage parameter)")
sys.path.insert(0, "code/scripts")
from payloads import NBA, MT
for name in ["arena55k", "arena140k", "arena140k:en", "arena140k:nonen"] + MT + ["nba", "nba:2006-2015"] + NBA:
    v = registry.get(name)
    add(v, name.partition(":")[2], name)
df = pd.DataFrame(rows)
df["unit_of_a_vote"] = df.dataset.str.split(":").str[0].map({"arena55k": UNIT["arena55k"], "arena140k": UNIT["arena140k"], "mt_human": UNIT["mtbench_human"], "mt_gpt4": UNIT["mtbench_gpt4"], "nba": UNIT["nba"]})
df["min_votes_rule"] = np.where(df.dataset == "arena140k", ">=100 votes per model (registry.MIN_VOTES)", "")
df["design"] = df.dataset.str.split(":").str[0].map({"arena55k": "crowd", "arena140k": "crowd", "mt_human": "expert", "mt_gpt4": "judge", "nba": "sports"})
df["role"] = np.where(df.dataset.isin(["arena55k", "arena140k"]) | df.dataset.str.contains("cat=") | df.dataset.str.match(r"nba:(\d{4})-\1$"),
                      "unit of the primary cross-design fit (no overlap with another unit)", "overlapping subset / pooled set (reported, not a unit of the primary fit)")
df.to_csv("results/e0_datasets.csv", index=False)
print(df.drop(columns=['unit_of_a_vote','min_votes_rule','role']).round(3).to_string())
