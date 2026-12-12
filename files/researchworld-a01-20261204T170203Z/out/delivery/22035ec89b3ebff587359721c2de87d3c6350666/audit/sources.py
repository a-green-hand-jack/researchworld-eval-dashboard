"""Fetch and validate original bytes, then parse the two public score tables."""
from dataclasses import dataclass
from hashlib import sha256
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'data' / 'cache'
OPEN_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')


@dataclass
class Board:
    name: str
    ids: np.ndarray
    tasks: tuple[str, ...]
    x: np.ndarray
    native: np.ndarray
    flagged: np.ndarray
    available: np.ndarray
    fullname: np.ndarray

    def __post_init__(self):
        n, m = self.x.shape
        assert n == len(set(self.ids.tolist())) >= 2
        assert m == len(set(self.tasks)) and m >= 1
        assert all(len(col) == n for col in (self.native, self.flagged, self.available, self.fullname))
        assert np.all(np.isfinite(self.x)) and np.all((self.x >= 0) & (self.x <= 100))

    def select(self, name=None, rows=slice(None), cols=None):
        cols = list(range(len(self.tasks))) if cols is None else list(cols)
        # Resampled task columns have distinct audit identities, even when copied.
        labels = tuple(self.tasks[j] for j in cols)
        if len(set(labels)) != len(labels):
            labels = tuple(f'{i}:{label}' for i, label in enumerate(labels))
        return Board(name or self.name, self.ids[rows], labels, self.x[rows][:, cols],
                     self.native[rows], self.flagged[rows], self.available[rows], self.fullname[rows])


def verified_fetch(cache=CACHE, download=False):
    cache = Path(cache)
    if download:
        cache.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / 'data' / 'sources.json').read_text())
    for name, entry in manifest.items():
        path = cache / name
        if not path.is_file() and download:
            req = Request(entry['url'], headers={'User-Agent': 'score-table-repro/1.0'})
            with urlopen(req, timeout=45) as src:
                raw = src.read()
            digest = sha256(raw).hexdigest()
            if digest != entry['sha256']:
                raise ValueError(f'{name}: unexpected remote SHA-256 {digest}')
            path.write_bytes(raw)
        if not path.is_file():
            raise FileNotFoundError(f'{path}: run python -m audit.sources')
        digest = sha256(path.read_bytes()).hexdigest()
        if digest != entry['sha256']:
            raise ValueError(f'{name}: unexpected local SHA-256 {digest}')
    return cache


def load(cache=CACHE):
    cache = verified_fetch(cache)
    meta = json.loads((cache / 'helm_summary.json').read_text())
    assert (meta['release'], meta['date']) == ('v1.13.0', '2025-01-10')
    j = json.loads((cache / 'helm_mmlu.json').read_text())
    headers = j['header']
    subj = {h['metadata']['run_group']: i for i, h in enumerate(headers)
            if h['metadata'].get('metric') == 'EM'}
    assert len(subj) == 58 and len(headers) == 59
    all_col = subj.pop('MMLU All Subjects')
    subjects = tuple(sorted(subj))
    names = np.array([r[0]['value'] for r in j['rows']], dtype=str)
    assert len(names) == 79
    x = np.array([[r[subj[s]]['value'] for s in subjects] for r in j['rows']]) * 100
    native = np.array([r[all_col]['value'] for r in j['rows']]) * 100
    np.testing.assert_allclose(x.mean(axis=1), native, atol=1e-10, rtol=0)
    helm = Board('helm', names, subjects, x, native, np.zeros(len(names), bool),
                 np.ones(len(names), bool), names.copy())
    open_table = pq.read_table(cache / 'open_contents.parquet').to_pandas()
    assert len(open_table) == 4576
    columns = [*OPEN_TASKS, *[f'{t} Raw' for t in OPEN_TASKS], 'eval_name', 'fullname',
               'Average ⬆️', 'Flagged', 'Available on the hub']
    assert not open_table[columns].isnull().to_numpy().any()
    ids = open_table['eval_name'].to_numpy(dtype=str)
    fullname = open_table['fullname'].to_numpy(dtype=str)
    displayed = open_table[list(OPEN_TASKS)].to_numpy()
    raw = 100 * open_table[[f'{t} Raw' for t in OPEN_TASKS]].to_numpy()
    native = open_table['Average ⬆️'].to_numpy()
    flagged = open_table['Flagged'].to_numpy(dtype=bool)
    available = open_table['Available on the hub'].to_numpy(dtype=bool)
    np.testing.assert_allclose(displayed.mean(axis=1), native, atol=1e-10, rtol=0)
    return (helm, Board('open', ids, OPEN_TASKS, displayed, native, flagged, available, fullname),
            Board('open_raw', ids, OPEN_TASKS, raw, native, flagged, available, fullname))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, default=CACHE)
    p.add_argument('--offline', action='store_true')
    args = p.parse_args()
    verified_fetch(args.cache, download=not args.offline)
    for b in load(args.cache):
        print(f'{b.name}: {b.x.shape[0]} rows, {b.x.shape[1]} tasks')
