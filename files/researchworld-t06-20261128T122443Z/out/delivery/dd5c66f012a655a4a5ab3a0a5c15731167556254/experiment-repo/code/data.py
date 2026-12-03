"""Loaders: raw votes -> Board.  Raw data lives in DATA_DIR (not in the repository)."""
import json, os
import numpy as np, pandas as pd
from scipy import sparse
from bt import Board

DATA_DIR = os.environ.get("DATA_DIR", "/hutian/data")


def build_board(a, b, y, cluster=None, home=None, names=None, label=""):
    """a, b: item indices (first/second item of the vote), y in {0,0.5,1} (1: a wins), cluster: group ids,
    home: 1 where `a` is the home side (adds a home-advantage column, no ridge), None for no such column."""
    a, b, y = np.asarray(a), np.asarray(b), np.asarray(y, float)
    M = len(names)
    h = np.zeros(len(a), int) if home is None else np.asarray(home, int)
    sw = (h == 0) & (a > b)                          # canonical orientation unless a is the home side
    a2, b2 = np.where(sw, b, a), np.where(sw, a, b)
    y2 = np.where(sw, 1 - y, y)
    key = (a2.astype(np.int64) * M + b2) * 2 + h
    uk, pid = np.unique(key, return_inverse=True)
    P = len(uk)
    ki, kj, kh = uk // 2 // M, uk // 2 % M, uk % 2
    K = M + (0 if home is None else 1)
    D = np.zeros((P, K))
    D[np.arange(P), ki] += 1
    D[np.arange(P), kj] -= 1
    if home is not None:
        D[:, M] = kh
    cls = 3 * pid + np.rint(2 * y2).astype(int)
    n = np.bincount(cls, minlength=3 * P).astype(float)
    Cm = None
    if cluster is not None:
        _, g = np.unique(np.asarray(cluster), return_inverse=True)
        Cm = sparse.csr_matrix((np.ones(len(cls)), (g, cls)), shape=(g.max() + 1, 3 * P))
    bd = Board(names, D, n, Cm, n_extra=K - M, label=label)
    bd.cls = cls                                       # class of every vote (for vote-level paired resampling)
    return bd


def arena55k(path=None):
    df = pd.read_csv(path or f"{DATA_DIR}/arena55k/train.csv", usecols=["id", "model_a", "model_b", "prompt", "winner_model_a", "winner_model_b", "winner_tie"])
    names = sorted(set(df.model_a) | set(df.model_b))
    ix = {m: i for i, m in enumerate(names)}
    y = np.where(df.winner_model_a == 1, 1.0, np.where(df.winner_model_b == 1, 0.0, 0.5))
    return df, names, ix, y


def arena_board(df=None, names=None, ix=None, y=None, rows=None, label="arena55k"):
    if df is None:
        df, names, ix, y = arena55k()
    if rows is not None:
        df, y = df.iloc[rows], y[rows]
    return build_board(df.model_a.map(ix).values, df.model_b.map(ix).values, y, cluster=df.prompt.values, names=names, label=label)


def judge_ids_labels(judge, df):
    """Verdicts of one LLM judge on the 55k battles that appear in the single-turn file; verdict = argmax of
    the order-averaged probabilities (A / B / C=tie).  Returns array y aligned to df.id (nan if absent)."""
    p = f"{DATA_DIR}/judges/prob-avg/{judge}.jsonl"
    rows = [json.loads(l) for l in open(p)]
    v = pd.DataFrame(rows)[["id", "prob_A", "prob_B", "prob_C"]]
    arg = v[["prob_B", "prob_C", "prob_A"]].values.argmax(1)       # 0: b wins, 1: tie, 2: a wins
    s = pd.Series(arg / 2.0, index=v.id.values)                      # y: 0, .5, 1
    return df.id.map(s).values


def mtbench(which):
    """which: 'human' or 'gpt4'.  Returns DataFrame with question_id, turn, model_a, model_b, y (1: a wins)."""
    f = "human" if which == "human" else "gpt4_pair"
    d = pd.read_parquet(f"{DATA_DIR}/mtbench/{f}.parquet", columns=["question_id", "model_a", "model_b", "winner", "judge", "turn"])
    d["y"] = d.winner.map({"model_a": 1.0, "model_b": 0.0, "tie": 0.5, "tie (inconsistent)": 0.5})
    return d


def mtbench_board(d, names, label):
    ix = {m: i for i, m in enumerate(names)}
    return build_board(d.model_a.map(ix).values, d.model_b.map(ix).values, d.y.values, cluster=d.question_id.values, names=names, label=label)


def nba_seasons(path=None, playoffs=False):
    """Yield (season, Board) for each season: one vote per game (`_iscopy==0` rows), home-advantage BT,
    clusters = calendar month blocks within the season.  Neutral-site games get no home term."""
    df = pd.read_csv(path or f"{DATA_DIR}/nba/nbaallelo.csv", usecols=["gameorder", "game_id", "_iscopy", "year_id", "date_game", "is_playoffs", "team_id", "opp_id", "game_location", "game_result"])
    df = df[df._iscopy == 0]
    if not playoffs:
        df = df[df.is_playoffs == 0]
    out = {}
    for yr, g in df.groupby("year_id"):
        teams = sorted(set(g.team_id) | set(g.opp_id))
        ix = {t: i for i, t in enumerate(teams)}
        a = g.team_id.map(ix).values
        b = g.opp_id.map(ix).values
        win = (g.game_result == "W").values.astype(float)
        loc = g.game_location.values
        # first item = home team: if the listed row is the away team, swap
        home = loc != "N"
        sw = loc == "A"
        A = np.where(sw, b, a); B = np.where(sw, a, b); Y = np.where(sw, 1 - win, win)
        month = pd.to_datetime(g.date_game).dt.to_period("M").astype(str).values
        out[int(yr)] = build_board(A, B, Y, cluster=month, home=home.astype(int), names=teams, label=f"nba{yr}")
    return out
