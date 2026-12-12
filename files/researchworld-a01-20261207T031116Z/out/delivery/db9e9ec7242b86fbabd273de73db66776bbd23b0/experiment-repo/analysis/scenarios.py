"""Same-ID comparisons across roster/task scenarios and sensitivity scope summary."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from panel import CAPS, PAIR_DEFS, PLAN, PLAN_PATH, REG_CAPS, RULES, digest, pair_stats, pq_write, registered, write_json


PAIR_STATE = ('neither', 'plus_only', 'minus_only', 'both')


def panel_table(path):
    s=json.loads((path/'summary.json').read_text())
    m=json.loads((path/'manifest.json').read_text())
    assert m['plan_sha256']==digest(PLAN_PATH)
    assert m['files']=={f.name:digest(f) for f in path.iterdir() if f.name!='manifest.json'}
    t={r['target']:r for r in pq.read_table(path/'targets.parquet').to_pylist()}
    raw=pq.read_table(path/'cases.parquet').to_pylist()
    k=np.full((s['n'],len(s['dose_values']),len(RULES)),s['d']+1,dtype=np.int16)
    im={target:i for i,target in enumerate(t)}
    ds={dose:i for i,dose in enumerate(s['dose_values'])}
    key=set()
    for row in raw:
        xyz=(im[row['target']],ds[row['dose']],RULES.index(row['rule']))
        assert xyz not in key
        key.add(xyz)
        if row['k'] is not None:
            k[xyz]=row['k']
    assert len(key)==k.size
    return s,t,k


def paired_eligible(t,j,h):
    return not any(t[r+'_rank']==1 and t[r+'_tie_size']==1 for r in (RULES[j],RULES[h]))


def overlap_report(s0,t0,k0,s1,t1,k1,tag,plus,minus):
    t_all=sorted(set(t0)|set(t1))
    key0={i:j for j,i in enumerate(t0)}; key1={i:j for j,i in enumerate(t1)}
    led=[]
    for t in t_all:
        b0,b1=t in t0,t in t1
        e0=b0 and paired_eligible(t0[t],plus,minus)
        e1=b1 and paired_eligible(t1[t],plus,minus)
        reason=('matched_challenger' if e0 and e1 else ('new_row' if not b0 else ('removed_row' if not b1 else (
                 'newly_eligible' if e1 else ('no_longer_eligible' if e0 else 'ineligible_in_both')))))
        led.append(dict(target=t,board=s0['board'],scenario=s1['scenario'],pair=tag,
                        primary_present=b0,scenario_present=b1,primary_challenger=e0,scenario_challenger=e1,status=reason))
    paths=[z['target'] for z in led if z['status']=='matched_challenger']
    n=len(paths); d0=s0['d']; d1=s1['d']
    a=k0[[key0[i] for i in paths]]; b=k1[[key1[i] for i in paths]]
    ks=tuple(sorted(i for i in set(registered(d0))|set(registered(d1)) if i<=min(d0,d1)))
    cells=[]
    up=np.zeros((2,n),dtype=bool); down=up.copy()
    for c in REG_CAPS:
        ci=CAPS.index(c)
        for k in ks:
            pairs=[]
            for idx,K in enumerate((a,b)):
                p=K[:,ci,plus]<=k; m=K[:,ci,minus]<=k
                up[idx] |= p & ~m; down[idx] |= ~p & m
                pairs.append(p.astype(np.int32)+2*m)
            matrix=np.bincount(4*pairs[0]+pairs[1],minlength=16).reshape(4,4).tolist()
            assert sum(map(sum,matrix))==n
            cells.append(dict(dose=c,breadth=k,primary_breadth_fraction=k/d0,
                              scenario_breadth_fraction=k/d1,states_primary_by_scenario=matrix))
    z=(up.astype(np.int32)+2*down)
    unions=np.bincount(4*z[0]+z[1],minlength=16).reshape(4,4).tolist()
    eligible_all=np.ones(n,dtype=bool)
    status=dict(sorted(Counter(x['status'] for x in led).items()))
    report=dict(pair=tag,primary_tasks=d0,scenario_tasks=d1,overlap_n=n,
                status_counts=status,added_eligible=sum(t['scenario_challenger'] for t in led if t['status']=='new_row'),
                removed_eligible=sum(t['primary_challenger'] for t in led if t['status']=='removed_row'),
                absolute_breadths=list(ks),states=list(PAIR_STATE), cells=cells,
                target_union_primary_by_scenario=unions,
                primary_overlap=pair_stats(a,CAPS,d0,eligible_all,plus,minus,ks),
                scenario_overlap=pair_stats(b,CAPS,d1,eligible_all,plus,minus,ks))
    assert sum(status.values())==len(t_all) and sum(map(sum,unions))==n
    return report, led


def compact(s):
    a=s['paired']['median_mean']['pair']
    return dict(n=s['n'],d=s['d'],caps=s['dose_values'],cap_unit=s['dose_unit'],endpoint=s['endpoint'],
                paired_n=a['n'],registered_breadths=a['breadths'],**a['target_union'],
                k_unattainable_at_full_breadth={r['rule']:{str(t['dose']):t['impossible'] for t in s['full_grid']
                    if t['scope']=='joint_three_rule' and t['rule']==r['rule']} for r in s['full_grid']
                    if r['scope']=='joint_three_rule'})


def run(root):
    dest=root/'scenario_audit'; dest.mkdir(parents=True,exist_ok=True)
    assert not (dest/'manifest.json').exists()
    overall={}; hashes={}; ledger=[]; overlap={}
    for b in PLAN['primary']:
        p=root/'primary'/b
        base,t0,k0=panel_table(p)
        hashes[f'primary/{b}']=digest(p/'manifest.json')
        overall[b]={'primary':compact(base)}
        overlap[b]={}
        for sc in [*PLAN['sensitivity']['both'], *PLAN['sensitivity'][b]]:
            p=root/sc/b
            s,t,k=panel_table(p)
            hashes[f'{sc}/{b}']=digest(p/'manifest.json')
            overall[b][sc]=compact(s)
            if sc=='cofirst':
                assert list(t)==list(t0) and k0.shape==k.shape and np.all(k<=k0)
                overall[b][sc]['changed_k_by_rule']={rule:int(np.count_nonzero(k0[:,:,j]!=k[:,:,j])) for j,rule in enumerate(RULES)}
                overall[b][sc]['changed_reachability_by_rule']={rule:int(np.count_nonzero((k0[:,:,j]>s['d'])!=(k[:,:,j]>s['d'])))
                                                               for j,rule in enumerate(RULES)}
            if sc=='observed_best':
                assert list(t)==list(t0) and k0.shape==k.shape and np.all(k>=k0)
            if sc in PLAN['sensitivity'][b]:
                overlap[b][sc]={}
                for tag,(plus,minus) in PAIR_DEFS.items():
                    summary, led=overlap_report(base,t0,k0,s,t,k,tag,plus,minus)
                    overlap[b][sc][tag]=summary
                    ledger.extend(led)
    write_json(dest/'scenario_summary.json',overall)
    write_json(dest/'overlap_summary.json',overlap)
    pq_write(dest/'overlap_targets.parquet',ledger)
    write_json(dest/'manifest.json',dict(plan_sha256=digest(PLAN_PATH),parent_manifests=hashes,
               files={f.name:digest(f) for f in sorted(dest.iterdir())},overlap_memberships=len(ledger)))
    print(dict(scenarios={k:len(v)-1 for k,v in overall.items()},overlap_memberships=len(ledger)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,required=True)
    run(p.parse_args().out)
