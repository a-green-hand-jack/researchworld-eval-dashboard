"""Facts about each dataset used (battles, items, clusters, tie rate, sha256) -> results/raw/dataset_facts.csv.  usage: dataset_facts.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from lbstab import data, replicates as R

D = data.DATA
rows = []
def add(**kw): rows.append(kw)

ds = data.arena55k()
add(dataset="arena-55k", label="human", design="crowd", file="arena55k/train.csv", sha256=data.sha256(f"{D}/arena55k/train.csv"),
    n_battles=ds.n, n_items=ds.design.m, n_clusters=len(np.unique(ds.cluster)), cluster_is="prompt", tie_rate=float((ds.y == 1).mean()),
    n_cells=ds.C, n_components=ds.n_components)
jh, jj, _ = data.arena_judge("Meta-Llama-3-70B-Instruct")
add(dataset="arena-55k single-turn subset", label="human", design="crowd", file="judges/train.single-turn.json", sha256=data.sha256(f"{D}/judges/train.single-turn.json"),
    n_battles=jh.n, n_items=jh.design.m, n_clusters=len(np.unique(jh.cluster)), cluster_is="prompt", tie_rate=float((jh.y == 1).mean()), n_cells=jh.C, n_components=jh.n_components)
for j in ["Meta-Llama-3-70B-Instruct", "Qwen2-72B-Instruct", "Athene-70B", "Mixtral-8x7B-Instruct-v0.1", "Meta-Llama-3-8B", "Mistral-7B-Instruct-v0.2"]:
    try:
        a, b, (aa, bb, yh, yp, cl, it) = data.arena_judge(j)
    except Exception as e:
        print("skip", j, e); continue
    f = f"judges/llm-judges-prob-avg/{j}.jsonl"
    add(dataset="arena-55k single-turn subset", label=f"judge:{j}", design="llm_judge", file=f, sha256=data.sha256(f"{D}/{f}"), n_battles=b.n, n_items=b.design.m,
        n_clusters=len(np.unique(b.cluster)), cluster_is="prompt", tie_rate=float((b.y == 1).mean()), n_cells=b.C, n_components=b.n_components, agree_with_human=float((yh == yp).mean()))
Hh, Gg, items = data.mtbench_keyed()
for nm, T, f in (("human", Hh, "human.parquet"), ("gpt4", Gg, "gpt4_pair.parquet")):
    add(dataset="mt-bench", label=nm, design="expert" if nm == "human" else "llm_judge", file=f"mtbench/{f}", sha256=data.sha256(f"{D}/mtbench/{f}"), n_battles=len(T), n_items=len(items),
        n_clusters=T.q.nunique(), cluster_is="question", tie_rate=float((T.y == 1).mean()), n_keys=T.key.nunique())
hk = Hh.drop_duplicates("key"); common = set(Hh.key) & set(Gg.key)
add(dataset="mt-bench", label="human, keys also judged by GPT-4", design="expert", file="mtbench/human.parquet", sha256="", n_battles=int(Hh.key.isin(common).sum()), n_items=len(items),
    n_clusters=Hh[Hh.key.isin(common)].q.nunique(), cluster_is="question", tie_rate=float((Hh[Hh.key.isin(common)].y == 1).mean()), n_keys=len(common))
S = R.nba_seasons(20)
nb = pd.DataFrame([dict(year=y, n=d.n, m=d.design.m, comps=d.n_components) for y, d in S.items()])
add(dataset="nba-elo (NBA regular seasons 1977-2015)", label="outcome", design="sports", file="nba/nbaallelo.csv", sha256=data.sha256(f"{D}/nba/nbaallelo.csv"), n_battles=int(nb.n.sum()), n_items=int(nb.m.max()),
    n_clusters=int(nb.n.sum()), cluster_is="game", tie_rate=0.0, n_seasons=len(nb), n_per_season_min=int(nb.n.min()), n_per_season_max=int(nb.n.max()), n_per_season_median=float(nb.n.median()),
    items_per_season_min=int(nb.m.min()), items_per_season_max=int(nb.m.max()), items_per_season_median=float(nb.m.median()), n_components=int(nb.comps.max()))
pd.DataFrame(rows).to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw", "dataset_facts.csv"), index=False)
print(pd.DataFrame(rows).T.to_string())
