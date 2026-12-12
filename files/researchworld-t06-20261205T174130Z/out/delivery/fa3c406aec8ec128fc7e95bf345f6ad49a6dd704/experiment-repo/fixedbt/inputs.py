"""Fetch, verify and parse frozen public releases. No raw data go in exports."""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

ARENA = '18c298340948c0e7f7727399fd459cca6ce0ca6f'
MT = 'f7d2896d2cc5d80f8b55c2bbc722613555233c25'
SOURCES = {
    'arena': ('lmarena-ai/arena-human-preference-55k', ARENA, 'train.csv',
              184175071, '0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2'),
    'human': ('lmsys/mt_bench_human_judgments', MT,
              'data/human-00000-of-00001-25f4910818759289.parquet',
              738612, '4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769'),
    'gpt4': ('lmsys/mt_bench_human_judgments', MT,
             'data/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet',
             649996, '57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71'),
}
LICENSE = {'arena': 'Apache-2.0', 'human': 'CC-BY-4.0', 'gpt4': 'CC-BY-4.0'}


def local_file(root, key):
    return root / Path(SOURCES[key][2]).name


def check(path, expected_size, expected_sha):
    if path.stat().st_size != expected_size:
        raise ValueError(f'Wrong size: {path}')
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != expected_sha:
        raise ValueError(f'Wrong SHA-256: {path} ({digest})')


def acquire(root, keys=SOURCES):
    root.mkdir(parents=True, exist_ok=True)
    for key in keys:
        repo, rev, remote, size, digest = SOURCES[key]
        file = local_file(root, key)
        if not file.exists():
            tmp = file.with_suffix(file.suffix + '.part')
            url = f'https://huggingface.co/datasets/{repo}/resolve/{rev}/{remote}?download=true'
            subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                            '--retry', '2', '--output', str(tmp), url], check=True)
            check(tmp, size, digest)
            tmp.replace(file)
        check(file, size, digest)
        print(f'{key}: {size} bytes, SHA-256 {digest}', flush=True)


@dataclass
class Rows:
    names: tuple
    a: np.ndarray  # lexicographically earlier entrant
    b: np.ndarray
    y: np.ndarray  # 1 earlier wins, 0 later wins, .5 tie
    inconsistent: np.ndarray
    question: np.ndarray | None = None
    turn: np.ndarray | None = None

    def select(self, ids):
        return Rows(self.names, self.a[ids], self.b[ids], self.y[ids],
                    self.inconsistent[ids], None if self.question is None else self.question[ids],
                    None if self.turn is None else self.turn[ids])


def load_arena(root):
    win = ['winner_model_a', 'winner_model_b', 'winner_tie']
    df = pd.read_csv(local_file(root, 'arena'), usecols=['id', 'model_a', 'model_b', *win])
    assert df['id'].is_unique
    valid = (df[['model_a', 'model_b']].notna().all(axis=1) &
             df.model_a.ne(df.model_b) & df[win].isin([0, 1]).all(axis=1) & df[win].sum(axis=1).eq(1))
    flow = dict(released_rows=len(df), invalid_rows=int((~valid).sum()),
                self_comparisons=int(df.model_a.eq(df.model_b).sum()))
    df = df[valid]
    names = tuple(sorted(set(df.model_a) | set(df.model_b)))
    a = np.searchsorted(names, df.model_a)
    b = np.searchsorted(names, df.model_b)
    y = df.winner_model_a.to_numpy() + .5 * df.winner_tie.to_numpy()
    return Rows(names, np.minimum(a, b), np.maximum(a, b), np.where(a < b, y, 1-y),
                np.zeros(len(y), dtype=bool)), flow


def prefix_digest(conv_a, conv_b, turn):
    assert turn in (1, 2) and len(conv_a) >= 2*turn and len(conv_b) >= 2*turn
    prefixes = [v[:2*turn].tolist() for v in [conv_a, conv_b]]
    return hashlib.sha256(json.dumps(prefixes, sort_keys=True, ensure_ascii=False).encode()).digest()


