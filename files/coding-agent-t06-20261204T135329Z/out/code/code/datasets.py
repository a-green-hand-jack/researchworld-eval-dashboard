"""Snapshot preprocessing, with no prompt/response or personal-identifier analysis."""
from pathlib import Path
import numpy as np
import pandas as pd
from bt import from_rows
from download import ROOT

DATA = ROOT / 'data'


def arena(ties=False):
    y = pd.read_csv(DATA/'arena.csv', usecols=['id', 'model_a', 'model_b', 'winner_model_a', 'winner_model_b', 'winner_tie'])
    assert not y.id.duplicated().any() and not y.isna().any().any()
    assert (y[['winner_model_a','winner_model_b','winner_tie']].sum(axis=1) == 1).all()
    assert (y.model_a != y.model_b).all()
    if not ties:
        y = y.loc[y.winner_tie == 0]
    return from_rows(y.model_a, y.model_b, (y.winner_model_a + .5*y.winner_tie).to_numpy())


def nba(year=2014, home=True):
    d = pd.read_csv(DATA/'nba.csv', usecols=['lg_id', '_iscopy', 'is_playoffs', 'year_id', 'game_id', 'team_id', 'opp_id', 'game_result','game_location'])
    d = d[(d.lg_id == 'NBA') & (d._iscopy == 0) & (d.is_playoffs == 0) & (d.year_id == year)]
    assert not d.game_id.duplicated().any()
    return from_rows(d.team_id, d.opp_id, d.game_result.map({'W':1,'L':0}).to_numpy(),
                     venue=d.game_location.map({'H':1,'N':0,'A':-1}).to_numpy() if home else None)


def mt_rows(source):
    f = DATA/f'mt_{source}.parquet'
    cols = ['question_id','turn','model_a','model_b','winner']
    d = pd.read_parquet(f, columns=cols)
    y = d.winner.map({'model_a': 1., 'model_b':0., 'tie':.5, 'tie (inconsistent)':.5})
    assert not y.isna().any()
    swap = d.model_a > d.model_b
    return (pd.DataFrame({'q': d.question_id, 'turn': d.turn,
                          'i': np.where(swap, d.model_b, d.model_a),
                          'j': np.where(swap, d.model_a, d.model_b),
                          'y': np.where(swap, 1-y, y)}))


def mt(source, ties=False):
    d = mt_rows(source)
    if not ties:
        d = d[d.y != .5]
    return mt_design(d)


def mt_design(d, y=None, mult=None, names=None):
    return from_rows(d.i, d.j, d.y.to_numpy() if y is None else y, names=names, mult=mult)


def mt_matched():
    """Align decisive question x turn x unordered-pair units, one per source."""
    keys = ['q','turn','i','j']
    h, g = mt_rows('human'), mt_rows('gpt4')
    g = g[g.y != .5].sort_values(keys)
    assert not g.duplicated(keys).any()
    hp = h[h.y != .5].groupby(keys, as_index=False).y.agg(['sum','count']).reset_index(drop=True)
    d = g.merge(hp, on=keys, validate='one_to_one').reset_index(drop=True)
    return d, d['sum'].to_numpy() / d['count'].to_numpy()
