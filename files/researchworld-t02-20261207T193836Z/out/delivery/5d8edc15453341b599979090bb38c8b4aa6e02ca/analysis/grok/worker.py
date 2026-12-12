"""Restartable one-block commits under a frozen plan; CLI: python -m grok.worker."""
from __future__ import annotations

import os
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

import argparse
import fcntl
import hashlib
import json
import platform
import resource
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter, process_time

import numpy as np

from .engine import ARMS, READOUTS, run, setup

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_hash():
    h = hashlib.sha256()
    for name in ('engine.py','worker.py'):
        h.update((ROOT/'grok'/name).read_bytes())
    return h.hexdigest()


def read_plan(path):
    plan = json.loads(Path(path).read_text())
    assert len(set(plan['block_ids'])) == len(plan['block_ids']) and plan['block_ids']
    if plan['phase'] == 'development':
        assert all(1001 <= x <= 1999 for x in plan['block_ids'])
    else:
        assert plan['phase'] == 'confirmation' and plan['locked'] is True
        assert all(2001 <= x <= 2512 for x in plan['block_ids'])
        assert plan['training_source_sha256'] == sha(ROOT/'grok/engine.py')
    for panel in plan['panels']:
        c = config_for(plan, panel)
        p = c['prime']
        assert p > 2 and all(p % d for d in range(2, int(p**.5)+1))
        assert 0 < c['fraction'] < 1 and c['lr'] > 0 and c['wd'] >= 0
        assert c['horizon'] % c['cadence'] == 0
        n, m, w = c['widths']
        assert 0 < n < m < w and (w-n)%2 == 0
        assert 'N' in c['arms'] and set(c['arms']).issubset(ARMS)
        assert set(ids_for(plan, panel)).issubset(plan['block_ids'])
    return plan


def ids_for(plan, panel):
    return plan['panels'][panel].get('block_ids', plan['block_ids'])


def config_for(plan, panel):
    c = plan['defaults'] | plan['panels'][panel]
    c.pop('block_ids', None)
    return c


def utc():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, content):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(content, allow_nan=False, sort_keys=True, indent=2)+'\n')
    os.replace(tmp,path)


def validate_receipt(path, plan_file, panel, block, check_source=True):
    receipt = json.loads(path.read_text())
    assert receipt['producer_exit'] == 0
    assert (receipt['panel'], receipt['block']) == (panel, block)
    assert receipt['plan_sha256'] == sha(plan_file)
    if check_source:
        assert receipt['source_sha256'] == code_hash()
    raw = path.parent / receipt['raw_name']
    assert receipt['raw_sha256'] == sha(raw)
    with np.load(raw, allow_pickle=False) as data:
        validate_arrays(receipt, data)
    return receipt, raw


def validate_arrays(receipt, data):
    config = receipt['config']
    p, stride, H = config['prime'], config['cadence'], config['horizon']
    keys = set(data.keys())
    assert len(data['train_ids']) == int(p*p*config['fraction'])
    assert np.array_equal(np.sort(np.r_[data['train_ids'],data['holdout_ids']]), np.arange(p*p))
    sizes = np.array([len(data['train_ids']),len(data['holdout_ids']),p*p])
    expected = set(config['arms'])
    fork = receipt['checks']['fork']
    if fork is None:
        expected.discard('BF')
    if config['sham'] and fork is not None:
        expected.add('Sham')
    if 'B0' in expected:
        expected.update(('B0_old','B0_new'))
    if 'BF' in expected:
        expected.update(('BF_old','BF_new'))
    for arm in READOUTS:
        u_name = arm+'_updates'
        main_arm = arm.split('_')[0]
        if arm not in expected:
            assert keys.isdisjoint([arm,u_name])
            continue
        failure = receipt['statuses'].get(main_arm)
        u0 = receipt['checks']['fit']+stride if main_arm in ('BF','Sham') else 0
        u1 = H if failure is None else failure['update']-stride
        u = np.arange(u0,u1+stride,stride)
        if len(u) == 0 and arm not in keys:
            continue
        assert np.array_equal(data[u_name],u), (arm, data[u_name],u)
        x = data[arm]
        assert x.shape == (len(u), 3, 5) and np.isfinite(x).all()
        assert ((x[:,:,0]>=0) & (x[:,:,0]<=sizes) & (x[:,:,0]%1==0)).all()
        assert np.array_equal(x[:,0,0]+x[:,1,0],x[:,2,0])
        keys -= {arm,u_name}
    assert keys == {'train_ids','holdout_ids'}


def work(plan_file, panel, blocks, root):
    plan = read_plan(plan_file)
    cfg = config_for(plan,panel)
    folder = root/panel
    folder.mkdir(parents=True, exist_ok=True)
    source = code_hash()
    before = sha(plan_file)
    for block in blocks:
        assert block in ids_for(plan, panel), f'{panel}/{block} not in manifest'
        slot = folder/str(block)
        slot.mkdir(exist_ok=True)
        final = slot/'receipt.json'
        with (slot/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            if final.exists():
                validate_receipt(final, plan_file, panel, block)
                print(f'REUSE {panel}/{block}',flush=True)
                continue
            attempt = slot/('attempt-'+uuid.uuid4().hex)
            attempt.mkdir()
            launch = dict(start_utc=utc(), block=block, panel=panel, attempt=attempt.name,
                plan_sha256=before, source_sha256=source, python=platform.python_version(),
                platform=platform.platform(), cpu_affinity=sorted(os.sched_getaffinity(0)),
                requested_threads=1, job_note=os.getenv('GROK_JOB_NOTE'), cli=sys.argv)
            atomic_json(attempt/'launch.json', launch)
            s,c = perf_counter(),process_time()
            try:
                receipt, raw = run(block,cfg)
                receipt |= launch | dict(producer_exit=0, finish_utc=utc(), wall_s=perf_counter()-s,
                    cpu_s=process_time()-c, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                validate_arrays(receipt,raw)
                raw_path = attempt/'scores.npz'
                with raw_path.open('wb') as fp:
                    np.savez_compressed(fp,**raw)
                    fp.flush()
                    os.fsync(fp.fileno())
                receipt |= dict(raw_name=str(raw_path.relative_to(slot)),raw_sha256=sha(raw_path))
                assert (before,source)==(sha(plan_file),code_hash()), 'producer code or plan changed during run'
                atomic_json(final,receipt)
                print(f'OK {panel}/{block} {receipt["wall_s"]:.1f}s elapsed {receipt["cpu_s"]:.1f}s CPU {receipt["peak_rss_kib"]/1024:.0f}MiB RSS F={receipt["checks"]["fit"]}',flush=True)
            except BaseException as exc:
                atomic_json(attempt/'failure.json',launch | dict(producer_exit=1,finish_utc=utc(),error=repr(exc)))
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True,type=Path)
    parser.add_argument('--panel',required=True)
    parser.add_argument('--blocks',required=True,nargs='+',type=int)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    setup()
    work(args.plan, args.panel, args.blocks, args.out)


if __name__ == '__main__':
    main()