def load_mt(root, key):
    df = pd.read_parquet(local_file(root, key))
    required = {'question_id','model_a','model_b','winner','judge','conversation_a','conversation_b','turn'}
    assert set(df.columns) == required and not df.isna().any().any()
    names = tuple(sorted(set(df.model_a) | set(df.model_b)))
    a = np.searchsorted(names, df.model_a)
    b = np.searchsorted(names, df.model_b)
    assert np.all(a != b)
    lookup = {'model_a': 1., 'model_b': 0., 'tie': .5, 'tie (inconsistent)': .5}
    y = np.array([lookup[w] for w in df.winner])
    digests = [prefix_digest(ca if u < v else cb, cb if u < v else ca, t)
               for ca, cb, t, u, v in zip(df.conversation_a, df.conversation_b, df.turn, a, b)]
    rows = Rows(names, np.minimum(a, b), np.maximum(a, b), np.where(a < b, y, 1-y),
                df.winner.eq('tie (inconsistent)').to_numpy(), df.question_id.to_numpy(), df.turn.to_numpy())
    judge = [json.dumps(x.tolist() if isinstance(x, np.ndarray) else x, sort_keys=True) for x in df.judge]
    return rows, judge, digests, dict(released_rows=len(df), invalid_rows=0, self_comparisons=0)


def grouped(rows):
    cells = {}
    for i, k in enumerate(zip(rows.question, rows.turn, rows.a, rows.b)):
        cells.setdefault(k, []).append(i)
    return cells


@dataclass
class Matched:
    humans: Rows
    gpt4: Rows
    candidates: list
    flow: dict

    def draw(self, rng):
        ids = np.array([v[int(i)] for v, i in zip(self.candidates,
                          rng.integers(0, np.array([len(v) for v in self.candidates])))])
        h, g = self.humans.select(ids), self.gpt4
        for field in ('question', 'turn', 'a', 'b'):
            np.testing.assert_array_equal(getattr(h, field), getattr(g, field))
        return h, g


def match(h, g, judges, h_digest, g_digest):
    assert h.names == g.names
    hc, gc = grouped(h), grouped(g)
    assert all(len(s) == 1 for s in gc.values())
    shared = sorted(hc.keys() & gc.keys())
    assert shared
    candidates, gids = [], []
    repeats = 0
    for k in shared:
        ix = gc[k][0]
        assert {h_digest[j] for j in hc[k]} == {g_digest[ix]}, f'Answer mismatch at {k}'
        seen = {}
        for j in hc[k]:
            prev = seen.setdefault(judges[j], j)
            assert h.y[prev] == h.y[j] and h.inconsistent[prev] == h.inconsistent[j]
            repeats += prev != j
        candidates.append(list(seen.values()))
        gids.append(ix)
    flow = dict(human_cells=len(hc), gpt4_cells=len(gc), shared_cells=len(shared),
                human_only_cells=len(hc)-len(shared), gpt4_only_cells=len(gc)-len(shared),
                human_only_rows=sum(len(hc[k]) for k in hc.keys()-gc.keys()),
                verified_prefix_cells=len(shared), duplicate_same_judge_rows_removed=repeats,
                shared_candidate_multiplicity=dict(sorted(Counter(map(len, candidates)).items())))
    return Matched(h, g.select(np.array(gids)), candidates, flow)


def load(root, arena=True):
    h, judges, hd, hf = load_mt(root, 'human')
    g, _, gd, gf = load_mt(root, 'gpt4')
    panels = {'mt_human': h, 'mt_gpt4': g}
    metadata = {'mt_human': hf, 'mt_gpt4': gf}
    if arena:
        panels['arena'], metadata['arena'] = load_arena(root)
    matched = match(h, g, judges, hd, gd)
    metadata['match'] = matched.flow
    metadata['sources'] = {k: dict(repo=repo, revision=rev, path=name, bytes=size,
                                  sha256=digest, license=LICENSE[k])
                           for k, (repo, rev, name, size, digest) in SOURCES.items() if arena or k!='arena'}
    return panels, matched, metadata


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--mt-only', action='store_true')
    a = p.parse_args()
    acquire(a.data, ['human','gpt4'] if a.mt_only else SOURCES)
