"""Evaluate all source-locked ridge/anchor candidates, without new tuning or draws."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import resource

import numpy as np
from threadpoolctl import threadpool_limits

from audit import Audit, RidgePath, moments, risk
from data import HERE, load
from run import fingerprint
from splits import outer

COMPONENTS = ('r0_pp2', 'ra_pp2', 'rp_pp2', 'rc_pp2')


def candidates(bd):
    yield dict(candidate='literal',k=0,alpha=0.,beta=0.,literal=True,
               source_best_for_k=True, inner_mse_pp2=bd['inner_strat_risk']*1e4,
               selected=bd['policy']['literal'])
    for index, d in enumerate(bd['audits']):
        for a in d['alternatives']:
            label = 'prior_k0' if not d['k'] else ('quarter' if index==1 else 'half') + f'_a{a["alpha"]:g}'
            selected = (not bd['policy']['literal'] and d['k']==bd['policy']['k']
                        and a['alpha']==bd['policy']['alpha'])
            if selected:
                assert bd['policy']['beta']==a['beta']
            yield dict(candidate=label, k=d['k'],alpha=a['alpha'],beta=a['beta'],literal=False,
                       source_best_for_k=a['alpha']==d['alpha'],inner_mse_pp2=a['inner_risk']*1e4,
                       selected=bool(selected))


def evaluate(x, m, z):
    """Outer truth only in evaluation; source model and beta fixed before scoring."""
    y = x[m['rows_test']]
    np.testing.assert_array_equal(y.sum(axis=1),z['n_correct'])
    rd = RidgePath(x[m['rows_train']],max(map(int,m['budgets'])))
    ans={}
    for b, bd in m['budgets'].items():
        assert np.array_equal(rd.anchors[:int(b)],bd['ridge_items'])
        opts = list(candidates(bd))
        assert len(opts)==8 and sum(q['selected'] for q in opts)==1
        design_map={d['k']:d for d in bd['audits']}
        base=z[f'b{b}_k0_prior_mom'][:,0]
        cache={}
        values=[]
        for a in opts:
            k = a['k']
            d = design_map[k]
            if k not in cache:
                p = f'b{b}_k{k}_'
                anchors = np.array(d['items'],dtype=int)
                assert np.array_equal(rd.anchors[:k],anchors)
                design = Audit(anchors,tuple(np.array(g) for g in d['strata']),np.array(d['nh']),m['n_items'])
                prior = z[p+'prior_mom']
                cache[k] = (design, y[:,anchors], prior[:,0], risk(prior,d['prior_beta']), z[p+'cond_mom'])
            design,bits,ra,rp,mom_best = cache[k]
            if a['literal']:
                parts = (base, base, base, base)
            else:
                if a['source_best_for_k']:
                    mom = mom_best
                else:
                    pred = rd.decoder(k,a['alpha']).predict(bits)
                    mom = moments(design,y,pred)
                    np.testing.assert_allclose(mom[:,0],ra,atol=1e-14,rtol=1e-12)
                rc = risk(mom,a['beta'])
                parts = (base,ra,rp,rc)
            values.append(np.stack(parts,axis=-1)*1e4)
        ans[f'b{b}_risk'] = np.asarray(values)
        ans[f'b{b}_labels'] = np.array([p['candidate'] for p in opts])
    return ans


def load_grid(path, m, z):
    opts, zz = {}, {}
    with np.load(path,allow_pickle=False) as g:
        assert g['case_sha256'].item()==m['payload_sha256']
        assert np.array_equal(z['rows'],g['rows'])
        for b, bd in m['budgets'].items():
            opts[b] = list(candidates(bd))
            assert np.array_equal(g[f'b{b}_labels'],[p['candidate'] for p in opts[b]])
            v = g[f'b{b}_risk']
            assert v.shape==(8,len(z['rows']),len(COMPONENTS)) and np.all(v>=0) and np.isfinite(v).all()
            assert np.allclose(v[:, :, 0],z[f'b{b}_k0_prior_mom'][None,:,0]*1e4,rtol=1e-12,atol=1e-10)
            zz[b] = v
    return opts, zz


def work(data, cases, out, smoke=False):
    t0,c0=perf_counter(),process_time()
    out.mkdir(parents=True,exist_ok=True)
    lock = json.loads((HERE/'data_lock.json').read_text())
    by_bench=defaultdict(list)
    digest=hashlib.file_digest
    for p in sorted(cases.glob('*.json')):
        m=json.loads(p.read_text())
        by_bench[m['benchmark']].append((p,m))
    if not by_bench:
        raise FileNotFoundError(cases)
    for b, batch in by_bench.items():
        fn=f'scores/{b}.jbl'
        assert digest((data/fn).open('rb'),'sha256').hexdigest()==lock['files'][fn]['sha256']
        x,names=load(data,b)
        if smoke:
            # run.py --smoke uses row indices into the first outer source partition.
            assert all(m['draws']==8 for _,m in batch)
            x=x[next(outer(names,len(x),b))[3]]
        else:
            assert all(m['draws']==256 for _,m in batch)
        for p,m in batch:
            assert fingerprint()==m['fingerprint']
            case=p.with_suffix('.npz')
            assert digest(case.open('rb'),'sha256').hexdigest()==m['payload_sha256']
            dest=out/case.name
            with np.load(case,allow_pickle=False) as z:
                if dest.exists():
                    load_grid(dest,m,z)
                    continue
                grid=evaluate(x,m,z)
                tmp=dest.with_suffix('.tmp')
                with tmp.open('wb') as fh:
                    np.savez_compressed(fh,case_sha256=m['payload_sha256'],rows=z['rows'],**grid)
                os.replace(tmp,dest)
                load_grid(dest,m,z)
    print(json.dumps(dict(stage='source_locked_candidate_grid',shards=sum(map(len,by_bench.values())),
                          elapsed_s=perf_counter()-t0,cpu_s=process_time()-c0,
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--smoke',action='store_true')
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        work(args.data,args.cases,args.out,args.smoke)
