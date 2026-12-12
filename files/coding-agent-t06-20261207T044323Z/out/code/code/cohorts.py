#!/usr/bin/env python3
"""Canonicalize decisive outcomes without exporting dialogue or judge IDs."""
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class Panel:
    name: str
    roster: list
    a: np.ndarray
    b: np.ndarray
    y: np.ndarray  # 1 iff alphabetically first item wins
    question: np.ndarray | None = None


def panel(name, a, b, a_wins, question=None):
    roster = sorted(set(a)|set(b))
    a, b = np.searchsorted(roster, a), np.searchsorted(roster, b)
    assert np.all(a != b)
    return Panel(name, roster, np.minimum(a,b), np.maximum(a,b),
                 np.where(a < b, a_wins, ~np.asarray(a_wins)).astype(int), question)


def read_mt(path):
    cols = ['question_id','turn','model_a','model_b','winner','conversation_a','conversation_b']
    d = pd.read_parquet(path, columns=cols)
    assert set(d.winner) <= {'model_a','model_b','tie','tie (inconsistent)'}
    raw = len(d)
    d = d[d.winner.isin(['model_a','model_b'])].copy()
    assert (d.model_a != d.model_b).all()
    swap = d.model_a > d.model_b
    d['y'] = (d.winner == 'model_a') ^ swap
    for a,b in [('model_a','model_b'),('conversation_a','conversation_b')]:
        aa,bb = d[a].copy(),d[b].copy()
        d[a], d[b] = aa.where(~swap,bb), bb.where(~swap,aa)
    # The pinned snapshots store lists of role/content dicts with identical serialization.
    for side in ('a','b'):
        d['c'+side] = d['conversation_'+side].map(lambda x: repr(x.tolist()))
    return raw, d


def load_all(data, plan):
    out, flow = {}, {}
    d = pd.read_csv(data/'arena55.csv', usecols=['id','model_a','model_b','winner_model_a','winner_model_b','winner_tie'])
    cols = ['winner_model_a','winner_model_b','winner_tie']
    assert d.id.is_unique and d[cols].isin([0,1]).all().all() and (d[cols].sum(axis=1)==1).all()
    assert d[['model_a','model_b']].notna().all().all()
    keep = d[(d.winner_tie == 0) & (d.model_a != d.model_b)]
    counts = pd.concat([keep.model_a,keep.model_b]).value_counts()
    selected = counts[counts>=100].index
    restricted = keep[keep.model_a.isin(selected) & keep.model_b.isin(selected)]
    for key, z in [('arena',keep),('arena100',restricted)]:
        out[key] = panel(key,z.model_a,z.model_b,z.winner_model_a.astype(bool))
    flow['arena'] = {'raw':len(d), 'ties':int(d.winner_tie.sum()),
                     'decisive_self':int(((d.winner_tie==0)&(d.model_a==d.model_b)).sum()), 'kept':len(keep)}
    keys = ['question_id','turn','model_a','model_b','ca','cb']
    uniq = []
    for dest, name in [('mt_h','human'),('mt_g','gpt')]:
        raw, z = read_mt(data/f'mt_{name}.parquet')
        key = dest+'_full'
        out[key] = panel(key,z.model_a,z.model_b,z.y,z.question_id.to_numpy())
        u = z.drop_duplicates(keys,keep='first')
        uniq.append(u)
        flow[dest] = {'raw':raw,'decisive':len(z),'unique_decisive':len(u)}
    z = uniq[0][keys+['y']].merge(uniq[1][keys+['y']],on=keys,validate='one_to_one',suffixes=('_h','_g')).sort_values(keys, kind='stable')
    assert not z.duplicated(keys[:4]).any()
    for name, y in [('mt_h','y_h'),('mt_g','y_g')]:
        out[name] = panel(name,z.model_a,z.model_b,z[y],z.question_id.to_numpy())
    flow['mt_match'] = {'kept':len(z),'questions':int(z.question_id.nunique()),
                        'label_disagreement':int((z.y_h!=z.y_g).sum()),
                        'first_turn':int((z.turn==1).sum()),'second_turn':int((z.turn==2).sum())}
    cols = ['game_id','lg_id','_iscopy','year_id','is_playoffs','team_id','opp_id','game_result']
    d = pd.read_csv(data/'nba.csv', usecols=cols)
    for year in plan['nba_years']:
        z = d[(d.lg_id=='NBA')&(d.year_id==year)&(d.is_playoffs==0)&(d._iscopy==0)]
        assert z.game_id.is_unique and set(z.game_result)=={'W','L'}
        key = f'nba{year}'
        out[key] = panel(key,z.team_id,z.opp_id,z.game_result=='W')
    assert set(out)==set(plan['panels'])
    return out,flow
