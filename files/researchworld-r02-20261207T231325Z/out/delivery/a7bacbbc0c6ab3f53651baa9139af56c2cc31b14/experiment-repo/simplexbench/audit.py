"""Plan and reconcile exact block-arm rosters and official CIFAR-10H split IDs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from . import design as dsg, run


def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    rows=iter(rows)
    first=next(rows,None)
    if fields is None and first is None:
        raise ValueError(f'empty CSV without fields: {path}')
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields or tuple(first),lineterminator='\n')
        writer.writeheader()
        if first is not None:
            writer.writerow(first)
        writer.writerows(rows)


def write_json(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data, allow_nan=False, sort_keys=True, indent=2)+'\n')


def identities(phase, lock=None, selected=None):
    for cell, n in run.planned(phase,lock).items():
        if selected is None or cell in selected:
            for i in range(n):
                yield cell, dsg.block_id(phase,i), run.seed_text(phase,cell,i,'ledger-id')
    ns = dsg.CIFAR_NUMBERS if phase=='confirm' else dsg.PILOT_REAL_NUMBERS
    bid = 'CIFAR10H-FIXED' if phase=='confirm' else 'CIFAR10H-DEVELOPMENT'
    for n in ns:
        cell=f'CIFAR10H-N{n:03d}'
        if selected is None or cell in selected:
            yield cell,bid,run.seed_text(phase,'CIFAR10H',0,'ledger-id')


def arm_keys(phase,cell,block,seed):
    return [dict(panel=f'{phase}/{cell}',case=block,method=m,config='common-inputs-v1',seed=seed)
            for m in dsg.methods(cell)]


def roster(out,phase,lock=None,selected=None):
    pairs=list(identities(phase,lock,selected))
    rows=[dict(row,disposition='run') for c,b,s in pairs for row in arm_keys(phase,c,b,s)]
    lid = hashlib.sha256(run.canonical_json(lock).encode()).hexdigest() if lock else 'development-only'
    fp=hashlib.sha256(run.canonical_json([run.code_fingerprint(),lid,phase,rows]).encode()).hexdigest()
    manifest=dict(fingerprint=fp,cells=rows)
    write_json(out/'expected.json',manifest)
    return pairs,manifest,lid


def full_paths(root, phase, pair):
    c,b,_=pair
    return run.path_for(root,dict(phase=phase,cell=c,block=b))


def splits(out, actual_paths=None):
    roles={'fit':('train','fit'),'score':('train','fit'),'cal':('calibrate','calibrate'),'test':('test','score')}
    membership,access,registry=[],[],[]
    part=dsg.real_splits()
    all_ids=[]
    for phase, spl in part.items():
        for role, ids in spl.items():
            for j,i in enumerate(ids):
                registry.append(dict(phase=phase,stage=role,stage_index=j,image_id=i))
                all_ids.append(i)
        ns=dsg.CIFAR_NUMBERS if phase=='confirm' else dsg.PILOT_REAL_NUMBERS
        for n in ns:
            name=f'{phase}/CIFAR10H-N{n:03d}'
            for role, ids in spl.items():
                xs=ids[:n] if role=='cal' else ids
                for i in xs:
                    membership.append(dict(split=name,parent='',record_id=i,unit_id=i,group_id=i,role=roles[role][0]))
    assert len(set(all_ids))==len(all_ids)==10000
    for p in actual_paths or []:
        meta,arr=run.load(p)
        phase=meta['phase']; spl=part[phase]
        name=f'{phase}/{meta["cell"]}'
        # Actual consumed calibration/test keys logged in shard; predictor and
        # proper-score fitting code traverses the complete named role arrays.
        assert np.array_equal(arr['cal_id'],spl['cal'][:meta['n']])
        assert np.array_equal(arr['test-real_id'],spl['test'])
        assert np.array_equal(arr['probe_x1_id'],spl['test'])
        for role, ids in dict(cal=arr['cal_id'],test=arr['test-real_id'], fit=spl['fit'],score=spl['score']).items():
            access += [dict(split=name,operation=roles[role][1],record_id=i) for i in ids]
    write_csv(out/'image_registry.csv',registry)
    write_csv(out/'membership.csv',membership)
    if access:
        done={r['split'] for r in access}
        write_csv(out/'consumed_membership.csv',(r for r in membership if r['split'] in done))
        write_csv(out/'data_access.csv',access)


def reconcile(root,out,phase,lock=None,selected=None,plan_only=False):
    pairs,manifest,lid = roster(out,phase,lock,selected)
    known={full_paths(root,phase,p).resolve() for p in pairs}
    if plan_only:
        splits(out)
        return pairs
    producer=run.code_fingerprint(); fingerprint=manifest['fingerprint']
    terminals,inv=[],[]
    bad=0
    files_found={p.resolve() for p in (root/phase).glob('*/*.npz')
                 if selected is None or p.parent.name in selected}
    unexpected=files_found-known
    if unexpected:
        raise ValueError(f'unplanned shards: {sorted(unexpected)[:5]}')
    actual=[]
    for c,b,s in pairs:
        p=full_paths(root,phase,(c,b,s))
        try:
            meta,arr=run.load(p)
            assert [meta[k] for k in ('phase','cell','block','producer','lock_id')]==[phase,c,b,producer,lid]
            assert run.digest_arr(arr)==meta['bit_digest']
            timing=json.loads(p.with_suffix('.time.json').read_text())
            assert p.stat().st_size==timing['shard_bytes']
            # Evidence ledger value: count of scored observed vectors plus
            # main reference-bank probes, PER arm per planned shard.
            total = sum(a.size for k,a in arr.items() if k.endswith('_mask')) + meta['n_x']*sum(
                dsg.probe_n(k,meta['d']) for k in range(1,meta['d']+1))
            state='ok'; why=''; v=str(total)
            actual.append(p)
            with p.open('rb') as f:
                sha=hashlib.file_digest(f,'sha256').hexdigest()
            inv.append(dict(phase=phase,cell=c,block=b,relative_path=p.relative_to(root).as_posix(),
                            membership_sha256=meta['bit_digest'],file_sha256=sha,bytes=timing['shard_bytes'],
                            wall_s=meta['wall_s'],cpu_s=meta['cpu_s'],serialize_cpu_s=timing['serialize_cpu_s'],
                            peak_rss_kib=timing['peak_rss_kib'],f2_cpu_s=meta.get('f2_cpu_s')))
        except Exception as exc:
            bad+=1; state='failed'; v=''; why=type(exc).__name__+': '+str(exc)
        terminals.extend(dict(row,fingerprint=fingerprint,status=state,value=v,reason=why)
                         for row in arm_keys(phase,c,b,s))
    write_csv(out/'terminal.csv',terminals)
    if inv:
        write_csv(out/'inventory.csv',inv)
    splits(out,[p for p in actual if p.parent.name.startswith('CIFAR')])
    if bad:
        write_json(out/'missing_bounds.json',dict(missing_or_invalid_blocks=bad,
            scalar_bounds=[0,1],signed_pair_bounds=[-1,1],
            note='One or more all-roster endpoints cannot be reported, not dropped from the denominator.'))
        raise ValueError(f'{bad} invalid or incomplete planned shards; analysis not released')
    return pairs


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase',choices=('pilot','confirm'))
    ap.add_argument('--runs',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--lock',type=Path)
    ap.add_argument('--plan-only',action='store_true')
    ap.add_argument('--cell',action='append')
    a=ap.parse_args()
    lock=json.loads(a.lock.read_text()) if a.lock else None
    pairs=reconcile(a.runs,a.out,a.phase,lock,a.cell,a.plan_only)
    print(f'{a.phase}: {len(pairs)} planned {"(manifest only)" if a.plan_only else "and validated"} shards')


if __name__=='__main__':
    main()
