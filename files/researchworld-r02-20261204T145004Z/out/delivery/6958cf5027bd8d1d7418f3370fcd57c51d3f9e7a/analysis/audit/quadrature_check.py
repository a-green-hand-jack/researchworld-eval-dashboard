"""Check D=3 likelihood-volume quadrature independently of its adaptive outer rule."""
import argparse
import json
from pathlib import Path
import numpy as np
from .common import rng,weights,jsonl
from .factorial import centers,concentration,strata,Fitted
from .matched import volume_2d_exact


def main():
    p=argparse.ArgumentParser(); p.add_argument('--source',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    rows=[]
    for path in sorted(a.source.glob('d3-*.json')):
        x=json.loads(path.read_text()); ns=x['fit_seed']; m=centers(x['D']); law=m*concentration(x['D'],x['ratio'])[:,None]
        j,y=strata(rng(*ns,0),law,x['p'],4096)
        fit=Fitted(m,j,y,rng(*ns,1),x['n_model'],x.get('content_mode','iid'))
        for r in x['matches']:
            if 'crosscheck_volume_2d' not in r:continue
            s=r['score']; cut=np.asarray(r['q'][1]); f=0 if s.startswith('aware') else 1
            alpha=law if s=='oracle_raw' else fit.alpha[f]
            if s.endswith('peak'): cut=cut-fit.max_log[f]
            if s.endswith('hpd'): cut=np.array([fit.inverse_content(f,h,t) for h,t in enumerate(cut)])
            v=[weights(x['p'])@[volume_2d_exact(aa,q,gauss=n) for aa,q in zip(alpha,cut)] for n in (96,192)]
            err=abs(v[1]-r['crosscheck_volume_2d']); stable=abs(v[1]-v[0]); num_hw=r['volume'][1]
            rows.append(dict(cell=path.stem,score=s,obligation=r['obligation'],gauss96=v[0],gauss192=v[1],reported=r['crosscheck_volume_2d'],
                             discrepancy=err,gauss_change=stable,ref_discrepancy=abs(r['volume'][0]-v[1]),reference_halfwidth=num_hw))
    print(f'{len(rows)} integrals, max adaptive-to-Gauss discrepancy: {max(r["discrepancy"] for r in rows):.6g}, max 96-to-192 change: {max(r["gauss_change"] for r in rows):.6g}')
    assert max(r['discrepancy'] for r in rows)<1e-7
    assert all(r['ref_discrepancy']<=r['reference_halfwidth'] for r in rows)
    jsonl(a.out,rows)


if __name__=='__main__': main()
