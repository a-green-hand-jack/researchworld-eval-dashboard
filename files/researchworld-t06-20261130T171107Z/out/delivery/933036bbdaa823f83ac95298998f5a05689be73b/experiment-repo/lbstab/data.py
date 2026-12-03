"""Datasets as vote tables on a Design (cells = item pairs, optionally with a home term)."""
import hashlib
import numpy as np
import pandas as pd
from . import bt

DATA = "/hutian/data"


class Dataset:
    """items; design (cell rows); per-vote cell index, outcome code (0,1,2 = y 0,1/2,1), cluster id."""

    def __init__(self, name, items, design, cell, y, cluster, meta=None):
        self.name, self.items, self.design = name, items, design
        self.cell, self.y, self.cluster = np.asarray(cell), np.asarray(y), np.asarray(cluster)
        self.meta = meta or {}
        self.n = len(self.cell)
        self.C = design.X.shape[0]
        # connectivity of the comparison graph (a disconnected graph makes relative scores unidentified)
        m = design.m
        X = design.X[:, :m]
        r, c = np.where(X > 0)[1], np.where(X < 0)[1]
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        A = coo_matrix((np.ones(len(r)), (r, c)), shape=(m, m))
        self.n_components = connected_components(A, directed=False)[0]

    def counts(self, w=None):
        c = np.bincount(self.cell * 3 + self.y, weights=w, minlength=self.C * 3)
        return c.reshape(self.C, 3)

    def subset(self, idx, name=None):
        """Restrict to votes `idx`, dropping items without votes and empty cells; returns new Dataset."""
        return build(name or self.name, self._pairs()[0][idx], self._pairs()[1][idx], self.y[idx], self.cluster[idx],
                     home=self._home()[idx] if self.design.p > self.design.m else None, items_all=self.items)

    def _pairs(self):
        if not hasattr(self, "_pa"):
            X = self.design.X[:, :self.design.m]
            a = np.argmax(X, 1); b = np.argmin(X, 1)
            self._pa = (a[self.cell], b[self.cell])
        return self._pa

    def _home(self):
        return self.design.X[self.cell, self.design.m] if self.design.p > self.design.m else None


def build(name, a, b, y, cluster, home=None, items_all=None, meta=None):
    """a, b: item indices (into items_all) of the two sides; y outcome code for side a (0 loss,1 tie,2 win).
    home: None (no home term) or array in {1: a is home, -1: b is home, 0: neutral}."""
    a, b, y, cluster = map(np.asarray, (a, b, y, cluster))
    used = np.unique(np.concatenate([a, b]))
    remap = -np.ones(len(items_all), int); remap[used] = np.arange(len(used))
    items = [items_all[i] for i in used]
    a2, b2 = remap[a], remap[b]
    m = len(items)
    if home is None:
        lo, hi = np.minimum(a2, b2), np.maximum(a2, b2)
        yy = np.where(a2 < b2, y, 2 - y)
        key = lo * m + hi
        uk, cell = np.unique(key, return_inverse=True)
        X = np.zeros((len(uk), m))
        X[np.arange(len(uk)), uk // m] = 1; X[np.arange(len(uk)), uk % m] = -1
        return Dataset(name, items, bt.Design(X, m, items), cell, yy, cluster, meta)
    home = np.asarray(home)
    # orient so the first side is home (neutral: lower index first, no home term)
    swap = home == -1
    h_item = np.where(swap, b2, a2); o_item = np.where(swap, a2, b2)
    yy = np.where(swap, 2 - y, y)
    neutral = home == 0
    first = np.where(neutral, np.minimum(a2, b2), h_item)
    second = np.where(neutral, np.maximum(a2, b2), o_item)
    yy = np.where(neutral & (a2 > b2), 2 - y, yy)
    key = (first * m + second) * 2 + (~neutral).astype(int)
    uk, cell = np.unique(key, return_inverse=True)
    X = np.zeros((len(uk), m + 1))
    rr = np.arange(len(uk))
    X[rr, (uk // 2) // m] = 1; X[rr, (uk // 2) % m] = -1; X[rr, m] = (uk % 2)
    return Dataset(name, items, bt.Design(X, m, items), cell, yy, cluster, meta)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


# ---------------- Arena-55k (human) and LLM-judge relabelling ----------------
def arena55k_raw():
    df = pd.read_csv(f"{DATA}/arena55k/train.csv", usecols=["id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie"])
    y = np.where(df.winner_model_a == 1, 2, np.where(df.winner_model_b == 1, 0, 1))
    return df, y


def arena55k(label="human"):
    df, y = arena55k_raw()
    items = sorted(set(df.model_a) | set(df.model_b))
    ix = {m: i for i, m in enumerate(items)}
    clus = pd.factorize(df.prompt)[0]
    return build("arena55k-human", df.model_a.map(ix).values, df.model_b.map(ix).values, y, clus, items_all=items)


def arena_judge(judge="Meta-Llama-3-70B-Instruct"):
    """Single-turn Arena battles (potsawee subset) with human labels and the judge's labels (same battles)."""
    import json
    d = json.load(open(f"{DATA}/judges/train.single-turn.json"))
    df = pd.DataFrame({"id": [int(x["id"]) for x in d], "model_a": [x["model_a"] for x in d], "model_b": [x["model_b"] for x in d],
                       "q": [x["question"] for x in d], "wa": [int(x["winner_model_a"]) for x in d], "wb": [int(x["winner_model_b"]) for x in d]})
    yh = np.where(df.wa == 1, 2, np.where(df.wb == 1, 0, 1))
    jd = pd.read_json(f"{DATA}/judges/llm-judges-prob-avg/{judge}.jsonl", lines=True).set_index("id")
    pred = jd.loc[df.id.values, "winner_pred"].map({"A": 2, "B": 0, "C": 1, "tie": 1}).values.astype(int)
    items = sorted(set(df.model_a) | set(df.model_b)); ix = {m: i for i, m in enumerate(items)}
    clus = pd.factorize(df.q)[0]
    a, b = df.model_a.map(ix).values, df.model_b.map(ix).values
    return (build("arena-sub-human", a, b, yh, clus, items_all=items),
            build(f"arena-sub-judge:{judge}", a, b, pred, clus, items_all=items), (a, b, yh, pred, clus, items))


# ---------------- MT-Bench ----------------
def mtbench():
    h = pd.read_parquet(f"{DATA}/mtbench/human.parquet", columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
    g = pd.read_parquet(f"{DATA}/mtbench/gpt4_pair.parquet", columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
    return h, g


def mt_y(w):
    return np.where(w == "model_a", 2, np.where(w == "model_b", 0, 1))


def mtbench_keyed():
    """Per (question, turn, unordered model pair) key: human votes (many) and the GPT-4 verdict (one)."""
    h, g = mtbench()
    items = sorted(set(h.model_a) | set(h.model_b)); ix = {m: i for i, m in enumerate(items)}
    def prep(df):
        a, b = df.model_a.map(ix).values, df.model_b.map(ix).values
        y = mt_y(df.winner.values)
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        y = np.where(a < b, y, 2 - y)
        key = df.question_id.astype(str) + "|" + df.turn.astype(str) + "|" + lo.astype(str) + "-" + hi.astype(str)
        return pd.DataFrame({"key": key.values, "q": df.question_id.values, "lo": lo, "hi": hi, "y": y, "turn": df.turn.values}), None
    H, _ = prep(h); G, _ = prep(g)
    return H, G, items
