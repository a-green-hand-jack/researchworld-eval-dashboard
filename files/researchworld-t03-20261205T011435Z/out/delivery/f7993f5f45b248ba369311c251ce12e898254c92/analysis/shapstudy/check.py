"""Verify release completeness and independently reconstruct key focal counts."""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from .protocol import digest, lock_identity, read_json
from .run import rng_u


def verify(root):
    manifest=read_json(root/'result_manifest.json')
    expected=set(manifest['files'])
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='result_manifest.json'}
    if actual!=expected: raise ValueError(f'incomplete or changed file set: missing={expected-actual}, extra={actual-expected}')
    for relative,meta in manifest['files'].items():
        path=root/relative
        if path.stat().st_size!=meta['bytes'] or digest(path)!=meta['sha256']:
            raise ValueError(f'file hash or length mismatch: {relative}')
    for name,sha in manifest['analysis_sources'].items():
        assert digest(Path(__file__).parent/f'{name}.py')==sha, f'different producer source: {name}'
    result_tables={k:pd.read_csv(root/f'{k}.csv') for k in ('accuracy','agreement','policies','costs','curves','boundary')}
    a=result_tables['accuracy']
    assert len(a)==manifest['matrix_cells'] and a.total_attempts.sum()==manifest['attempt_rows']
    assert (a.total_attempts==a.total_nonemitted+a.total_signed_correct+a.total_wrong).all()
    assert (a.dedicated_fail_n==a.dedicated_wrong_n+a.dedicated_nonemitted_n).all()
    assert result_tables['curves'].loc[lambda y:y.n_accepted==0,'repeat_risk_rate'].isna().all()
    assert (result_tables['boundary'].sufficient_but_wrong==0).all()
    assert (result_tables['costs'].cache_display_disagreement==0).all()
    # Alternate count-based full-run agreement implementation for the focal cell.
    shards=sorted((root/'cases').glob('attempts_acs_boost_[0-9][0-9]-of-*.parquet'))
    cols=['rep','pairs','method','case_index','emitted','signed_code','signed_correct','min_contrast','split_half']
    s=pd.concat([pd.read_parquet(p,columns=cols) for p in shards],ignore_index=True).query('pairs==8 and method=="antithetic"')
    def focal(t):
        return t.query('dataset=="acs" and model=="boost" and pairs==8 and method=="antithetic"')
    one=s[s.rep==8]
    rx=focal(a).iloc[0]
    assert len(one)==rx.dedicated_attempt_n
    assert one.emitted.sum()==rx.dedicated_attempt_n-rx.dedicated_nonemitted_n
    assert int((~one.signed_correct).sum())==rx.dedicated_fail_n
    agreed=wrong_agreed=total=0
    for _,t in s.groupby('case_index'):
        py=t[t.emitted]
        c=Counter(py.signed_code); w=Counter(py.loc[~py.signed_correct,'signed_code'])
        agreed+=sum(n*(n-1)//2 for n in c.values())
        wrong_agreed+=sum(n*(n-1)//2 for n in w.values())
        total+=len(t)*(len(t)-1)//2
    ag=focal(result_tables['agreement']).iloc[0]
    assert (agreed,wrong_agreed,total)==(ag.n_agreeing_pairs,ag.n_wrong_agreeing_pairs,ag.n_distinct_pairs)
    lock=read_json(root/'calibration_lock.json')
    chosen=next(r for r in lock['rules'] if (r['dataset'],r['model'],r['pairs'])==('acs','boost',8))
    policies=focal(result_tables['policies']).set_index('policy')
    def accepted(policy):
        r=chosen['rules'][policy]
        q=one.emitted & np.isfinite(one.min_contrast)
        if r['mode']=='all_finite': return q
        if r['mode']=='none': return q&False
        rng=np.array([rng_u('policy-acceptance','acs','boost',8,policy,int(c),8) for c in one.case_index])
        return q & ((one.min_contrast>r['cut']) | ((one.min_contrast==r['cut'])&(rng<r['tie_probability'])))
    for pol,selected in [('split_half',one.emitted&one.split_half.eq(True))]+[
            (k,accepted(k)) for k in ('min_contrast_match','min_contrast_65')]:
        assert int(selected.sum())==policies.loc[pol,'dedicated_coverage_n']
        assert int((selected&~one.signed_correct).sum())==policies.loc[pol,'dedicated_risk_n']
    print(f"Verified all {len(expected)} objects; focal independent count reconstruction passed.")


def verify_preparation(prepared,lock_dir):
    """Strict same-environment check of regenerated private data selections and fits."""
    dev=read_json(lock_dir/'development_lock.json')
    fresh=lock_identity(prepared)
    # Fitting wall and CPU times are expected to differ; check every other fit field.
    reference=read_json(lock_dir/'as_run_setup.json')['data']
    dated={'fit_seconds','fit_cpu_seconds'}
    for name,sha in fresh.items():
        if not name.endswith('_fits.json'):
            if sha!=dev['input_hashes'][name]: raise ValueError(f'different regenerated fit or split bytes: {name}')
        else:
            ds=name.split('_')[0]
            def scientific_fields(fits):
                return {key:{k:v for k,v in fit.items() if k not in dated} for key,fit in fits.items()}
            if scientific_fields(read_json(prepared/name))!=scientific_fields(reference[ds]['fits']):
                raise ValueError(f'different regenerated fit fields: {name}')
    print('Regenerated assignments, data manifests and serialized models match byte for byte; non-time fit metadata match.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,help='results directory, with LFS objects materialized')
    p.add_argument('--prepared',type=Path,help='optional freshly regenerated private work directory (strict same-stack check)')
    p.add_argument('--lock-dir',type=Path,default=Path('lock'),help='published development lock directory for --prepared')
    a=p.parse_args()
    verify(a.root)
    if a.prepared is not None: verify_preparation(a.prepared,a.lock_dir)

if __name__=='__main__': main()
