"""Outcome-only study inputs; no text or row identifiers are exported."""
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from acquire import GPT, HUMAN


@dataclass
class Panel:
    key: str
    models: tuple
    a: np.ndarray
    b: np.ndarray
    y: np.ndarray
    eligible: np.ndarray
    group: np.ndarray | None = None
    home: bool = False


def panel(key, rows, *, group=None, eligible=None, home=False):
    names = tuple(sorted({m for a, b, _ in rows for m in (a, b)}))
    idx = {m: i for i, m in enumerate(names)}
    a, b, y = zip(*rows)
    a = np.array([idx[m] for m in a]); b = np.array([idx[m] for m in b])
    y = np.array(y, dtype=float)
    if eligible is None:
        eligible = y != .5
    assert np.all(a != b) and np.isin(y, [0., .5, 1.]).all()
    assert (home or np.all(a < b)) and not np.any(eligible & (y == .5))
    return Panel(key, names, a, b, y, eligible, group, home)


def canon(a, b, y):
    return (a, b, y) if a < b else (b, a, 1. - y)


def load_arena(root):
    rows, ids = [], set()
    counts = Counter(raw_rows=0, self_excluded=0)
    with (root / 'train.csv').open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            assert r['id'] not in ids
            ids.add(r['id'])
            counts['raw_rows'] += 1
            a, b = r['model_a'], r['model_b']
            assert a and b
            flags = [int(r[x]) for x in ('winner_model_a', 'winner_model_b', 'winner_tie')]
            assert sorted(flags) == [0, 0, 1]
            if a == b:
                counts['self_excluded'] += 1
            else:
                rows.append(canon(a, b, flags[0] + .5 * flags[2]))
    return rows, dict(counts)


def core(rows, minimum):
    prev = list(rows)
    while True:
        exposure = Counter(m for a, b, _ in prev for m in (a, b))
        cur = [(a, b, y) for a, b, y in prev if min(exposure[a], exposure[b]) >= minimum]
        if len(cur) == len(prev):
            return cur
        prev = cur


def load_nba(root):
    rows, ids = [], set()
    where = Counter()
    with (root / 'nbaallelo.csv').open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if (r['lg_id'], r['year_id'], r['is_playoffs'], r['_iscopy']) != ('NBA', '2015', '0', '0'):
                continue
            assert r['game_id'] not in ids and r['game_result'] in {'W', 'L'}
            ids.add(r['game_id'])
            where[r['game_location']] += 1
            a, b, y = r['team_id'], r['opp_id'], float(r['game_result'] == 'W')
            if r['game_location'] == 'A':
                a, b, y = b, a, 1. - y
            if r['game_location'] != 'N':
                rows.append((a, b, y))
    assert len(ids) == 1230 and set(where) <= {'A', 'H', 'N'}
    return rows, {'copy0_location_counts': dict(where), 'neutral_excluded': where['N']}


def load_mt(path):
    cells = defaultdict(list)
    t = pq.read_table(path, columns=['question_id', 'turn', 'model_a', 'model_b', 'winner',
                                     'conversation_a', 'conversation_b'])
    labels = {'model_a': 1., 'model_b': 0., 'tie': .5, 'tie (inconsistent)': .5}
    for r in t.to_pylist():
        a, b = r['model_a'], r['model_b']
        x, z = r['conversation_a'], r['conversation_b']
        assert a != b
        y = labels[r['winner']]
        if a > b:
            a, b, x, z, y = b, a, z, x, 1. - y
        cells[r['question_id'], r['turn'], a, b].append((y, x, z, r['winner']))
    return cells, dict(Counter(r['winner'] for r in t.to_pylist()))


@dataclass
class Cells:
    keys: list
    human: list
    gpt: list

    def draw(self, rng):
        human = np.array([ys[rng.integers(len(ys))] for ys in self.human])
        gpt = np.array(self.gpt)
        elig = (human != .5) & (gpt != .5)
        group = np.array([q for q, _, _, _ in self.keys])
        h = panel('human', [(a, b, y) for (_, _, a, b), y in zip(self.keys, human)],
                  group=group, eligible=elig)
        g = panel('gpt', [(a, b, y) for (_, _, a, b), y in zip(self.keys, gpt)],
                  group=group, eligible=elig)
        assert h.models == g.models and np.array_equal(h.a, g.a) and np.array_equal(h.b, g.b)
        return h, g


def load(root: Path):
    arena, ameta = load_arena(root)
    nba, nmeta = load_nba(root)
    hr, hlabels = load_mt(root / HUMAN)
    gr, glabels = load_mt(root / GPT)
    keys, human, gpt = [], [], []
    common = sorted(hr.keys() & gr.keys())
    assert all(len(v) == 1 for v in gr.values())
    for cell in common:
        y, x, z, _ = gr[cell][0]
        yh = [yy for yy, xx, zz, _ in hr[cell] if xx == x and zz == z]
        if yh:
            keys.append(cell); human.append(yh); gpt.append(y)
    meta = {'arena': ameta, 'nba': nmeta, 'mt': {
        'human_cells': len(hr), 'gpt_cells': len(gr), 'common_keys': len(common),
        'exact_cells': len(keys), 'human_eligible_for_draw': sum(map(len, human)),
        'human_labels': hlabels, 'gpt_labels': glabels}}
    cells = Cells(keys, human, gpt)
    h, g = cells.draw(np.random.default_rng(51491))
    return [panel('arena', arena), h, g, panel('nba', nba, home=True)], cells, meta, [
        panel('arena_core', core(arena, 250)),
        panel('nba_no_home', [canon(a, b, y) for a, b, y in nba]),
        panel('human_unmatched', [(a, b, y) for (_, _, a, b), v in sorted(hr.items()) for y, *_ in v]),
        panel('gpt_unmatched', [(a, b, y) for (_, _, a, b), v in sorted(gr.items()) for y, *_ in v]),
    ]
