#!/usr/bin/env python3
"""Paired replay of trajectory with a held-out-only, leave-one-pair-out orbit probe.

This instrumentation does not change the fit or the original output columns. Those
columns must match the original byte for byte (checked by verify.py).
"""
import argparse, csv, json, os, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run import args_for, digest, read_trace, utc

ROOT = Path(__file__).resolve().parent

def source():
    text=(ROOT/'train.cpp').read_text()
    patch=[('r75_correct\\n', 'r75_correct,loo_n,loo_correct\\n'),
           ('if(obs) std::fill(centers.begin(),centers.end(),0.f);',
            '''F ho;
  std::vector<int> hn;
  if(obs){ std::fill(centers.begin(),centers.end(),0.f); ho.resize(p*p); hn.resize(p); }'''),
           ('centers[r*p+c]+=(row[c]-mean)/p;',
            '''centers[r*p+c]+=(row[c]-mean)/p;
    if(i>=n){ ++hn[r];for(int c=0;c<p;c++) ho[r*p+c]+=row[c]-mean; }'''),
           ('int oa=0, att_correct', 'int oa=0, loo_n=0, loo_correct=0, att_correct'),
           ('if(i>=n){\n     oa+=', '''if(i>=n){
     if(hn[r]>1){
      ++loo_n;
      int pred=0; double best=-INFINITY;
      for(int c=0;c<p;c++){
       double score=ho[r*p+c]-(row[c]-mean);
       if(score>best){best=score; pred=c;}
      }
      loo_correct+=(pred==r);
     }
     oa+='''),
           ('%d,%d,%d\\n",step','%d,%d,%d,%d,%d\\n",step'),
           ('att_correct[0],att_correct[1],att_correct[2]);', 'att_correct[0],att_correct[1],att_correct[2],loo_n,loo_correct);')]
    for before,after in patch:
        if text.count(before)!=1: raise ValueError(f'stale patch at {before!r}')
        text=text.replace(before,after)
    return text

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--freeze',action='store_true'); ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--out',type=Path,default=Path('probes')); args=ap.parse_args()
    base=json.loads(Path('plan.json').read_text()); assert base['revision']==digest('train.cpp')
    jobs=[j for j in base['jobs'] if j['panel'] in ('base','zero','sparse') and j['width'] in (32,256)]
    out=args.out; out.mkdir(exist_ok=True)
    src=out/'instrumented.cpp'; src.write_text(source()); binary=(out/'train_probe').resolve()
    spec=dict(base_revision=base['revision'],probe_sha256=digest(src),keys=[j['key'] for j in jobs])
    plan=Path('probe_plan.json')
    if args.freeze:
        with plan.open('x') as f: json.dump(dict(spec=spec,lock_utc=utc()),f,indent=2)
        return
    assert json.loads(plan.read_text())['spec']==spec
    blas=next(iter(Path('.venv').glob('lib/python*/site-packages/scipy.libs/libscipy_openblas-*.so'))).absolute()
    subprocess.run(['g++','-O3','-march=x86-64-v3','-std=c++17',str(src),str(blas),f'-Wl,-rpath,{blas.parent}','-o',binary], check=True)
    import fcntl
    with (out/'.lock').open('w') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def task(j):
            name=j['key']; path=out/(name+'.csv'); rec=path.with_suffix('.json')
            if path.exists() and rec.exists():
                obj=json.loads(rec.read_text())
                if obj['trace_sha256']==digest(path) and obj['source']==spec['probe_sha256']: return
            tmp=out/(name+'.tmp'); err=out/(name+'.err'); start=utc()
            with tmp.open('w') as f, err.open('w') as e:
                argv=[str(binary),*args_for(j)[1:]]
                cp=subprocess.run(argv,stdout=f,stderr=e,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
            stat=dict(key=name,source=spec['probe_sha256'],exit_status=cp.returncode,start=start,end=utc())
            if cp.returncode:
                rec.write_text(json.dumps(stat)); cp.check_returncode()
            lines=tmp.read_text().splitlines()
            assert len(lines)==1+j['steps']//j['checkpoint']+1 and lines[0].endswith(',loo_n,loo_correct')
            for line in lines[1:]:
                n,k=map(int,line.rsplit(',',2)[1:]); assert 0<=k<=n<=j['p']**2-int(j['p']**2*j['fraction'])
            stat['trace_sha256']=digest(tmp)
            os.replace(tmp,path)
            rec.write_text(json.dumps(stat,indent=2)+'\n')
            print(name,flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(task,jobs))

if __name__=='__main__': main()
