"""Export independent planned keys to the installed experiment skill audit formats."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from auditstudy.data import CELLS,DATA,digest
from auditstudy.analyze import CONTRASTS,collect
from auditstudy.run import METHODS,DEV,canonical


def check(script,*args):
    result=subprocess.run([sys.executable,script,*args],text=True,capture_output=True)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise RuntimeError(f'{script}: exit {result.returncode}')
    return json.loads(result.stdout)


def make_key(cfg,c,rep,m):
    # Namespace is explicit; the seed field identifies exact per-draw PCG64 words.
    return dict(panel=c,case=f'{c}/{rep}',method=m,config='FP-SRS-v2',
                seed=hashlib.sha256(f'{cfg["namespace"]}/{c}/{rep}'.encode()).hexdigest())


def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',type=Path,required=True);p.add_argument('--draws',type=Path,required=True)
    p.add_argument('--skills',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); cfg=json.loads(a.config.read_text());
    assert hashlib.sha256(canonical({k:v for k,v in cfg.items() if k!='fingerprint'})).hexdigest()==cfg['fingerprint']
    sweep=a.skills/'exp-sweep-recovery/scripts/check_ledger.py'
    paired=a.skills/'exp-paired-inference/scripts/check_endpoints.py'
    split=a.skills/'exp-design-and-isolation/scripts/check_splits.py'
    report=dict(fingerprint=cfg['fingerprint'],
                split_check={'tool_sha256':digest(split),'disposition':'not applicable: no train/test record split in a fixed frame; isolate independent MC RNG namespaces and sampled-label input instead'},
                sweep_check={'tool_sha256':digest(sweep),'cells':{}},paired_checks={'tool_sha256':digest(paired),'comparisons':[]})
    d={}; planned_oracles=set(); evaluation_ids=set()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); expected=tmp/'expected.json'; terminal=tmp/'terminal.csv'; endpoint=tmp/'endpoint.csv'
        for c,sp in CELLS.items():
            M=sp.get('M',DATA.get(sp.get('dataset'),(None,None))[1]); n=sp['n']; N=cfg['counts'][c]
            arrays,_=collect(cfg,a.draws,c,M,n,['rep','fit','cover','below','above'])
            d[c]=arrays
            assert cfg['pilot_namespace']==DEV and cfg['namespace']!=DEV
            planned_oracles.update(make_key(dict(namespace=DEV),c,i,'seed')['seed'] for i in range(cfg['pilot'][c]['draws']))
            evaluation_ids.update(make_key(cfg,c,i,'seed')['seed'] for i in range(N))
            roster=[dict(**make_key(cfg,c,rep,m),disposition='run') for m in METHODS for rep in range(N)]
            expected.write_text(json.dumps(dict(fingerprint=cfg['fingerprint'],cells=roster)))
            with terminal.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=['panel','case','method','config','seed','fingerprint','status','value','reason']);w.writeheader()
                for i in reversed(range(len(arrays['rep']))):  # Deliberately differ from roster order.
                    for j,m in enumerate(METHODS):
                        rng=make_key(cfg,c,int(arrays['rep'][i]),m)
                        x=arrays['fit'][i,j,:]
                        w.writerow(dict(**rng,fingerprint=cfg['fingerprint'],status='ok',value=float((x[1]-x[0])/M),reason=''))
            report['sweep_check']['cells'][c]=check(sweep,expected,terminal)['summary']
        assert len(evaluation_ids)==sum(cfg['counts'].values()) and planned_oracles.isdisjoint(evaluation_ids)
        report['split_check'].update(direct_rng_identity_check='pass',unique_final_keys=len(evaluation_ids),unique_pilot_keys=len(planned_oracles),
                                     audit_index_check='summarize independently reconstructs each ordered mask and bin counts')
        floor=min(cfg['counts'].values())
        for endpoint_name in ('cover','below','above'):
            for ma,mb in CONTRASTS:
                with endpoint.open('w',newline='') as f:
                    w=csv.writer(f);w.writerow(['stratum','block_id','method','status','numerator','denominator'])
                    for c,arr in d.items():
                        for m in (ma,mb):
                            j=METHODS.index(m)
                            for rep,x in zip(arr['rep'],arr[endpoint_name][:,j]):
                                w.writerow([c,f'{c}/{rep}',m,'ok',int(x),1])
                data=check(paired,endpoint,'--arms',ma,mb,'--min-pairs',str(floor),'--common-denominator')
                report['paired_checks']['comparisons'].append(dict(endpoint=endpoint_name,a=ma,b=mb,exit=0,detail=data['by_stratum']))
        report['sweep_check']['passed']=True
    a.out.write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
