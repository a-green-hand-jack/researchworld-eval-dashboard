"""Loaders: raw files in $BT_DATA (default /hutian/data) -> BT problems plus per-vote cluster ids.

Each loader returns a `Votes` object holding one row per vote (item i, item j, hf, outcome,
cluster); `Votes.problem()` aggregates it into class counts.  Outcome codes: 0 = first item
wins, 1 = second item wins, 2 = tie.
"""
import os
import numpy as np
import pandas as pd
from btlib import Problem

DATA = os.environ.get("BT_DATA", "/hutian/data")


class Votes:
    def __init__(self, i, j, y, cluster, items, hf=None, meta=None):
        self.i = np.asarray(i); self.j = np.asarray(j); self.y = np.asarray(y)
        self.cluster = np.asarray(cluster); self.items = list(items)
        self.hf = None if hf is None else np.asarray(hf, float)
        self.meta = meta or {}
        # canonical order i<j unless a home flag fixes orientation
        if self.hf is None:
            sw = self.i > self.j
            self.i, self.j = np.where(sw, self.j, self.i), np.where(sw, self.i, self.j)
            self.y = np.where(sw & (self.y < 2), 1 - self.y, self.y)
        self.n = len(self.y)
        key = (self.i * len(self.items) + self.j) * 2 + (0 if self.hf is None else self.hf.astype(int))
        self.ukey, self.cls = np.unique(key, return_inverse=True)
        self.K = len(self.ukey)

    def counts(self, w=None, mask=None):
        """Class counts (K,3); w = per-vote integer weights (bootstrap), mask = boolean subset."""
        w = np.ones(self.n) if w is None else w
        if mask is not None: w = w * mask
        C = np.zeros((self.K, 3))
        np.add.at(C, (self.cls, self.y), w)
        return C

    def problem(self, tie="half", w=None, mask=None):
        C = self.counts(w, mask)
        d = len(self.items)
        first = np.zeros(self.K, int); first[self.cls] = np.arange(self.n)
        I = self.i[first]; J = self.j[first]
        HF = None if self.hf is None else self.hf[first]
        return Problem(I, J, C, d, HF=HF, tie=tie, names=self.items)

    def subset(self, mask):
        v = Votes.__new__(Votes)
        keep = np.asarray(mask)
        used = np.unique(np.r_[self.i[keep], self.j[keep]])
        remap = -np.ones(len(self.items), int); remap[used] = np.arange(len(used))
        return Votes(remap[self.i[keep]], remap[self.j[keep]], self.y[keep], self.cluster[keep],
                     [self.items[u] for u in used], None if self.hf is None else self.hf[keep],
                     dict(self.meta))


def _encode(a, b):
    items = sorted(set(a) | set(b))
    ix = {m: n for n, m in enumerate(items)}
    return np.array([ix[x] for x in a]), np.array([ix[x] for x in b]), items


def arena55k():
    d = pd.read_csv(f"{DATA}/arena55k.csv", usecols=["id", "model_a", "model_b", "prompt",
                                                    "winner_model_a", "winner_model_b", "winner_tie"])
    i, j, items = _encode(d.model_a, d.model_b)
    y = np.where(d.winner_model_a == 1, 0, np.where(d.winner_model_b == 1, 1, 2))
    cl = pd.factorize(d.prompt)[0]       # identical prompt text = one cluster (no user id in the data)
    return Votes(i, j, y, cl, items, meta=dict(name="arena55k", design="crowd"))


def mtbench_human(turn=None):
    d = pd.read_parquet(f"{DATA}/mt_human.parquet", columns=["question_id", "model_a", "model_b",
                                                           "winner", "judge", "turn"])
    if turn: d = d[d.turn == turn]
    i, j, items = _encode(d.model_a, d.model_b)
    y = d.winner.map({"model_a": 0, "model_b": 1, "tie": 2}).values
    v = Votes(i, j, y, d.question_id.values, items, meta=dict(name="mtbench_human", design="expert"))
    v.meta["key"] = list(zip(d.question_id, d.turn, d.model_a, d.model_b))
    v.meta["judge"] = d.judge.values
    return v


def mtbench_gpt4(turn=None):
    d = pd.read_parquet(f"{DATA}/mt_gpt4.parquet", columns=["question_id", "model_a", "model_b",
                                                          "winner", "turn"])
    if turn: d = d[d.turn == turn]
    i, j, items = _encode(d.model_a, d.model_b)
    y = d.winner.map({"model_a": 0, "model_b": 1, "tie": 2, "tie (inconsistent)": 2}).values
    v = Votes(i, j, y, d.question_id.values, items, meta=dict(name="mtbench_gpt4", design="model-judge"))
    v.meta["key"] = list(zip(d.question_id, d.turn, d.model_a, d.model_b))
    return v


def nba_seasons(first=None, last=None):
    """Regular-season games, one per game (_iscopy==0), franchise ids, home = team playing at home.
    Returns {season: Votes}.  y: 0 = home team wins, 1 = away team wins (no ties).  Neutral-site
    games (hf=0) keep the listed order and carry no home term."""
    d = pd.read_csv(f"{DATA}/nbaallelo.csv", usecols=["year_id", "date_game", "is_playoffs", "_iscopy",
                                                      "fran_id", "opp_fran", "game_location", "game_result"])
    d = d[(d._iscopy == 0) & (d.is_playoffs == 0)]
    out = {}
    for yr, g in d.groupby("year_id"):
        if (first and yr < first) or (last and yr > last): continue
        home = np.where(g.game_location == "A", g.opp_fran, g.fran_id)
        away = np.where(g.game_location == "A", g.fran_id, g.opp_fran)
        res = g.game_result.values
        # winner is `fran_id` if W
        winner_is_row = res == "W"
        row_is_home = (g.game_location != "A").values
        home_wins = np.where(winner_is_row, row_is_home, ~row_is_home)
        y = np.where(home_wins, 0, 1)
        hf = (g.game_location != "N").astype(float).values
        i, j, items = _encode(home, away)
        out[int(yr)] = Votes(i, j, y, pd.factorize(g.date_game)[0], items, hf=hf,
                             meta=dict(name=f"nba{yr}", design="sports", season=int(yr)))
    return out
