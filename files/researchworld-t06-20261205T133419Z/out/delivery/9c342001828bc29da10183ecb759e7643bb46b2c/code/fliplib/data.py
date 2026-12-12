"""Loaders: raw files in DATA_DIR -> vote tables -> cell-count designs."""
import os
import numpy as np
import pandas as pd
import scipy.sparse as sp
from .bt import Design

DATA_DIR = os.environ.get("FLIP_DATA", "/hutian/data")


class Votes:
    """Vote-level table. a,b: model indices, code: 0 first wins, 1 second wins, 2 tie."""

    def __init__(self, names, a, b, code, home=None, cluster=None, meta=None, use_home=False, label=""):
        self.names = list(names)
        self.a = np.array(a, dtype=np.int64)
        self.b = np.array(b, dtype=np.int64)
        self.code = np.array(code, dtype=np.int64)
        self.home = np.zeros(len(self.a), dtype=np.int64) if home is None else np.array(home, dtype=np.int64)
        if cluster is None:
            cluster = np.arange(len(self.a))
        _, self.cluster = np.unique(np.asarray(cluster), return_inverse=True)
        self.meta = meta if meta is not None else pd.DataFrame(index=range(len(self.a)))
        self.use_home = use_home
        self.label = label
        if not use_home:  # unordered pairs: canonical a<b
            sw = self.a > self.b
            self.a[sw], self.b[sw] = self.b[sw].copy(), self.a[sw].copy()
            self.code[sw] = np.where(self.code[sw] == 2, 2, 1 - self.code[sw])

    def __len__(self):
        return len(self.a)

    def subset(self, mask, label=None):
        """Subset of votes; models absent after the subset are dropped and reindexed."""
        mask = np.asarray(mask)
        a, b = self.a[mask], self.b[mask]
        used = np.unique(np.concatenate([a, b]))
        remap = -np.ones(len(self.names), dtype=np.int64)
        remap[used] = np.arange(len(used))
        v = Votes([self.names[i] for i in used], remap[a], remap[b], self.code[mask],
                  self.home[mask], self.cluster[mask], self.meta[mask].reset_index(drop=True)
                  if isinstance(mask, np.ndarray) and mask.dtype == bool else self.meta.iloc[mask].reset_index(drop=True),
                  self.use_home, label or self.label)
        return v

    def min_votes(self, m, label=None):
        """Eligibility rule of a leaderboard: keep only models with at least m votes (iterated, since
        dropping a model drops its votes against the others)."""
        keep = np.ones(len(self.a), bool)
        while True:
            cnt = np.bincount(np.concatenate([self.a[keep], self.b[keep]]), minlength=len(self.names))
            bad = cnt < m
            new = keep & ~bad[self.a] & ~bad[self.b]
            if (new == keep).all():
                break
            keep = new
        return self.subset(keep, label) if not keep.all() else self

    def design(self):
        """Return (Design, counts G x 3, cluster-by-cell sparse matrix)."""
        K = len(self.names)
        key = (self.a * K + self.b) * 2 + (self.home if self.use_home else 0)
        ukey, gid = np.unique(key, return_inverse=True)
        G = len(ukey)
        ga = (ukey // 2) // K
        gb = (ukey // 2) % K
        gh = (ukey % 2).astype(float)
        cell = gid * 3 + self.code
        counts = np.bincount(cell, minlength=3 * G).reshape(G, 3).astype(float)
        nc = self.cluster.max() + 1
        M = sp.csr_matrix((np.ones(len(cell)), (self.cluster, cell)), shape=(nc, 3 * G))
        d = Design(K, ga, gb, gh, self.use_home, self.names)
        return d, counts, M


def _winner_code(w):
    return np.where(w == "model_a", 0, np.where(w == "model_b", 1, 2))


def load_arena55k():
    df = pd.read_csv(f"{DATA_DIR}/arena55k.csv", usecols=["id", "model_a", "model_b", "prompt",
                                                          "winner_model_a", "winner_model_b", "winner_tie"])
    names = sorted(set(df.model_a) | set(df.model_b))
    ix = {m: i for i, m in enumerate(names)}
    code = np.where(df.winner_model_a == 1, 0, np.where(df.winner_model_b == 1, 1, 2))
    return Votes(names, df.model_a.map(ix), df.model_b.map(ix), code, cluster=df.prompt.values,
                 meta=df[["id"]].reset_index(drop=True), label="arena55k")


def load_arena140k():
    import glob
    import pyarrow.parquet as pq
    parts = [pq.read_table(f, columns=["id", "model_a", "model_b", "winner", "evaluation_session_id",
                                      "language", "timestamp", "is_code"]).to_pandas()
             for f in sorted(glob.glob(f"{DATA_DIR}/a140k/*.parquet"))]
    df = pd.concat(parts, ignore_index=True)
    names = sorted(set(df.model_a) | set(df.model_b))
    ix = {m: i for i, m in enumerate(names)}
    code = _winner_code(df.winner.values)  # tie and both_bad -> tie
    meta = df[["id", "language", "timestamp", "is_code"]].reset_index(drop=True)
    return Votes(names, df.model_a.map(ix), df.model_b.map(ix), code, cluster=df.evaluation_session_id.values,
                 meta=meta, label="arena140k")


def _mt(path, label):
    df = pd.read_parquet(path, columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
    names = sorted(set(df.model_a) | set(df.model_b))
    ix = {m: i for i, m in enumerate(names)}
    code = _winner_code(df.winner.values)  # 'tie', 'tie (inconsistent)' -> tie
    qid = df.question_id.values
    cat = pd.cut(qid, [80, 90, 100, 110, 120, 130, 140, 150, 160],
                 labels=["writing", "roleplay", "reasoning", "math", "coding", "extraction", "stem", "humanities"]).astype(str)
    meta = pd.DataFrame({"question_id": qid, "turn": df.turn.values, "category": cat, "judge": df.judge.values})
    return Votes(names, df.model_a.map(ix), df.model_b.map(ix), code, cluster=qid, meta=meta, label=label)


def load_mt_human():
    return _mt(f"{DATA_DIR}/mt_human.parquet", "mtbench_human")


def load_mt_gpt4():
    return _mt(f"{DATA_DIR}/mt_gpt4.parquet", "mtbench_gpt4")


def load_nba(playoffs=False):
    """Regular-season (or playoff) games, one row per game (the _iscopy==0 row), home team first."""
    df = pd.read_csv(f"{DATA_DIR}/nbaallelo.csv",
                     usecols=["game_id", "_iscopy", "year_id", "is_playoffs", "fran_id", "opp_fran",
                              "game_location", "game_result", "pts", "opp_pts", "date_game"])
    df = df[df["_iscopy"] == 0]
    df = df[df.is_playoffs == (1 if playoffs else 0)]
    # orient so the first side is the home team; neutral-site games (N) are dropped
    df = df[df.game_location.isin(["H", "A"])]
    home = np.where(df.game_location == "H", df.fran_id, df.opp_fran)
    away = np.where(df.game_location == "H", df.opp_fran, df.fran_id)
    res = np.where(df.game_location == "H", df.game_result == "W", df.game_result == "L")
    names = sorted(set(home) | set(away))
    ix = {m: i for i, m in enumerate(names)}
    meta = pd.DataFrame({"year": df.year_id.values, "game_id": df.game_id.values})
    return Votes(names, pd.Series(home).map(ix), pd.Series(away).map(ix), np.where(res, 0, 1),
                 home=np.ones(len(df), dtype=np.int64), cluster=df.game_id.values, meta=meta,
                 use_home=True, label="nba_playoffs" if playoffs else "nba")
