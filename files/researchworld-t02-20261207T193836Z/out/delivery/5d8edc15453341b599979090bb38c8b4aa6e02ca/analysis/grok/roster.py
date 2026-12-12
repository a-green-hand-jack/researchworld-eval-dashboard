"""List exact frozen block IDs or count validated results; never inspect outcomes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .disposition import open_slot
from .lock import verify_source
from .worker import read_plan,ids_for


def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument('--plan',type=Path,required=True);q.add_argument('--panel',required=True)
    q.add_argument('--slice',type=int,nargs=2,metavar=('START','STOP'))
    q.add_argument('--raw',type=Path)
    x=q.parse_args(); p=read_plan(x.plan)
    # The lock pins estimators and packaging separately from the trainer's grid.
    verify_source(x.plan,p)
    ids=ids_for(p,x.panel)
    if x.slice:
        start,stop=x.slice
        if not 0<=start<stop<=len(ids):
            q.error('slice out of frozen panel roster')
        ids=ids[start:stop]
    if not x.raw:
        print(*ids)
        return
    valid=[]; remaining=[]; bad=[]; irrecoverable=[]
    for k in ids:
        try:
            slot=open_slot(x.raw/x.panel/str(k),x.plan,p,x.panel,k)
        except (AssertionError,FileNotFoundError,ValueError,KeyError) as e:
            bad.append([k,repr(e)])
            continue
        if slot is None:
            remaining.append(k)
        elif slot[1] is None:
            irrecoverable.append(k)
        else:
            valid.append(k)
    print(json.dumps(dict(panel=x.panel,assigned=len(ids),committed=len(valid),remaining=remaining,
        invalid=bad,irrecoverable=irrecoverable),indent=2))


if __name__=='__main__':
    main()
