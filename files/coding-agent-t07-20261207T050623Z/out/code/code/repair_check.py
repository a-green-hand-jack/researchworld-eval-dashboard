#!/usr/bin/env python3
"""Revision incident audit: reconstruct only affected rows from old realized masks.

Not used for release figures; compare against the full post-fix worker outputs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from run import ROOT, PLAN, BUDGETS, METHODS, expected, load, fingerprint
from methods import weights, strata_of, quotas


def repair(old, out):
    out.mkdir(parents=True,exist_ok=True)
    for d in PLAN['benchmarks']:
        with np.load(old/f'{d}.npz') as f: z={k:f[k] for k in f.files}
        rec=json.loads((old/f'{d}.receipt.json').read_text())
        x,_,_=load(d); z['lock']=fingerprint()
        for r in expected(d):
            for j in range(PLAN['seeds']):
                k=f'{r}_{j}_'
                s, t=z[k+'source'],z[k+'target']
                src=x[s]; H=strata_of(src,PLAN['strata']); size=np.array(list(map(len,H)))
                panels=np.split(z[k+'queries'],np.cumsum(np.repeat(BUDGETS,4))[:-1])
                for i,b in enumerate(BUDGETS):
                    q=panels[i*4+1]
                    ds=np.split(q,np.cumsum(quotas(size,b))[:-1])
                    y=x[np.ix_(t,q)]
                    for a in [PLAN['alpha'],*PLAN['ridge_sensitivity']]:
                        w,off=weights(src,H,ds,a)
                        np.testing.assert_allclose(w[:4].sum(axis=1),1,atol=1e-10)
                        for l,m in [(2,'strat_aipw'),(3,'strat_jack')]:
                            m+=('' if a==PLAN['alpha'] else f'_{a}')
                            z[k+'pred'][i,METHODS.index(m)]=w[l:l+1]@y.T+off[l]
        f=out/f'{d}.npz'; np.savez_compressed(f,**z)
        rec['sha256']=hashlib.sha256(f.read_bytes()).hexdigest(); rec['lock']=fingerprint()
        rec['note']='incident audit reconstruction; prior timing retained, not for performance claims'
        (out/f'{d}.receipt.json').write_text(json.dumps(rec,indent=2)+'\n')
        print('reconstructed affected entries:',d,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('old',type=Path); p.add_argument('out',type=Path)
    a=p.parse_args(); repair(a.old,a.out)
