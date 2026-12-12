"""Single-writer recovery for exact frozen synthetic keys, preserving invalid files."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from . import audit,design as dsg,run


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs',required=True,type=Path)
    ap.add_argument('--lock',required=True,type=Path)
    ap.add_argument('--quarantine',required=True,type=Path)
    ap.add_argument('--log',required=True,type=Path)
    args=ap.parse_args()
    lock=json.loads(args.lock.read_text())
    lid=hashlib.sha256(run.canonical_json(lock).encode()).hexdigest()
    producer=run.code_fingerprint()
    n_ok=0; repair=[]
    for cell,n in run.planned('confirm',lock).items():
        for i in range(n):
            b=dsg.block_id('confirm',i)
            phase='confirm'
            path=run.path_for(args.runs,dict(phase=phase,cell=cell,block=b))
            reason='missing-shard-commit'
            try:
                if run.same_committed(path,producer,lid,phase,cell,i):
                    n_ok+=1
                    continue
            except Exception as err:
                reason=f'{type(err).__name__}: {err}'
            for p in (path,path.with_suffix('.time.json')):
                if p.is_file():
                    q=args.quarantine/p.relative_to(args.runs)
                    q.parent.mkdir(parents=True,exist_ok=True)
                    if q.exists():
                        raise FileExistsError(q)
                    shutil.move(p,q)
            # One deterministic retry under identical producer and lock only.
            run.task(phase,cell,i,args.runs,producer,lid)
            repair.append(dict(cell=cell,block=b,reason=reason,repair='same-key regeneration'))
    partials=[]
    for p in sorted((args.runs/'confirm').glob('*/*.partial-*')):
        q=args.quarantine/p.relative_to(args.runs)
        q.parent.mkdir(parents=True,exist_ok=True)
        if q.exists():
            raise FileExistsError(q)
        shutil.move(p,q)
        partials.append(str(p.relative_to(args.runs)))
    audit.write_json(args.log,dict(producer=producer,lock=lid,retained_valid=n_ok,repaired=repair,
                                   partial_drafts_quarantined=partials))
    print(f'{n_ok} already valid; {len(repair)} repaired; {len(partials)} obsolete draft files quarantined',flush=True)


if __name__=='__main__':
    main()
