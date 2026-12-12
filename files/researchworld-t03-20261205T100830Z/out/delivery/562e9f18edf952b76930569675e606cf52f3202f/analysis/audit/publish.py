"""Package the validated test tables with study-local identifiers only."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from audit.paired_diagnostics import summarise as paired_diagnostics
from audit.result_brief import brief


def public_keys(t, references):
    # The order in the fixed dataset's holdout sample is a local key shared by its models.
    raw_positions = references.set_index(['cell', 'case_id'])['position']
    assert raw_positions.index.is_unique
    ids = pd.MultiIndex.from_frame(t[['cell', 'case_id']])
    local = raw_positions.reindex(ids).to_numpy()
    assert not pd.isna(local).any() and np.array_equal(local, t['position'])
    t['case_id'] = local
    if 'cluster_id' in t:
        # Each tested cluster contributes exactly one person; disclose no native group key.
        for cell, g in references.groupby('cell'):
            assert g['cluster_id'].is_unique, cell
        t['cluster_id'] = local
    return t


def preflight(parity, fullcheck):
    if parity is None or fullcheck is None:
        return None
    checks = json.loads(parity.read_text())
    for c in checks['cells']:
        del c['pilot_raw_id']
        c['pilot_position'] = 0
    checks['full_direct_probe'] = []
    for d in sorted(fullcheck.iterdir()):
        assert (d / 'complete.json').is_file(), d
        a = dict(np.load(d / '0000.npz'))
        checks['full_direct_probe'].append(dict(cell=d.name, pilot_position=0,
                                                errors=[float(v) if np.isfinite(v) else None for v in a['check']],
                                                ref_wall_s=float(a['ref_time'][0]), ref_cpu_s=float(a['ref_time'][1]),
                                                direct_scored_rows=int(a['ref_direct_rows'])))
    return checks


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pack(source, out, parity, fullcheck, revision, pilot):
    js = json.loads((source / 'summary.json').read_text())
    assert js['stage'] == ('pilot' if pilot else 'test')
    for dataset in js['design']['datasets'].values():
        del dataset['score_case_rows'], dataset['background_rows']
    js['design']['id_policy'] = 'case_id = cluster_id = fixed study-sample position within dataset; key by dataset or cell'
    references = pd.read_parquet(source / 'cases.parquet')
    out.mkdir(parents=True, exist_ok=False)
    (out / 'summary.json').write_text(json.dumps(js, indent=2, allow_nan=False) + '\n')
    for f in sorted(source.glob('*.parquet')):
        # Timing and summary must already have been joined and checked with internal raw keys.
        public_keys(pd.read_parquet(f), references).to_parquet(out / f.name,
                                                              index=False, compression='zstd')
    timing = (source / 'timing_summary.json').exists()
    assert timing == (source / 'timings.parquet').exists()
    if timing:
        shutil.copyfile(source / 'timing_summary.json', out / 'timing_summary.json')
    audits = preflight(parity, fullcheck)
    if audits is not None:
        (out / 'preflight_checks.json').write_text(json.dumps(audits, indent=2, allow_nan=False) + '\n')
    with threadpool_limits(1):
        paired_diagnostics(out, out / 'paired_diagnostics.json')
    if not pilot:
        (out / 'PRIMARY.md').write_text(brief(out))
    manifest = dict(stage=js['stage'], run_revision=revision, has_timings=timing,
                    files={p.name: dict(sha256=sha256(p), bytes=p.stat().st_size)
                           for p in sorted(out.iterdir())})
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{len(manifest["files"])} files, {sum(f["bytes"] for f in manifest["files"].values())} bytes')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--parity', type=Path)
    p.add_argument('--fullcheck', type=Path)
    p.add_argument('--run-revision', required=True)
    p.add_argument('--pilot', action='store_true', help='Only package the explicit pilot context.')
    a = p.parse_args()
    if (a.parity is None) != (a.fullcheck is None):
        p.error('provide both engineering evidence paths or neither')
    pack(a.source, a.out, a.parity, a.fullcheck, a.run_revision, a.pilot)


if __name__ == '__main__':
    main()
