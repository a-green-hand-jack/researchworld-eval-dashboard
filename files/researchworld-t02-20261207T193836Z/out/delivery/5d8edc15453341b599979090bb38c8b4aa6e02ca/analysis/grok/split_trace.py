"""Instrument actual readers at short development fixtures, no reserved draws.

Chronological scopes cover each freeze/held-out evaluation for each model; all-
and train-metric reads are separately checked outside the strict held-out CLI.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from . import engine


def trace(path):
    p=7; block=1001
    cfg=dict(prime=p,widths=[16,32,64],horizon=80,cadence=5,lr=.02,wd=.05,fraction=.8,
        arms=list(engine.ARMS),sham=True)
    a,b,y,tr,ho=engine.table(block,p,cfg['fraction'])
    tr=set(tr.tolist());ho=set(ho.tolist()); all_ids=tr|ho
    observed_fit=[];observed_evaluate=[];observe_scope=[]
    old_grad=engine.Branch.grad; old_metric=engine.metrics

    def audited_grad(self,a,b,y):
        ids=(a*p+b).tolist()
        expected=(a+b)%p
        assert set(ids)==tr and len(ids)==len(tr)
        assert (y==expected).all().item()
        observe_scope.append(('grad',ids))
        observed_fit.append(ids)
        return old_grad(self,a,b,y)

    def audited_metric(z,y,offset,ids,centered=None):
        ids1=ids.tolist()
        assert set(ids1) in (tr,ho,all_ids)
        k='heldout_scores' if set(ids1)==ho else ('train_scores' if set(ids1)==tr else 'all_scores')
        observe_scope.append((k,ids1))
        if k=='heldout_scores':
            observed_evaluate.append(ids1)
        return old_metric(z,y,offset,ids,centered)

    with patch.object(engine.Branch,'grad',audited_grad),patch.object(engine,'metrics',audited_metric):
        r,_=engine.run(block,cfg)
    assert r['checks']['fork'] and r['checks']['sham']
    # Read trace for each scored cross-section. A fit receipt is a historical
    # already-executed read; at u=0 there has been no gradient data access.
    scopes=[]; i=0; newest_fit=None
    members=dict(fit=[dict(unit=str(k),group=str(k)) for k in sorted(tr)], select=[],calibrate=[],
        evaluate=[dict(unit=str(k),group=str(k)) for k in sorted(ho)])
    for kind, ids in observe_scope:
        if kind=='grad':
            newest_fit=ids
        elif kind=='heldout_scores':
            events=[]
            if newest_fit is not None:
                events.append(dict(id='latest_executed_training_read',phase='fit',units=list(map(str,newest_fit))))
            events += [dict(id='checkpoint_snapshot',phase='lock',units=[]),
                       dict(id='heldout_metric_read',phase='evaluate',units=list(map(str,ids)))]
            scopes.append(dict(id=f'fixture-score-{i:03}',members=members,reads=events))
            i+=1
    with path.open('w') as f:
        json.dump(dict(scopes=scopes),f,sort_keys=True,indent=2)
    print(f'Actual fixture readers: {len(observed_fit)} gradient batches, {len(observed_evaluate)} held-out scores; no held-out gradient inputs')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('out',type=Path)
    args=p.parse_args();engine.setup();trace(args.out)
