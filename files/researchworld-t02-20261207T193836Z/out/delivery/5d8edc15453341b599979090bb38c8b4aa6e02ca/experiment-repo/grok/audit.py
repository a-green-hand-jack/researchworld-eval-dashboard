"""Independent checkpoint-to-clock and pairing audit; materialize a bundled CLI rate view."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from contextlib import nullcontext
from pathlib import Path

import numpy as np
from scipy.stats import beta

from .analyze import e_interval, verified
from .disposition import KIND, open_slot
from .engine import digest, table
from .lock import verify_source
from .worker import config_for, ids_for, read_plan, sha


def independent_event(ticks, values, eligible_n, threshold):
    # Vectorized window-end filter independent of the online run-length walk.
    meets = [(int(x)*100 >= threshold*eligible_n) for x in values]
    return next((int(ticks[j+2]) for j in range(len(ticks)-2) if all(meets[j:j+3])),None)


def independent_pair(raw, rec, arm, invalid_fork=False):
    if arm!='BF':
        return raw.get(arm+'_updates',np.array([],dtype=int)),raw.get(arm,np.empty((0,3,5)))
    nt, nx = independent_pair(raw,rec,'N')
    if rec['checks']['fork'] is None:
        return nt,nx
    j=nt<=rec['checks']['fit']
    if invalid_fork:
        return nt[j],nx[j]
    ft=raw.get('BF_updates',np.array([],dtype=int)); fx=raw.get('BF',np.empty((0,3,5)))
    return np.r_[nt[j],ft],np.concatenate((nx[j],fx))


def val(text):
    return None if text=='' else float(text)


def write_rate_view(out, revision, expected, actual):
    out.mkdir(parents=True,exist_ok=True)
    plan=dict(revision=revision,min_blocks={x['cell']:0 for x in expected},rows=expected)
    # H rows in scientific failure arms may have zero denominator by contract.
    (out/'rate_plan.json').write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
    with (out/'rates.csv').open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(actual[0]))
        w.writeheader(); w.writerows(actual)


def audit(planpath, rawroot, results, panels, out):
    plan=read_plan(planpath)
    revision=sha(planpath)
    summary=json.loads((results/'summary.json').read_text())
    assert summary['plan_sha256']==revision
    assert summary.get('analysis_amendment_sha256')==verify_source(planpath,plan)
    expected_rates=[]; actual_rates=[]; clock_count=0
    for panel in panels:
        cfg=config_for(plan,panel); blocks=ids_for(plan,panel); H=cfg['horizon']
        with (results/(panel+'_blocks.csv')).open(newline='') as fp:
            rows=list(csv.DictReader(fp))
        ledger={int(r['block']):r for r in rows}
        assert len(ledger)==len(rows) and set(ledger)==set(blocks)
        clocks={}; detections={}; completed_H={}; whash=[]
        for k in blocks:
            row=ledger[k]
            rec,rawpath,_=open_slot(rawroot/panel/str(k),planpath,plan,panel,k)
            _,_,_,train,held=table(k,cfg['prime'],cfg['fraction'])
            if rawpath is None:
                assert row['execution_disposition']==KIND and row['producer_failure_reason']==rec['reason']
                assert not row['cpu_s'] and not row['wall_s'] and not row['peak_rss_kib']
                context=nullcontext({})
                invalid_fork=False
            else:
                whash.append(rec['source_sha256'])
                context=np.load(rawpath,allow_pickle=False)
                invalid_fork=rec['checks']['fork'] is not None and not verified(rec['checks'])
                assert (row['fork_attach']=='True')==(rec['checks']['fork'] is not None)
                assert (row['fork_valid']=='True')==verified(rec['checks'])
                assert rec['split_sha256']==digest(train,held)
            assert row['split_sha256']==digest(train,held)
            with context as raw:
                if rawpath is not None:
                    assert np.array_equal(raw['train_ids'],train) and np.array_equal(raw['holdout_ids'],held)
                for arm in cfg['arms']:
                    U,X=independent_pair(raw,rec,arm,invalid_fork) if rawpath is not None else (np.array([]),np.empty((0,3,5)))
                    for idx,(clock,threshold,n) in enumerate(zip(('F','G'),(99,95),(len(train),len(held)),strict=True)):
                        observed=independent_event(U,X[:,idx,0],n,threshold)
                        seen_H=len(U)>0 and U[-1]==H
                        capped=observed if observed is not None else (H if seen_H else None)
                        assert (observed,capped)==(val(row[f'{arm}_{clock}']),val(row[f'{arm}_{clock}cap'])), (panel,k,arm,clock)
                        clocks[k,arm,clock]=capped
                        detections[k,arm,clock]=observed
                        completed_H[k,arm]=seen_H
                        clock_count+=1
                        cell=f'{panel}/{arm}/{clock}_accuracy_at_H'
                        key=dict(cell=cell,replicate=str(k),block=str(k),seed=f'pcg64:{k}:{cfg["prime"]}')
                        expected_rates.append(key)
                        score=int(X[-1,idx,0]) if seen_H else 0
                        actual_rates.append(key|dict(revision=revision,status='ok',numerator=score,
                            denominator=n if seen_H else 0,value=score/n if seen_H else '',
                            na_reason='' if seen_H else row[arm+'_failure_type']))
        assert sorted(set(whash))==summary['panels'][panel]['training_revisions']
        def risk(k,arm,kind):
            f,g=(detections[k,arm,clock] for clock in ('F','G'))
            if kind in ('fit','generalize'):
                event=f if kind=='fit' else g
                return 1 if event is not None else (0 if completed_H[k,arm] else None)
            return int(20*(g-f)>=H) if f is not None and g is not None else (0 if completed_H[k,arm] else None)
        for arm in (a for a in cfg['arms'] if a!='N'):
            for kind in ('fit','generalize','delayed'):
                diffs=[]
                for k in blocks:
                    x,y=risk(k,arm,kind),risk(k,'N',kind)
                    diffs.append(None if x is None or y is None else x-y)
                z=summary['panels'][panel]['paired_by_H_incidence_secondary'][arm+'_minus_N'][kind]
                counts=Counter(diffs)
                assert [z[f] for f in ('arm_only','N_only','concordant','unknown')]==[counts[k] for k in (1,-1,0,None)]
                assert np.allclose(e_interval(diffs,tail=.025),z['e_ci'])
        if 'W' not in cfg['arms']:
            continue
        def transform(k,arm,kind):
            f,g=(clocks[k,arm,clock] for clock in ('F','G'))
            if kind in ('F','G'):
                return f if kind=='F' else g
            if f is None or g is None:
                return None
            return max(0,g-f) if kind=='L' else max(0,f-g)
        limits={}
        for key,arm,clock in [('native_L','W','L'),('native_F','W','F'),('native_G','W','G'),
                              ('native_order','W','order'),('fork_G','BF','G')]:
            if arm not in cfg['arms']:
                continue
            just=[]
            for k in blocks:
                x,y=transform(k,arm,clock),transform(k,'N',clock)
                if arm=='BF' and ledger[k]['fork_attach']=='True' and ledger[k]['fork_valid']!='True':
                    x=None
                just.append(None if x is None or y is None else (x-y)/H)
            computed=summary['panels'][panel]['effects'][key]
            limits[key]=computed['e_ci']
            if None not in just:
                assert abs(float(np.mean(just))-computed['mean'])<1e-13
            assert sum(x is not None for x in just)==computed['n_known']
            assert np.allclose(e_interval(just),computed['e_ci'],atol=1e-13)
            weird=sum(abs(x)>.05+1.e-12 for x in just if x is not None)
            assert weird==computed['actual_gt_margin_abs']
            if weird==0 and None not in just:
                assert abs((1-.05**(1/len(just)))-computed['abs_gt_margin_fraction_upper95'])<1e-13
            # Independently evaluate the unlogged scalar test at inverted boundaries.
            if None not in just:
                for s,mu in [(1,computed['e_ci'][0]),(-1,computed['e_ci'][1])]:
                    if abs(mu) >= 1-1e-10:
                        continue
                    wealth=sum(w*np.prod([1+s*b*(v-mu)/(1+s*mu) for v in just])
                        for w,b in zip((.05,.10,.20,.25,.40),(.125,.25,.50,.75,.95),strict=True))
                    assert abs(wealth-200)<1e-6, (panel,key,mu,wealth)
        L,F,G,O = (limits[x] for x in ('native_L','native_F','native_G','native_order'))
        remainder=[max(L[0]+F[0],G[0]+O[0]),min(L[1]+F[1],G[1]+O[1])]
        assert np.allclose(remainder,summary['panels'][panel]['native_R']['e_ci'],atol=1e-13)
    write_rate_view(out,revision,expected_rates,actual_rates)
    print(f'PASS {clock_count} event/cap checks and {len(actual_rates)} final score rate keys; replayed paired means and tails in {len(panels)} panels')


def audit_coverage(planpath, rawroot, a, b):
    plan=read_plan(planpath)
    prime=config_for(plan,a)['prime']; assert config_for(plan,b)['prime']==prime
    common=sorted(set(ids_for(plan,a)) & set(ids_for(plan,b)))
    n_both=0
    for k in common:
        masks=[]; observed=[]
        for panel in (a,b):
            p=config_for(plan,panel)
            rec,raw,_=open_slot(rawroot/panel/str(k),planpath,plan,panel,k)
            _,_,_,tr,ho=table(k,p['prime'],p['fraction'])
            if raw is not None:
                with np.load(raw,allow_pickle=False) as x:
                    assert np.array_equal(x['train_ids'],tr) and np.array_equal(x['holdout_ids'],ho)
            masks.append((set(tr.tolist()),set(ho.tolist())))
            observed.append(raw is not None)
        assert masks[0][0].issubset(masks[1][0]) and masks[1][1].issubset(masks[0][1])
        n_both+=all(observed)
    print(f'PASS {len(common)} nested design masks ({n_both} pairs of producer tapes): {a} → {b}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('plan','raw','results','out'):
        p.add_argument('--'+arg,required=True,type=Path)
    p.add_argument('--panels',required=True,nargs='+')
    p.add_argument('--coverage-pair',nargs=2)
    a=p.parse_args()
    audit(a.plan,a.raw,a.results,a.panels,a.out)
    if a.coverage_pair:
        audit_coverage(a.plan,a.raw,*a.coverage_pair)


if __name__=='__main__':
    main()
