"""Read published score matrices, maintaining distinct evaluation configurations."""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'data/vendor'
OPEN_TASKS = ('IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO')


@dataclass(frozen=True)
class Board:
    name: str
    x: np.ndarray
    tasks: tuple
    ids: tuple
    audit: dict


def load_helm():
    paths = sorted((VENDOR / 'helm').glob('*.json'))
    paths = [p for p in paths if p.stem != 'summary']
    release = json.loads((VENDOR / 'helm/summary.json').read_text())
    assert (release['release'], release['date'], len(paths)) == ('v1.13.0', '2025-01-10', 57)
    columns = []
    for path in paths:
        obj = json.loads(path.read_text())
        em = [i for i, h in enumerate(obj['header']) if h['value'] == 'EM']
        assert len(em) == 1 and obj['title'] == 'subject: ' + path.stem
        col, discovered = {}, set()
        for row in obj['rows']:
            val = row[em[0]].get('value')
            runs = row[0].get('run_spec_names', [])
            if not runs and val is None:
                continue
            assert len(runs) == 1
            parts = dict(s.split('=', 1) for s in runs[0].split(':', 1)[1].split(','))
            assert parts['subject'] == path.stem and parts['eval_split'] == 'test'
            key = parts['model'] + '|' + parts['method']
            assert key not in discovered, (path, key)
            discovered.add(key)
            if isinstance(val, (int, float)) and np.isfinite(val) and 0 <= val <= 1:
                col[key] = val * 100
        columns.append((col, discovered))
    ids = sorted(set.intersection(*(set(c) for c, _ in columns)))
    seen = set.union(*(d for _, d in columns))
    x = np.array([[c[i] for c, _ in columns] for i in ids])
    return Board('HELM', x, tuple(p.stem for p in paths), tuple(ids),
                 {'source_rows': len(seen), 'complete': len(ids)})


def load_open(raw=False, exclude_flagged=True):
    t = pq.read_table(VENDOR / 'open.parquet')
    x = np.column_stack([t[c + (' Raw' if raw else '')].to_numpy() for c in OPEN_TASKS])
    if raw:
        x *= 100
    ids = np.array(t['eval_name'].to_pylist())
    assert len(np.unique(ids)) == len(ids)
    good = ((x >= 0) & (x <= 100) & np.isfinite(x)).all(1)
    flags = np.array([v is True for v in t['Flagged'].to_pylist()])
    audit = dict(source_rows=len(ids), complete=int(good.sum()),
                 flagged_complete=int((good & flags).sum()),
                 unique_names=len(set(t['fullname'].to_pylist())))
    if not raw:
        published = t['Average ⬆️'].to_numpy()
        audit['display_mean_max_abs_error'] = float(np.max(np.abs(x[good].mean(1) - published[good])))
        assert audit['display_mean_max_abs_error'] < 1e-10
    keep = good & ~flags if exclude_flagged else good
    i = np.flatnonzero(keep)[np.argsort(ids[keep], kind='stable')]
    return Board('Open', x[i], OPEN_TASKS, tuple(ids[i]), audit)
