"""Terminal missing-outcome records, distinct from successful worker commits.

Never treat an absent receipt, timeout or live job as a failed observation. An
operator records a terminal disposition only after resolving the scheduled
attempts and retry options. Archived launch/end evidence binds the assigned key.
"""
from __future__ import annotations

import argparse
import fcntl
import json
from pathlib import Path

from .worker import atomic_json, config_for, ids_for, read_plan, sha, validate_receipt

NAME = 'disposition.json'
KIND = 'irrecoverable_producer_failure'


def evidence_for(slot, names, plan_path, panel, block):
    assert names and len(set(names))==len(names)
    expected=dict(panel=panel,block=block,plan_sha256=sha(plan_path))
    files=[]
    for name in names:
        assert Path(name).name==name and name.startswith('attempt-')
        a=slot/name
        launch=a/'launch.json'
        l=json.loads(launch.read_text())
        assert all(l[k]==x for k,x in expected.items())
        assert l['attempt']==name
        ends=[f for f in (a/'failure.json',a/'scheduler-terminal.json') if f.is_file()]
        assert len(ends)==1, f'{a}: terminal evidence missing or ambiguous'
        end=ends[0]; e=json.loads(end.read_text())
        assert all(e[k]==x for k,x in expected.items()) and e['attempt']==name
        if end.name=='failure.json':
            assert e['producer_exit']!=0 and e['error']
        else:
            assert e['scheduler_state'] in ('failed','expired','cancelled') and e['job_ref'] and e['scheduler_output']
        files.extend((launch,end))
    actual={a.name for a in slot.glob('attempt-*') if a.is_dir()}
    assert set(names)==actual, f'{slot}: all attempts must be accounted for'
    return files


def validate_disposition(slot, plan_path, panel, block):
    assert not (slot/'receipt.json').exists(), 'conflicting terminal disposition and successful receipt'
    d=slot/NAME
    rec=json.loads(d.read_text())
    assert rec['schema_version']==1 and rec['disposition']==KIND
    assert (rec['panel'],rec['block'],rec['plan_sha256'])==(panel,block,sha(plan_path))
    assert rec['reason'].strip() and rec['reviewer'].strip() and rec['same_seed_retry_disposition'].strip()
    evidence=evidence_for(slot,rec['attempt_ids'],plan_path,panel,block)
    assert rec['evidence_sha256']=={str(f.relative_to(slot)):sha(f) for f in evidence}
    return rec,[d,*evidence]


def record(plan_path, rawroot, panel, block, names, reason, reviewer, retry_disposition):
    p=read_plan(plan_path)
    assert block in ids_for(p,panel) and reason.strip() and reviewer.strip() and retry_disposition.strip()
    slot=rawroot/panel/str(block)
    # Nonblocking lease: refuse to adjudicate while a producer owns this key.
    with (slot/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not (slot/'receipt.json').exists() and not (slot/NAME).exists()
        files=evidence_for(slot,names,plan_path,panel,block)
        rec=dict(schema_version=1,disposition=KIND,panel=panel,block=block,
            plan_sha256=sha(plan_path),attempt_ids=sorted(names),reason=reason,reviewer=reviewer,
            same_seed_retry_disposition=retry_disposition,
            evidence_sha256={str(f.relative_to(slot)):sha(f) for f in files})
        atomic_json(slot/NAME,rec)
        validate_disposition(slot,plan_path,panel,block)
    return rec


def open_slot(slot, plan_path, plan, panel, block):
    """One resolved assignment, or None if no disposition has been established."""
    file=slot/'receipt.json'
    if (slot/NAME).exists():
        d,paths=validate_disposition(slot,plan_path,panel,block)
        return (d,None,paths)
    if not file.exists():
        return None
    r,raw=validate_receipt(file,plan_path,panel,block,check_source=plan['phase']=='confirmation')
    assert r['config']==config_for(plan,panel)
    return (r,raw,[file,raw,raw.parent/'launch.json'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('plan','raw'):
        p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--panel',required=True); p.add_argument('--block',type=int,required=True)
    p.add_argument('--attempts',nargs='+',required=True)
    for arg in ('reason','reviewer','retry-disposition'):
        p.add_argument('--'+arg,required=True)
    a=p.parse_args()
    print(json.dumps(record(a.plan,a.raw,a.panel,a.block,a.attempts,a.reason,a.reviewer,a.retry_disposition),indent=2))


if __name__=='__main__':
    main()
