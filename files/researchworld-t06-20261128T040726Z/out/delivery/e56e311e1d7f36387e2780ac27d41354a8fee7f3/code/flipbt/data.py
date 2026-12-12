"""Dataset loaders and the per-dataset conventions (see ANALYSIS_PLAN.md).

Every loader returns `Battles`: one row per comparison with entity indices
(a, b), outcome level index y in {0: a loses, 1: tie, 2: a wins}, and optional
group labels.  `build(battles, tie)` aggregates to classes for the model.
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .bt import Design

DATA = os.environ.get("FLIPBT_DATA", "/hutian/data")


@dataclass
class Battles:
    names: list[str]
    a: np.ndarray            # entity index of the first-listed side
    b: np.ndarray
    y: np.ndarray            # 0 a loses, 1 tie, 2 a wins
    home: bool = False       # first-listed side is the home side; fit a home-advantage parameter
    group: np.ndarray | None = None  # e.g. question id (clustering / dedup)
    meta: dict = field(default_factory=dict)

    def __len__(self):
        return len(self.y)

    def take(self, idx):
        return Battles(self.names, self.a[idx], self.b[idx], self.y[idx], self.home,
                       None if self.group is None else self.group[idx], self.meta)


def _canon(names_a, names_b, y):
    """Canonical orientation a<b (by name order) so classes are unordered pairs."""
    names = sorted(set(names_a) | set(names_b))
    ix = {n: i for i, n in enumerate(names)}
    a = np.array([ix[n] for n in names_a]); b = np.array([ix[n] for n in names_b]); y = np.asarray(y).copy()
    sw = a > b
    a2 = np.where(sw, b, a); b2 = np.where(sw, a, b); y2 = np.where(sw, 2 - y, y)
    return names, a2, b2, y2


def load_arena55k(dedup_prompt: bool = False) -> Battles:
    d = pd.read_csv(f"{DATA}/arena55k/train.csv", usecols=["id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie"])
    if dedup_prompt:
        d = d.drop_duplicates("prompt", keep="first")
    grp = pd.factorize(d.prompt)[0]
    y = np.where(d.winner_model_a == 1, 2, np.where(d.winner_model_b == 1, 0, 1))
    names, a, b, y = _canon(d.model_a.tolist(), d.model_b.tolist(), y)
    return Battles(names, a, b, y, group=grp, meta=dict(dataset="arena55k", dedup_prompt=dedup_prompt))


def _mt_path(prefix):
    return glob.glob(f"{DATA}/mtbench/{prefix}*.parquet")[0]


def load_mtbench(judge: str = "human", matched: bool = True, one_per_unit: bool = False, seed: int = 0) -> Battles:
    """MT-Bench pairwise judgments.  judge: 'human' (expert) or 'gpt4'.
    A *unit* is (question, turn, unordered model pair).  matched=True keeps only
    units present in both the human and the GPT-4 file.  GPT-4 labels 'tie' and
    'tie (inconsistent)' (disagreement under swapped order) are both ties.
    one_per_unit=True keeps one randomly chosen human judgment per unit."""
    h = pd.read_parquet(_mt_path("human"))
    g = pd.read_parquet(_mt_path("gpt4_pair"))

    def unit(d):
        lo = np.minimum(d.model_a, d.model_b); hi = np.maximum(d.model_a, d.model_b)
        return d.question_id.astype(str) + "|" + d.turn.astype(str) + "|" + lo + "|" + hi

    h = h.assign(unit=unit(h)); g = g.assign(unit=unit(g))
    d = h if judge == "human" else g
    if matched:
        d = d[d.unit.isin(set(h.unit) & set(g.unit))]
    if one_per_unit:
        d = d.sample(frac=1.0, random_state=seed).drop_duplicates("unit")
    y = np.where(d.winner == "model_a", 2, np.where(d.winner == "model_b", 0, 1))
    names, a, b, y = _canon(d.model_a.tolist(), d.model_b.tolist(), y)
    return Battles(names, a, b, y, group=d.question_id.to_numpy(),
                   meta=dict(dataset=f"mtbench-{judge}", matched=matched, one_per_unit=one_per_unit))


def load_nba(playoffs: bool = False) -> dict[int, Battles]:
    """NBA games per season (regular season by default).  One row per game
    (`_iscopy == 0`), first-listed side = home team, so the model carries a
    home-advantage parameter.  Neutral-site games (game_location == 'N') are
    dropped (19 games).  No ties."""
    d = pd.read_csv(f"{DATA}/nba/nbaallelo.csv", usecols=["year_id", "_iscopy", "lg_id", "is_playoffs", "team_id", "opp_id", "game_location", "game_result", "fran_id"])
    # lg_id == "NBA" only: the file also holds ABA games (1968-76), a separate, disconnected comparison graph
    d = d[(d._iscopy == 0) & (d.game_location == "H") & (d.lg_id == "NBA")]
    if not playoffs:
        d = d[d.is_playoffs == 0]
    out = {}
    for yr, s in d.groupby("year_id"):
        # team identity within a season: team_id (franchise abbreviations vary across seasons, constant within)
        names = sorted(set(s.team_id) | set(s.opp_id))
        ix = {n: i for i, n in enumerate(names)}
        a = s.team_id.map(ix).to_numpy(); b = s.opp_id.map(ix).to_numpy()
        y = np.where(s.game_result == "W", 2, 0)
        out[int(yr)] = Battles(names, a, b, y, home=True, meta=dict(dataset="nba", season=int(yr)))
    return out


def build(bt: Battles, tie: str = "half", home: bool | None = None, weights: np.ndarray | None = None) -> tuple[Design, np.ndarray]:
    """Aggregate to classes.  tie: 'half' (tie = 1/2 win, Arena convention) or
    'drop' (ties removed).  Returns (design, cnt) with cnt[c, l] = number of
    comparisons of class c at level l (levels [0, .5, 1] or [0, 1])."""
    K = len(bt.names)
    use_home = bt.home if home is None else home
    y = bt.y
    a, b = bt.a, bt.b
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    if tie == "drop":
        keep = y != 1
        a, b, y, w = a[keep], b[keep], y[keep], w[keep]
        yl = (y == 2).astype(int)
        levels = np.array([0.0, 1.0]); L = 2
    else:
        yl = y
        levels = np.array([0.0, 0.5, 1.0]); L = 3
    # Home-advantage designs keep orientation (a = home side); BT-only designs
    # are already canonical (a < b) from the loader.
    key = a * K + b
    uk, inv = np.unique(key, return_inverse=True)
    cnt = np.zeros((len(uk), L))
    np.add.at(cnt, (inv, yl), w)
    ca, cb = uk // K, uk % K
    X = np.zeros((len(uk), K + (1 if use_home else 0)))
    X[np.arange(len(uk)), ca] += 1.0
    X[np.arange(len(uk)), cb] -= 1.0
    if use_home:
        X[:, K] = 1.0
    des = Design(X, K, bt.names, levels, extras=["home"] if use_home else [])
    des.ca, des.cb = ca, cb
    return des, cnt


def summarize(bt: Battles, des: Design, cnt: np.ndarray) -> dict:
    """Table-1 style card (what a number is computed on)."""
    n_c = cnt.sum(1)
    K = len(bt.names)
    pairs_possible = K * (K - 1) / 2
    per_model = np.bincount(des.ca, weights=n_c, minlength=K) + np.bincount(des.cb, weights=n_c, minlength=K)
    return dict(N=int(n_c.sum()), K=K, density=float(len(n_c) / pairs_possible),
                tie_rate=float(cnt[:, 1].sum() / n_c.sum()) if cnt.shape[1] == 3 else 0.0,
                min_model_n=int(per_model.min()), median_model_n=float(np.median(per_model)), max_model_n=int(per_model.max()))
