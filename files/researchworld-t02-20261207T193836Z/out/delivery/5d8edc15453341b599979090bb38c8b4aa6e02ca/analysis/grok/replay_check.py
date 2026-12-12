"""Compare an independently refit subset to archived scientific arrays and receipts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .worker import read_plan,ids_for,sha,validate_receipt

# Volatile attempt/environment/expense metadata is intentionally not replay data.
SCIENTIFIC=('config','checks','statuses','split_sha256','terminal_old_sha256','newborn_initial_sha256')


def compare(plan,reference,replayed,n_per_panel):
    cfg=read_plan(plan)
    compared=[]
    for panel in cfg['panels']:
        for block in ids_for(cfg,panel)[:n_per_panel]:
            r,f=validate_receipt(reference/panel/str(block)/'receipt.json',plan,panel,block,False)
            s,g=validate_receipt(replayed/panel/str(block)/'receipt.json',plan,panel,block)
            assert r['source_sha256']==s['source_sha256']
            assert all(r[k]==s[k] for k in SCIENTIFIC),(panel,block,[k for k in SCIENTIFIC if r[k]!=s[k]])
            with np.load(f,allow_pickle=False) as x,np.load(g,allow_pickle=False) as y:
                assert sorted(x.files)==sorted(y.files)
                for field in x.files:
                    assert x[field].dtype==y[field].dtype and x[field].shape==y[field].shape
                    assert np.array_equal(x[field],y[field]), (panel,block,field,float(np.max(np.abs(x[field]-y[field]))))
                checked=sum(x[k].size for k in x.files)
            compared.append(dict(panel=panel,block=block,n_values=checked,reference_digest=r['raw_sha256'],
                replay_digest=s['raw_sha256']))
    return dict(plan_sha256=sha(plan),exact_arrays=True,scientific_fields=list(SCIENTIFIC),
        compared=compared,scope='prespecified leading seed blocks per panel, same CPU software environment')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('plan','reference','replayed','out'):
        p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--blocks-per-panel',type=int,required=True)
    a=p.parse_args(); assert a.blocks_per_panel>0
    r=compare(a.plan,a.reference,a.replayed,a.blocks_per_panel)
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(f'PASS exact array and state replay for {len(r["compared"])} independent prespecified blocks')


if __name__=='__main__':
    main()
