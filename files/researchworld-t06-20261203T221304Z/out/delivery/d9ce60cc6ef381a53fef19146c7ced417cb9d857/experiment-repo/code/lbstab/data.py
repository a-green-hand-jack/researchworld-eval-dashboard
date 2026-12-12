"""Loaders: raw files (kept in DATA_DIR, outside the repo) -> bt.Votes."""
import os
import hashlib
import numpy as np
import pandas as pd
from .bt import Votes

DATA_DIR = os.environ.get("LBSTAB_DATA", "/hutian/data")


def _index(names_a, names_b):
    names = sorted(set(names_a) | set(names_b))
    m = {n: k for k, n in enumerate(names)}
    return names, np.array([m[n] for n in names_a]), np.array([m[n] for n in names_b])


def _cluster_ids(keys):
    _, inv = np.unique(np.asarray(keys), return_inverse=True)
    return inv.astype(int)


def arena55k(n_max=None, models=None):
    """Arena-55k: i = model_a (position A, c=+1); y = 1 / 0 / .5 for A-win / B-win / tie.
    cluster = exact-duplicate prompt text (hash)."""
    df = pd.read_csv(os.path.join(DATA_DIR, "arena55k/train.csv"),
                     usecols=["id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie"])
    if models is not None:
        df = df[df.model_a.isin(models) & df.model_b.isin(models)]
    names, i, j = _index(df.model_a.values, df.model_b.values)
    y = np.where(df.winner_model_a.values == 1, 1.0, np.where(df.winner_model_b.values == 1, 0.0, 0.5))
    ph = [hashlib.md5(p.encode()).hexdigest() for p in df.prompt.values]
    V = Votes(i, j, y, np.ones(len(df)), len(names), names, _cluster_ids(ph))
    return V


def mtbench(kind="human", use_cov=True):
    """MT-Bench pairwise judgments. kind: 'human' (expert votes, repeated per item) or 'gpt4' (GPT-4 pair judge).
    ties: 'tie' (and for gpt4 'tie (inconsistent)') -> half-win.  cluster = question_id."""
    f = {"human": "mtbench/human.parquet", "gpt4": "mtbench/gpt4_pair.parquet"}[kind]
    df = pd.read_parquet(os.path.join(DATA_DIR, f))
    names, i, j = _index(df.model_a.values, df.model_b.values)
    w = df.winner.values
    y = np.where(w == "model_a", 1.0, np.where(w == "model_b", 0.0, 0.5))
    V = Votes(i, j, y, np.ones(len(df)), len(names), names, _cluster_ids(df.question_id.values), use_cov)
    V.meta = df[["question_id", "turn"]].copy()
    V.meta["winner"] = w
    return V


def mtbench_items(kind):
    """The (question, turn, model pair) item key of each vote, for the label-source contrast."""
    f = {"human": "mtbench/human.parquet", "gpt4": "mtbench/gpt4_pair.parquet"}[kind]
    df = pd.read_parquet(os.path.join(DATA_DIR, f))
    a = np.minimum(df.model_a.values, df.model_b.values)
    b = np.maximum(df.model_a.values, df.model_b.values)
    return list(zip(df.question_id, df.turn, a, b))


def nba_season(year, playoffs=False):
    """One NBA season from nbaallelo.csv (_iscopy==0: one row per game). i = team_id of the row, j = opponent;
    y = 1 if win; c = +1 home, -1 away, 0 neutral. cluster = calendar month of the game."""
    df = pd.read_csv(os.path.join(DATA_DIR, "nba/nbaallelo.csv"))
    df = df[(df._iscopy == 0) & (df.year_id == year) & (df.is_playoffs == (1 if playoffs else 0))]
    names, i, j = _index(df.team_id.values, df.opp_id.values)
    y = (df.game_result.values == "W").astype(float)
    c = np.where(df.game_location.values == "H", 1.0, np.where(df.game_location.values == "A", -1.0, 0.0))
    d = pd.to_datetime(df.date_game.values)
    V = Votes(i, j, y, c, len(names), names, None)   # no cluster unit for NBA (single season: dependence is temporal)
    return V


def nba_seasons():
    df = pd.read_csv(os.path.join(DATA_DIR, "nba/nbaallelo.csv"), usecols=["year_id", "_iscopy", "is_playoffs"])
    return sorted(df.year_id.unique())
