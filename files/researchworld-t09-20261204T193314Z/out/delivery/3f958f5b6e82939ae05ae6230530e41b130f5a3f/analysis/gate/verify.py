"""Independently check delivery integrity and recompute key point summaries from raw rows."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from gate.design import SPECS
from gate.estimators import SIGMA
from gate.plan import load_shards
from gate.summarize import DESIGN_PAIRS


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',type=Path,default=Path('results/raw'))
    p.add_argument('--summary',type=Path,default=Path('results/summary'))
    p.add_argument('--plan',type=Path,default=Path('primary_plan.json'))
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    manifest=json.loads((a.raw/'manifest.json').read_text())
    checks=dict(files=0,bytes=0,geometry_rows=0,fit_rows=0,pilot_rows=0,bump_rows=0,
                fit_summary_cells=0,alignment_summary_cells=0,exposure_summary_cells=0,
                max_noiseless_bias_discrepancy=0.,max_check_discrepancy=0.,storage_overflows_ht=0)
    for f,meta in manifest.items():
        path=a.raw/f
        assert path.stat().st_size==meta['bytes'],f
        with path.open('rb') as handle:
            assert hashlib.file_digest(handle,'sha256').hexdigest()==meta['sha256'],f
        checks['files']+=1
        checks['bytes']+=meta['bytes']
        if f.startswith('pilot/'):
            checks['pilot_rows']+=meta['rows']
    plan=json.loads(a.plan.read_text())['graphs']
    fits=pd.read_csv(a.summary/'fits.csv')
    dc=pd.read_csv(a.summary/'design_contrasts.csv')
    exposure=pd.read_parquet(a.summary/'exposure.parquet')
    def close(x,y):
        np.testing.assert_allclose(x,y,rtol=1e-10,atol=1e-12,equal_nan=True)
        if np.isfinite(x+y):
            checks['max_check_discrepancy']=max(checks['max_check_discrepancy'],abs(x-y))
    for spec in SPECS:
        if spec.family=='linked':
            bump=load_shards(a.raw/'bump','bump',spec.name)
            checks['bump_rows']=len(bump)
            ok=bump.support_event
            assert (bump.loc[ok,'max_observed_gap']==0).all()
            np.testing.assert_array_equal(bump.loc[ok,'estimate_plus'],bump.loc[ok,'estimate_minus'])
            continue
        r=plan[spec.name]['R']
        f=load_shards(a.raw/'primary','fits',spec.name)
        g=load_shards(a.raw/'primary','geometry',spec.name)
        checks['geometry_rows']+=len(g)
        checks['fit_rows']+=len(f)
        checks['storage_overflows_ht']+=int((f.status_ht=='storage_overflow').sum())
        sub=fits[fits.graph==spec.name]
        contrasts=dc[dc.graph==spec.name]
        for design,cell in g.groupby('design'):
            q=exposure.loc[(exposure.graph==spec.name)&(exposure.design==design)]
            base=cell.loc[cell.rep==0].iloc[0]
            assert len(q)==spec.n
            for arm in (0,1):
                subset=q[q.z==arm]
                assert len(subset)==base[f'n{arm}']
                assert (subset.q==1).sum()==base[f'full{arm}']
                checks['exposure_summary_cells']+=1
        ff=f.merge(g[['rep','design','U','T']],on=['rep','design'],how='left',validate='many_to_one')
        for (design,dgp),cell in ff.groupby(['design','dgp']):
            assert len(cell)==r
            e=cell.est_affine-cell.target
            mask=e.notna().to_numpy()
            u=cell.U.to_numpy()
            b=cell.affine_noiseless_bias.to_numpy()
            if dgp in ('flat','affine') or dgp.startswith('quadratic'):
                target=-cell.M_audit.to_numpy()*cell['T'].to_numpy() if dgp.startswith('quadratic') else np.zeros_like(b)
                dev=np.max(np.abs(b[mask]-target[mask]),initial=0.)
                checks['max_noiseless_bias_discrepancy']=max(checks['max_noiseless_bias_discrepancy'],float(dev))
                assert dev<1e-9
            np.testing.assert_allclose((SIGMA**2*u+b*b)[mask],cell.affine_conditional_mse.to_numpy()[mask],rtol=1e-10)
            for method,stats in sub.loc[(sub.design==design)&(sub.dgp==dgp)].groupby('method'):
                err=cell[f'est_{method}'].to_numpy()-cell.target.to_numpy()
                ok=np.isfinite(err)
                s=stats.set_index('metric')
                assert s.at['success','R']==r and s.at['mse','n']==ok.sum()
                close(s.at['success','estimate'],float(ok.mean()))
                x,y,z=(err[ok].mean(),np.mean(err[ok]**2),np.std(err[ok])) if ok.any() else (np.nan,np.nan,np.nan)
                for k,obs in [('bias',x),('mse',y),('sd',z),('rmse',np.sqrt(y))]:
                    close(s.at[k,'estimate'],obs)
                checks['fit_summary_cells']+=1
        for design,baseline in DESIGN_PAIRS:
            for dgp in ff.dgp.unique():
                da=ff[(ff.design==design)&(ff.dgp==dgp)].set_index('rep').sort_index()
                db=ff[(ff.design==baseline)&(ff.dgp==dgp)].set_index('rep').sort_index()
                if da.empty or db.empty:
                    continue
                err=(da.est_affine-da.target)**2
                brr=(db.est_affine-db.target)**2
                qq=contrasts.query('design==@design and baseline==@baseline and dgp==@dgp and metric=="mse"').set_index('scope')
                close(qq.at['own','estimate'],err.mean()-brr.mean())
                assert qq.at['own','n']==err.notna().sum() and qq.at['own','n_base']==brr.notna().sum()
                close(qq.at['joint','estimate'],(err-brr).mean())
                assert qq.at['joint','n']==(err.notna()&brr.notna()).sum()
                checks['alignment_summary_cells']+=1
    info=json.dumps(checks,indent=2)+'\n'
    print(info,end='')
    if a.output:
        a.output.write_text(info)


if __name__=='__main__':
    main()
