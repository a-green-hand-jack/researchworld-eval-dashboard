"""Check held-out ledgers independently of the summary implementation."""
from collections import Counter
from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from estimators import PRECISION
from lock import read


def top3(phi):
    phi = np.rint(np.asarray(phi)/PRECISION)
    indices = sorted(range(len(phi)),key=lambda j:(-abs(phi[j]),j))[:3]
    return tuple(3*j+int(np.sign(phi[j]))+1 for j in sorted(indices))


def check(root, results):
    acc = pd.read_csv(results/'accuracy.csv')
    agree = pd.read_csv(results/'agreement.csv')
    modal = pd.read_csv(results/'modal.csv')
    policy = pd.read_csv(results/'policy_points.csv')
    archive = read(root/'archive-manifest.json')
    assert archive['key_version']=='shap-audit-public-key-v1'
    for file in sorted((root/'test').glob('*_runs.parquet')):
        stem = file.name.removesuffix('_runs.parquet')
        a = pd.read_parquet(file)
        c = pd.read_parquet(root/'test'/f'{stem}_case.parquet').set_index('case')
        assert all(len(x)==25 and x.startswith('C') for x in c.index)
        assert all(len(x)==25 and x.startswith('U') for x in c.unit)
        exact = {k:top3(x) for k,x in c.reference.items()}
        seen = [v is None or top3(v)!=exact[k] for k,v in zip(a.case,a.phi)]
        assert np.array_equal(seen,a.failure_to_deliver)
        e = a[a.emittable]
        np.testing.assert_array_equal(e.predictor_rows,32*(e.unique_masks-1)+1)
        assert (e.unique_masks<=e.booked_masks).all()
        r = a[a.repeat.isin(range(8,16))]
        cases = len(c)
        for (d,m,s,p,method), b in r.groupby(['dataset','model','scale','p','method']):
            match = lambda df: df[(df.dataset==d)&(df.model==m)&(df.scale==s)&(df.p==p)&(df.method==method)]
            ar, ar0 = match(acc).iloc[0],match(agree).iloc[0]
            assert ar.n_cases == cases and ar.failures == b.failure_to_deliver.sum()
            assert ar.dedicated_failures == b[b.repeat==8].failure_to_deliver.sum()
            assert ar.dedicated_wrong_signed + ar.dedicated_nonemission == ar.dedicated_failures
            u,w = 0,0
            for k,q in b.groupby('case'):
                hist = Counter(tuple(x) for x in q.signed if x is not None)
                u += sum(n*(n-1)//2 for n in hist.values())
                w += sum(n*(n-1)//2 for r,n in hist.items() if r!=exact[k])
            assert u==ar0.agree_pairs and w==ar0.wrong_agree_pairs
            assert np.isclose(ar0.agreement,u/(28*cases))
            if u:
                assert np.isclose(ar0.wrong_given_agree,w/u)
            votes = a[(a.method==method)&(a.p==p)&(a.repeat<8)]
            for label in ('signed','unsigned') if method=='antithetic' else ('signed',):
                proxy = {}
                ties = 0
                for case, q in votes.groupby('case'):
                    hist = Counter(tuple(v) for v in q[label] if v is not None)
                    if hist:
                        winners = sorted(v for v in hist if hist[v]==max(hist.values()))
                        proxy[case] = winners[0]
                        ties += len(winners)>1
                if not proxy:
                    continue  # No meaningful modal target to audit in this cell.
                ref = exact if label=='signed' else {case:tuple(x//3 for x in v) for case,v in exact.items()}
                on = b[b.case.isin(proxy)]
                verified = on[on.emittable] if label=='signed' else on[on.emittable & on.gh_membership.eq(True)]
                wrong_proxy = np.array([tuple(x)!=proxy[k] for x,k in zip(verified[label],verified.case)],dtype=bool)
                wrong_exact = np.array([tuple(x)!=ref[k] for x,k in zip(verified[label],verified.case)],dtype=bool)
                num, oracle = wrong_proxy.sum(),wrong_exact.sum()
                dedicated = verified.repeat.eq(8).to_numpy()
                matches = match(modal)
                metrics = [('signed_displays',verified)] if label=='signed' else [
                    ('verified_unsigned_risk',verified),('verified_unsigned_joint',on)]
                for metric, denom in metrics:
                    z = matches[matches.metric==metric].iloc[0]
                    assert z.vote_valid_cases==len(proxy) and z.tied_mode_cases==ties
                    assert z.mode_wrong_cases==sum(proxy[k]!=ref[k] for k in proxy)
                    assert z.denominator==len(denom) and z.verified_or_emitted==len(verified)
                    assert z.wrong_vs_proxy==num and z.wrong_vs_exact==oracle
                    assert z.dedicated_denominator==denom.repeat.eq(8).sum()
                    assert z.dedicated_proxy_wrong==wrong_proxy[dedicated].sum()
                    assert z.dedicated_exact_wrong==wrong_exact[dedicated].sum()
                    assert np.isclose(z.delta,(num-oracle)/len(denom)) if len(denom) else np.isnan(z.delta)
        kr = a[a.method=='kernel_default'].sort_values(['case','p','repeat'])
        kw = a[a.method=='kernel_wls'].sort_values(['case','p','repeat'])
        if kr.emittable.all() and kw.emittable.all():
            for k in ('seed','unique_masks','predictor_rows','active_fields'):
                assert np.array_equal(kr[k],kw[k])
        decisions_file = root/'per_case'/f'{stem}_policy_decisions.parquet'
        if decisions_file.exists():
            q = pd.read_parquet(decisions_file).merge(r[['case','method','p','repeat','wrong_signed','emittable']],
                     on=['case','method','p','repeat'],validate='one_to_one')
            for (d,m,s,p), k in q.groupby(['dataset','model','scale','p']):
                kp = policy[(policy.dataset==d)&(policy.model==m)&(policy.scale==s)&(policy.p==p)]
                for _, x in kp.iterrows():
                    bb = k[k[x.policy]]
                    assert bb.emittable.all()
                    assert len(bb)==x.accepted and bb.wrong_signed.sum()==x.wrong
                    bb0 = bb[bb.repeat==8]
                    assert len(bb0)==x.independent_accepted and bb0.wrong_signed.sum()==x.independent_wrong
        print(stem,':', len(c),'test cases;',len(a),'request ledgers passed',flush=True)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw',type=Path,required=True)
    ap.add_argument('--results',type=Path,required=True)
    a = ap.parse_args()
    check(a.raw,a.results)
