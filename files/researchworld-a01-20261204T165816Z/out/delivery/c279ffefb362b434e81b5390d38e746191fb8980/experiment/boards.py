"""Validation and deterministic assembly of the pinned finite score matrices."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from acquire import check

SCALE = 1_000_000_000  # one integer tick is 10^-9 of a [0,1] score
OLL_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')


@dataclass(frozen=True)
class Board:
    name: str
    variant: str
    ids: np.ndarray
    tasks: tuple[str, ...]
    scores: np.ndarray
    metadata: dict

    def omit(self, j: int) -> Board:
        return Board(self.name, self.variant, self.ids, self.tasks[:j] + self.tasks[j + 1:],
                     np.delete(self.scores, j, axis=1), self.metadata)


def ticks(s: np.ndarray) -> np.ndarray:
    if not (np.isfinite(s).all() and ((s >= 0) & (s <= 1)).all()):
        raise ValueError('Scores must be finite numbers in [0,1]')
    return np.rint(s * SCALE).astype(np.int64)


def helm(data: Path) -> Board:
    summary = json.loads((data / 'helm-summary.json').read_text())
    release = json.loads((data / 'helm-acc.json').read_text())
    hdr = release['header']
    assert summary['release'] == 'v1.13.0' and summary['date'] == '2025-01-10'
    assert release['name'] == 'accuracy' and len(hdr) == 59
    assert hdr[0]['value'] == 'Model' and hdr[1]['metadata']['run_group'] == 'MMLU All Subjects'
    assert all(c['metadata']['metric'] == 'EM' for c in hdr[1:])
    tasks = tuple(c['metadata']['run_group'] for c in hdr[2:])
    assert len(set(tasks)) == 57
    assert all(len(r) == len(hdr) for r in release['rows'])
    rows = sorted(release['rows'], key=lambda r: r[0]['value'])
    values = np.array([[c['value'] for c in r[2:]] for r in rows], dtype=float)
    complete = np.isfinite(values).all(axis=1)
    ids = np.array([r[0]['value'] for r in rows])[complete]
    assert len(set(ids)) == len(ids)
    scores = values[complete]
    public = np.array([r[1]['value'] for r in rows])[complete]
    audit = dict(source_rows=len(rows), complete_rows=len(ids), retained_rows=len(ids),
                 max_abs_equal_mean_official_gap=float(np.max(np.abs(scores.mean(axis=1) - public))),
                 date=summary['date'], version=summary['release'],
                 official_leader=str(ids[public.argmax()]))
    return Board('helm', 'published', ids, tasks, ticks(scores), audit)


def oll(data: Path, variant: str) -> Board:
    source = pd.read_parquet(data / 'oll.parquet')
    assert not source.eval_name.duplicated().any()
    source = source.sort_values('eval_name')
    pct = source[list(OLL_TASKS)]
    raw = source[[s + ' Raw' for s in OLL_TASKS]]
    tab = raw if variant == 'raw' else pct / 100
    complete = np.isfinite(tab.to_numpy()).all(axis=1)
    eligible = complete & ~source.Flagged
    chosen = source.loc[eligible]
    if variant == 'dedup':
        # Keep recency, not best score (ties by eval_name). Filter on repository name, not guessed ancestry.
        chosen = (chosen.sort_values(['Submission Date', 'eval_name'])
                  .drop_duplicates('fullname', keep='last').sort_values('eval_name'))
    elif variant == 'available':
        chosen = chosen.loc[chosen['Available on the hub']]
    elif variant not in {'published', 'raw'}:
        raise ValueError(f'Unknown OLL variant: {variant}')
    scores = tab.loc[chosen.index].to_numpy(dtype=float)
    official = chosen['Average ⬆️'].to_numpy() / 100
    audit = dict(source_rows=len(source), complete_rows=int(complete.sum()),
                 excluded_flagged=int((complete & source.Flagged).sum()),
                 available_rows=int((eligible & source['Available on the hub']).sum()),
                 distinct_repo_names=int(source.loc[eligible, 'fullname'].nunique()),
                 retained_rows=len(chosen), date='2025-03-20',
                 official_leader=str(chosen.eval_name.iloc[official.argmax()]),
                 max_abs_equal_mean_official_gap=float(np.max(np.abs(scores.mean(axis=1) - official))))
    return Board('oll', variant, chosen.eval_name.to_numpy(), OLL_TASKS, ticks(scores), audit)


def load(data: Path, board: str, variant: str = 'published') -> Board:
    check(data)
    if board == 'helm' and variant == 'published':
        return helm(data)
    if board == 'oll':
        return oll(data, variant)
    raise ValueError((board, variant))
