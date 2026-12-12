#!/usr/bin/env python3
"""Run explicit JSON manifest cases. One process per CPU; nonempty outputs never overwritten."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import traceback

import torch

from train import atomic_json, train_run


def run_one(job):
    root, case = job
    root = Path(root)
    dest = root/case['id']
    torch.set_num_threads(1)
    restart = root/case['resume_from'] if 'resume_from' in case else None
    parent = root/case['fork_from'] if 'fork_from' in case else None
    if (dest/'complete.json').is_file() or (dest/'eligibility.json').is_file():
        if (dest/'requested.json').read_text() != json.dumps(case, indent=2) + '\n':
            raise RuntimeError(f'refusing to reuse changed case {dest}')
        return case['id'], ('already_complete' if (dest/'complete.json').is_file() else 'already_ineligible'), None
    if dest.exists():
        raise RuntimeError(f'partial output in {dest}; archive before retry')
    if parent is not None:
        if not (parent/'complete.json').is_file():
            raise RuntimeError(f'incomplete parent: {parent}')
        if not (parent/'fork.pt').is_file():
            dest.mkdir(parents=True)
            atomic_json(dest/'requested.json', case)
            original = json.loads((parent/'complete.json').read_text())
            reason = dict(status='ineligible', parent=case['fork_from'],
                          fit_confirmation=original['observed_fit_confirmation'],
                          held_confirmation=original['observed_held_confirmation'],
                          horizon=case['horizon'])
            atomic_json(dest/'eligibility.json', reason)
            return case['id'], 'ineligible', reason
    try:
        elapsed = train_run(case, dest,
                            checkpoint=restart/'horizon.pt' if restart else None,
                            fork_state=parent/'fork.pt' if parent else None)
        atomic_json(dest/'requested.json', case)
        return case['id'], 'complete', elapsed
    except Exception:
        dest.mkdir(parents=True, exist_ok=True)
        atomic_json(dest/'requested.json', case)
        error = traceback.format_exc()
        atomic_json(dest/'failure.json', dict(case=case, error=error))
        return case['id'], 'failed', error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--shard', help='launch only i of n shards, e.g. 0/2')
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text())
    assert len({x['id'] for x in cases}) == len(cases)
    if args.shard:
        i, n = map(int, args.shard.split('/'))
        assert 0 <= i < n
        cases = cases[i::n]
    failed = False
    args.output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, (args.output, case)): case['id'] for case in cases}
        for future in as_completed(futures):
            try:
                rid, status, details = future.result()
            except Exception as e:
                rid, status, details = futures[future], 'failed', repr(e)
            failed |= status == 'failed'
            print(json.dumps(dict(id=rid, status=status, details=details)), flush=True)
    raise SystemExit(int(failed))


if __name__ == '__main__':
    main()
