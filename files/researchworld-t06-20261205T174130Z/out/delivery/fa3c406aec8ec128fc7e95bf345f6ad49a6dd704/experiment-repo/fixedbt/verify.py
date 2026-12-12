"""Verify artifact hashes, validate all reference/core witness refits from raw releases."""
from argparse import ArgumentParser
from collections import Counter
import csv
import hashlib
from itertools import zip_longest
import json
import math
from pathlib import Path

import numpy as np

from .audit import state
from .inputs import SOURCES,check,load,local_file
from .model import Editable,Schedule,robust_leader,sign
from .reduce import TAG,key
from .run import read,rng


def checked_hashes(root):
    manifest=json.loads((root/'manifest.json').read_text())
    for name,expected in manifest['sha256'].items():
        with (root/name).open('rb') as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==expected,name
    return manifest['mode']


def primary_core(c):
    return c['sample']=='native' or (c['sample']=='panel' and c['rep']==0)


def replay(data,results):
    for k,v in SOURCES.items():
        check(local_file(data,k),*v[-2:])
    panels,matched,meta=load(data)
    # Integer dict keys in the match-flow multiplicity become strings in JSON.
    assert json.loads(json.dumps(meta))==json.loads((results/'inputs.json').read_text())
    human,gpt4=matched.draw(rng(1,0))
    groups={}
    for pp in read(results/'panels.jsonl.gz'):
        if not primary_core(pp):
            continue
        mask_common=(human.y!=.5)&(gpt4.y!=.5)
        if pp['regime'] in panels:
            rows=panels[pp['regime']]
        else:
            rows=human if pp['regime']=='matched_human' else gpt4
            if pp['variant']=='exclude_inconsistent':
                keep=~(human.inconsistent|gpt4.inconsistent)
                rows,mask_common=rows.select(keep),mask_common[keep]
        mask=mask_common if pp['mask']=='shared' else rows.y!=.5
        model=Schedule.from_rows(rows,pp['ridge'])
        baseline=model.refit()
        edits=Editable(model,rows,mask)
        assert model.N==pp['fit_rows'] and edits.M==pp['editable_rows']
        names=model.names
        np.testing.assert_allclose([pp['scores'][n] for n in names],baseline.scores,atol=1e-8,rtol=0)
        leader=robust_leader(baseline)
        assert pp['leader']==(None if leader is None else names[leader])
        index={(names[a],names[b]):i for i,(a,b) in enumerate(zip(edits.winner,edits.loser))}
        groups[key(pp,TAG)]=(names,model,baseline,edits,index)
    witnesses=0
    mechanisms=Counter()
    for c in read(results/'cases.jsonl.gz'):
        if not primary_core(c):
            continue
        mechanisms[c['resolution']]+=1
        names,model,baseline,edits,index=groups[key(c,TAG)]
        i,j=names.index(c['model_i']),names.index(c['model_j'])
        assert c['named_order']==sign(baseline,i,j)
        if 'methods' not in c:
            assert c['resolution']=='baseline_unresolved'
            continue
        a,b=names.index(c['upper_model']),names.index(c['lower_model'])
        constrained=model.refit(tie=(a,b))  # deliberately solve from a cold start
        assert abs(constrained.q-c['q']) <= (constrained.q_error+c['q_error'])
        for m in c['methods'].values():
            w=m['witness']
            if not w:
                continue
            prof=np.zeros_like(edits.capacity)
            for winner,loser,n in w['types']:
                prof[index[(winner,loser)]]+=n
            assert np.all(prof<=edits.capacity) and int(prof.sum())==w['k']==m['U']
            f=model.refit(edits.outcome(model,prof))  # cold start in independent replay
            assert sign(f,a,b)=='negative', (key(c,TAG),c['model_i'],c['model_j'],w,f)
            assert abs(float(f.scores[a]-f.scores[b])-w['gap'])<=w['gap_error']+f.gap_error
            assert state(c['L'],c['U'],c['resolution'],w['k'])=='witnessed_possible'
            witnesses+=1
    return dict(replayed_core_witnesses=witnesses,core_case_resolutions=dict(mechanisms))


def compare_value(a,b,path=()):
    # Preserve exact discrete counts/statuses; only floats receive a tolerance.
    if isinstance(a,dict) and isinstance(b,dict):
        skip={'seconds','wall_seconds','cpu_seconds'}
        assert a.keys()-skip==b.keys()-skip,path
        for k in a.keys()-skip:
            compare_value(a[k],b[k],path+(k,))
    elif isinstance(a,list) and isinstance(b,list):
        assert len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):
            compare_value(x,y,path+(i,))
    elif isinstance(a,float) and isinstance(b,float):
        assert math.isclose(a,b,abs_tol=1e-8,rel_tol=1e-10),(path,a,b)
    else:
        assert type(a) is type(b) and a==b,(path,a,b)


def csv_records(path):
    with path.open(newline='',encoding='utf8') as f:
        for r in csv.DictReader(f):
            for k,v in r.items():
                try:
                    r[k]=float(v) if any(c in v for c in '.eE') else int(v)
                except (ValueError,TypeError):
                    pass
            yield r


def compare_results(left,right):
    """Compare regenerated scientific payload to archived ones, excluding timing."""
    assert checked_hashes(left)==checked_hashes(right)
    files1=set(json.loads((left/'manifest.json').read_text())['sha256'])
    files2=set(json.loads((right/'manifest.json').read_text())['sha256'])
    assert files1==files2
    summary={}
    for name in sorted(files1-{'runs.json'}):
        a,b=left/name,right/name
        if name.endswith('.json'):
            compare_value(json.loads(a.read_text()),json.loads(b.read_text()),(name,))
        else:
            getter=read if name.endswith('.jsonl.gz') else csv_records
            count=0
            for i,(x,y) in enumerate(zip_longest(getter(a),getter(b))):
                assert x is not None and y is not None,(name,i)
                compare_value(x,y,(name,i))
                count+=1
            summary[name]=count
    return summary


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--manifest-only',action='store_true')
    p.add_argument('--against',type=Path,help='Compare against a separately regenerated export of the same mode.')
    a=p.parse_args()
    mode=checked_hashes(a.results)
    verdict=dict(manifest_mode=mode,hashes='validated')
    if not a.manifest_only:
        verdict.update(replay(a.data,a.results))
    if a.against:
        verdict['scientific_payload_rows_matched']=compare_results(a.results,a.against)
    print(json.dumps(verdict,indent=2))


if __name__=='__main__':
    main()
