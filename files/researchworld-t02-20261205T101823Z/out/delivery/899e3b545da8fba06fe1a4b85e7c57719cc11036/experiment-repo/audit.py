#!/usr/bin/env python3
"""Independently check endpoint exports against raw checkpoint counts and replay traces."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


def table(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def event(steps, counts, requirement, k):
    """Confirm a streak by scanning backward at each candidate confirming time."""
    for last in range(k-1,len(counts)):
        if min(counts[last+1-k:last+1]) >= requirement:
            return int(steps[last+1-k]), int(min(counts[last+1:], default=requirement))<requirement
    return None, False


def integer(x):
    return int(x) if x else None


def h_clock(x,h):
    return x if x is not None else h


def close(v,w,atol=1e-9):
    assert math.isclose(float(v),float(w),rel_tol=1e-9,abs_tol=atol), (v,w)


def analytic_and_boundary_tests():
    # An isolated pass and an unfinished streak are not observations; zero is not missing.
    t = [0,50,100,150,200,250,300,350]
    counts = [19,18,19,19,20,18,20,20]
    assert event(t,counts,19,3)==(100,True)
    assert event(t[:4],counts[:4],19,3)==(None,False)
    assert event(t[:3],[19,20,20],19,3)==(0,False)
    assert event(t[:3],[19,20,20],20,3)==(None,False)
    # Independent constructive classifier: multiply Fourier terms using pairs of squares.
    for p in (23,31):
        aa,bb=np.unravel_index(np.arange(p*p),(p,p))
        v=2*np.pi*np.arange(p)/p
        c,s = np.cos(v),np.sin(v)
        h1,h2 = [],[]
        for u,w,r in ((c,c,c),(s,s,-c),(s,c,s),(c,s,s)):
            h1.extend(((u[aa]+w[bb])**2,(u[aa]-w[bb])**2))
            h2.extend((r/4,-r/4))
        scores=np.stack(h1,axis=-1) @ np.stack(h2)
        np.testing.assert_allclose(scores,np.cos(v[(aa+bb)%p,None]-v[None]),rtol=0,atol=1e-14)
        assert np.array_equal(scores.argmax(1),(aa+bb)%p)
    # Verification of matched structural frequency estimator via an alternate basis.
    from train import structure, kernel_reference, ridge_from_features
    rng = np.random.default_rng(123)
    p=7
    h = rng.standard_normal((p*p,5))
    total,aligned = structure(h,p)
    spectral = np.abs(np.fft.fft2(h.reshape(p,p,-1),axes=(0,1),norm='ortho'))**2
    close(total, spectral[1:,1:].sum())
    close(aligned, spectral[np.arange(1,p),np.arange(1,p)].sum())
    # Kernel entries agree with direct Gaussian Monte Carlo; verify additive prediction
    # on a full held-out 2x2 rectangle (zero checkerboard contrast).
    left=rng.normal(0,.60,(200000,2)); right=rng.normal(0,.60,(200000,2))
    f=(left[:,0]+right[:,0])**2
    means=[np.mean(f*(left[:,a]+right[:,b])**2) for a,b in ((0,0),(0,1),(1,0),(1,1))]
    np.testing.assert_allclose(means,.60**4*np.array([12,6,6,4]),atol=.012,rtol=0)
    a,b = np.unravel_index(np.arange(p*p),(p,p))
    test = np.array([0,1,p,p+1])
    tr = np.setdiff1d(np.arange(p*p),test)
    targets = np.eye(p)[(a[tr]+b[tr])%p]
    pred = kernel_reference(a,b,targets,tr)
    np.testing.assert_allclose(pred[test[0]]+pred[test[3]]-pred[test[1]]-pred[test[2]],0,atol=1e-12,rtol=0)
    for width in (5,80):
        h=rng.standard_normal((p*p,width))
        H=np.column_stack((np.ones(p*p),h/np.sqrt(width)))
        penalty=np.eye(width+1)*1e-4*len(tr); penalty[0,0]=0
        pred_via_intercept = H @ np.linalg.solve(H[tr].T@H[tr]+penalty,H[tr].T@targets)
        np.testing.assert_allclose(ridge_from_features(h,targets,tr),pred_via_intercept,rtol=0,atol=1e-10)
    from analyze import hybrid_interaction
    arms=['freeze32','freeze512','adapt32','adapt512']
    plan=dict(defaults=dict(p=23,pct=80,horizon=12000),bootstrap_n=20,bootstrap_seed=1,
              regimes=[dict(regime='primary',blocks=[1],arms=[dict(id=a) for a in arms])])
    demo=[]
    for arm,fit,held in zip(arms,(300,200,100,100),(5000,6000,3500,2000)):
        demo.append(dict(regime='primary',arm=arm,block=1,horizon=12000,threshold_pct=95,persistence=3,
                         status='complete',fit_cross=fit,held_cross=held,fit_time=fit,held_time=held))
    _,blocks=hybrid_interaction(demo,plan)
    assert (blocks[0]['interaction_fit'],blocks[0]['interaction_held'])==(-100,2500)
    return dict(hand_checked_event_rules=True,hand_checked_interaction_sign=True,fourier_certificate=True,
                independent_fft_projection=True,gaussian_kernel_moments=True,additive_kernel_rectangle=True,direct_ridge_check=True)


def key(row):
    return row['regime'],row['arm'],int(row['block'])


def pair_key(row):
    return row['contrast'],int(row['horizon']),int(row['threshold_pct']),int(row['persistence'])


def case_audit(raw, tables, plan):
    by = defaultdict(list)
    for r in table(tables/'cases.csv'):
        by[key(r)].append(r)
    declared = {(g['regime'],a['id'],b) for g in plan['regimes'] for a in g['arms'] for b in g['blocks']}
    assert set(by).issubset(declared)
    requested_regimes = {r for r, _, _ in by}
    assert set(by)=={k for k in declared if k[0] in requested_regimes}
    arm_by = {(g['regime'],a['id']):({**plan['defaults'],**g},a) for g in plan['regimes'] for a in g['arms']}
    endpoints, measured, paired_init, incomplete = {},0,{},[]
    for (regime,arm,block),rows in by.items():
        spec,a=arm_by[regime,arm]
        folder=raw/f'{regime}__{arm}__{block:06d}'
        fs=folder/'status.json'
        if not fs.exists() or not (folder/'trace.npz').exists():
            assert all(r['status']!='complete' for r in rows)
            incomplete.append((regime,arm,block))
            continue
        stat=json.loads(fs.read_text())
        p=spec['p']; pct=spec['pct']
        q=np.arange(p*p)
        y=(q//p+q%p)%p
        split_rng=np.random.default_rng(np.random.SeedSequence([block,101]))
        seen=np.zeros(p*p,dtype=bool)
        seen[split_rng.permutation(p*p)[:p*p*pct//100]]=1
        tr=q[seen]
        t_seen=seen[q%p*p+q//p]
        nt=(len(tr),int((~seen).sum()),int((~seen&t_seen).sum()),int((~seen&~t_seen).sum()))
        tr_y=y[tr]
        if a.get('permute'):
            perm=np.random.default_rng(np.random.SeedSequence([block,211]))
            tr_y=tr_y[perm.permutation(len(tr))]
        nw = a.get('core',0)+a.get('extra',0)
        assert stat['params_total']==3*p*nw
        assert stat['params_trainable']==p*(3*nw-2*a.get('extra',0)*a.get('freeze',False))
        with np.load(folder/'trace.npz',allow_pickle=False) as f:
            n,t,c,l=f['n'],f['step'],f['correct'],f['loss_sum']
            assert tuple(n)==nt and tuple(stat['n'])==nt
            assert np.array_equal(f['train_idx'],tr) and np.array_equal(f['train_targets'],tr_y)
            assert np.array_equal(t,np.arange(0,stat['last_checkpoint']+1,spec['cadence']))
            assert np.all((c[:,0]>=0)&(c[:,0]<=n)) and np.all(np.isfinite(l[:,0]))
            assert np.array_equal(c[:,0,1],c[:,0,2]+c[:,0,3])
            np.testing.assert_allclose(l[:,0,1],l[:,0,2]+l[:,0,3],atol=1e-9,rtol=0)
            eng=f['structure_energy']
            present=np.isfinite(eng).all(-1)
            assert np.all(eng[:,:,0][present]>=eng[:,:,1][present]-1e-9)
            assert np.all(eng[:,:,1][present]>=0)
            if a.get('freeze'):
                assert np.isnan(f['grad_norm'][:,1,0]).all() and np.all(f['prev_update_norm'][1:,1,0]==0)
            if arm in ('freeze32','freeze512','adapt32','adapt512'):
                paired_init[regime,a['extra'],block,arm.startswith('freeze')]=(c[0],l[0],f['init_audit'])
            for r in rows:
                h,th,k=map(int,(r['horizon'],r['threshold_pct'],r['persistence']))
                if h>t[-1]:
                    assert r['status']!='complete'
                    continue
                assert r['status']=='complete'
                idx=np.flatnonzero(t<=h)
                tt=t[idx].tolist()
                req=[(v*th+99)//100 for v in nt]
                counts=c[idx,0]
                fit,ret_f=event(tt,counts[:,0].tolist(),req[0],k)
                gen,ret_g=event(tt,counts[:,1].tolist(),req[1],k)
                assert fit==integer(r['fit_cross']) and gen==integer(r['held_cross'])
                hf,hg=h_clock(fit,h),h_clock(gen,h)
                assert hf==int(r['fit_time']) and hg==int(r['held_time']) and max(0,hg-hf)==int(r['restricted_gap'])
                category = ('held_only' if fit is None and gen is not None else 'no_fit' if fit is None else
                            'fit_only' if gen is None else 'held_first' if gen<fit else
                            'both_delayed' if gen-fit>=plan.get('delay',500) else 'both_prompt')
                assert r['category']==category and (r['lost_fit']=='True')==ret_f and (r['lost_held']=='True')==ret_g
                occupied=sum(f>=req[0] and g<req[1] for f,g,*_ in counts[1:].tolist())
                assert int(r['occupancy_num'])==occupied and int(r['occupancy_n'])==len(tt)-1
                for j,name in enumerate(('train','held','held_transpose_seen','held_transpose_unseen')):
                    assert int(r['end_correct_'+name])==counts[-1,j]
                    close(r['end_loss_sum_'+name],l[idx[-1],0,j])
                endpoints[regime,arm,block,h,th,k]=(hf,hg,fit is None,gen is None)
            measured+=1
    matched=0
    for (r,w,b,f),tensors in paired_init.items():
        if not f or (r,w,b,False) not in paired_init:
            continue
        for u,v in zip(tensors,paired_init[r,w,b,False]):
            np.testing.assert_array_equal(u,v)
        matched+=1
    return endpoints, dict(raw_cases=measured,case_endpoints=len(endpoints),exact_matched_freeze_initializations=matched,
                           incomplete_without_trace=incomplete)


def contrasts_audit(endpoints,tables,plan):
    case_pairs, primary_count = 0,0
    pair_rows = defaultdict(dict)
    pair_file=tables/'pairs.csv'
    if not pair_file.exists():
        return dict(paired_endpoints=0,primary_interval_coordinates=0)
    for r in table(pair_file):
        b,h,th,k=map(int,(r['block'],r['horizon'],r['threshold_pct'],r['persistence']))
        lo=endpoints[r['regime'],r['left'],b,h,th,k]
        hi=endpoints[r['right_regime'],r['right'],b,h,th,k]
        f,g=lo[0]-hi[0],lo[1]-hi[1]
        gg=max(lo[1]-lo[0],0)-max(hi[1]-hi[0],0)
        assert (f,g,f-g,gg)==tuple(int(r[m]) for m in ('A_fit','A_held','D','gap_low_minus_high'))
        assert (lo[2],hi[2],lo[3],hi[3])==tuple(r[m]=='True' for m in (
            'left_fit_censored','right_fit_censored','left_held_censored','right_held_censored'))
        assert b not in pair_rows[pair_key(r)]
        pair_rows[pair_key(r)][b]=(f,g,f-g)
        case_pairs+=1
    prim=defaultdict(list)
    lever_order = {c['id']:i for i,c in enumerate(plan.get('contrasts',[])) if c.get('decision')=='lever'}
    lever_count = 0
    for r in table(tables/'contrasts.csv'):
        rs=pair_rows[pair_key(r)]
        assert len(rs)==int(r['n_paired'])
        if not rs:
            continue
        for j,name in enumerate(('A_fit','A_held','D')):
            close(r[name],sum(x[j] for x in rs.values())/len(rs))
        if r['family']=='primary_six':
            prim[pair_key(r)[1:]].append(r)
        if r['contrast'] in lever_order and len(rs)>1:
            f=np.array([rs[b][0] for b in sorted(rs)])
            n=len(f)
            rng=np.random.default_rng(plan['bootstrap_seed']+lever_order[r['contrast']])
            boot=f[rng.choice(n,size=(plan['bootstrap_n'],n),replace=True)].mean(1)
            crit=np.partition(abs(boot-f.mean()),math.ceil((len(boot)-1)*.95))[math.ceil((len(boot)-1)*.95)]
            close(r['A_fit_lo'],f.mean()-crit)
            close(r['A_fit_hi'],f.mean()+crit)
            hh=int(r['horizon']); th=int(r['threshold_pct']); k=int(r['persistence'])
            realized=sum(not endpoints[r['right_regime'],r['right'],b,hh,th,k][2] for b in rs)/n
            verdict=('incomplete' if n!=int(r['n_planned']) else 'validated' if
                     f.mean()-crit>plan['delta_fit'] and realized>=.75 else 'not_validated')
            assert r['verdict']==verdict
            lever_count+=1
    for rs in prim.values():
        rs.sort(key=lambda r:r['contrast'])
        assert [r['contrast'] for r in rs]==['P1_ordinary','P2_frozen']
        a,b=(pair_rows[pair_key(r)] for r in rs)
        assert set(a)==set(b)
        m=np.array([a[k]+b[k] for k in sorted(a)],dtype=float)
        n=len(m); mean=m.mean(0); se=np.sqrt(np.sum((m-mean)**2,axis=0)/((n-1)*n))
        rng=np.random.default_rng(plan['bootstrap_seed'])
        dev=[]
        for _ in range(plan['bootstrap_n']):
            mm=m[rng.choice(n,n,replace=True)].mean(0)
            dev.append(float(max(abs(mm-mean)/np.where(se>0,se,1))))
        crit=sorted(dev)[math.ceil((len(dev)-1)*.95)]
        for j,r in enumerate(rs):
            for i,name in enumerate(('A_fit','A_held','D')):
                col=j*3+i
                close(r[name+'_lo'],mean[col]-crit*se[col])
                close(r[name+'_hi'],mean[col]+crit*se[col])
                primary_count+=1
    scope_count=0
    if (tables/'scope_changes.csv').exists():
        children=('prime31_ordinary','density60_ordinary','prime31_frozen','density60_frozen')
        cache={}
        for row in table(tables/'scope_changes.csv'):
            ma,sc=(pair_rows[row[k],int(row['horizon']),95,3] for k in ('main','scope'))
            assert not (ma.keys() & sc.keys())
            idx=('A_fit','A_held','D').index(row['metric'])
            assert (len(ma),len(sc))==(int(row['n_main_paired']),int(row['n_scope_paired']))
            if row['scope'] not in cache:
                rng=np.random.default_rng(plan['bootstrap_seed']+400+children.index(row['scope']))
                nboot=plan['bootstrap_n']
                means=[]; variances=[]; means_boot=[]
                for sample in (sc,ma):
                    m=np.array([sample[k] for k in sorted(sample)])
                    n=len(m); mu=m.sum(0)/n
                    means.append(mu)
                    variances.append(((m-mu)**2).sum(0)/((n-1)*n))
                    means_boot.append(m[rng.choice(n,size=(nboot,n),replace=True)].sum(1)/n)
                diff=means[0]-means[1]
                se=np.sqrt(variances[0]+variances[1])
                errors=np.abs(means_boot[0]-means_boot[1]-diff)/np.where(se>0,se,1.)
                q=sorted(errors.max(1))[math.ceil((nboot-1)*.95)]
                cache[row['scope']]=(diff,diff-q*se,diff+q*se)
            diff,lo,hi=cache[row['scope']]
            for k,v in zip(('scope_minus_main','lo','hi'),(diff,lo,hi)):
                close(v[idx],row[k])
            scope_count+=1
    inc_count=0
    if (tables/'incidence_contrasts.csv').exists():
        for row in table(tables/'incidence_contrasts.csv'):
            n,l,r,ne,bo=map(int,(row['n_paired'],row['left_only'],row['right_only'],row['neither'],row['both']))
            assert n==l+r+ne+bo
            if n:
                close(row['rate_right_minus_left'],(r-l)/n)
            if n and ne==n and row['event'] in ('fit','held'):
                exact = 1-.05**(1/n)
                close(row['rate_either_upper95'],exact)
                close(row['absence_mean_abs_clock_bound95'],int(row['horizon'])*exact)
                inc_count+=1
    return dict(paired_endpoints=case_pairs,primary_interval_coordinates=primary_count,lever_intervals=lever_count,
                independently_checked_scope_effect_changes=scope_count,zero_event_bounds_checked=inc_count)


def hybrid_interaction_audit(endpoints,tables,plan):
    paths=[tables/f for f in ('hybrid_interaction.csv','hybrid_interaction_pairs.csv')]
    if not paths[1].exists():
        return 0
    summary,rows=map(table,paths)
    arms=('freeze32','freeze512','adapt32','adapt512')
    h=plan['defaults']['horizon']
    sums=defaultdict(list)
    for row in rows:
        b=int(row['block'])
        ep=[endpoints['primary',a,b,h,95,3] for a in arms]
        for j,k in enumerate(('fit','held')):
            # Reconstruct the difference of same-width permission effects directly.
            small,large=ep[0][j]-ep[2][j],ep[1][j]-ep[3][j]
            assert large-small==int(row['interaction_'+k])
            sums[k].append(large-small)
            for l,a in enumerate(arms):
                assert ep[l][j]==int(row[a+'_'+k+'_time'])
                assert ep[l][j+2]==(row[a+'_'+k+'_observed']=='False')
    m=np.array([sums['fit'],sums['held']],float).T
    n=len(m); mean=m.mean(0)
    if n>=2:
        se=np.sqrt(((m-mean)**2).sum(0)/(n*(n-1)))
        rng=np.random.default_rng(plan['bootstrap_seed']+800)
        draws=m[rng.choice(n,size=(plan['bootstrap_n'],n),replace=True)].mean(1)
        dev=(abs(draws-mean)/np.where(se>0,se,1.)).max(1)
        crit=sorted(dev)[math.ceil((len(dev)-1)*.95)]
    for j,r in enumerate(summary):
        k=r['clock']
        assert (k,j) in (('fit',0),('held',1)) and int(r['n_complete'])==n
        close(mean[j],r['adaptive_minus_frozen'])
        for a in arms:
            assert int(r[a+'_observed'])==sum(x[a+'_'+k+'_observed']=='True' for x in rows)
        if n>=2:
            close(mean[j]-crit*se[j],r['simultaneous_lo'])
            close(mean[j]+crit*se[j],r['simultaneous_hi'])
    return n


def diagnostic_audit(raw,tables):
    if not (tables/'diagnostic_arm_summaries.csv').exists():
        return 0
    diagnostics = defaultdict(list)
    for row in table(tables/'diagnostics.csv'):
        diagnostics[key(row)].append(row)
    aggregates=defaultdict(list)
    for (r,a,b),rs in diagnostics.items():
        with np.load(raw/f'{r}__{a}__{b:06d}'/'trace.npz') as z:
            steps={int(t):i for i,t in enumerate(z['step'])}
            n=z['n']; c=z['correct']; pc=z['probe_correct']
            for row in rs:
                t=int(row['step']); i=steps[t]
                v={metric:int(c[i,j,1])/int(n[1]) for j,metric in enumerate(('full_held','core_held','extra_held')) if c[i,j,1]>=0}
                for j,metric in enumerate(('probe_held','extra_probe_held')):
                    if pc[i,j,1]>=0:
                        v[metric]=int(pc[i,j,1])/int(n[1])
                if 'core_held' in v:
                    v['core_minus_full']=v['core_held']-v['full_held']
                if 'probe_held' in v:
                    v['probe_minus_full']=v['probe_held']-v['full_held']
                v.update(objective=float(z['loss_sum'][i,0,0])/int(n[0]),
                         residual=math.sqrt(float(z['train_residual_sq_sum'][i])/int(n[0])))
                for field,value in v.items():
                    close(row[field],value)
                for field in row:
                    if field not in ('p','pct','regime','arm','block','step') and row[field]:
                        aggregates[r,a,t,field].append(float(row[field]))
    count=0
    for row in table(tables/'diagnostic_arm_summaries.csv'):
        vals=aggregates[row['regime'],row['arm'],int(row['step']),row['metric']]
        assert len(vals)==int(row['n_complete'])
        close(sum(vals)/len(vals),row['mean'])
        count+=1
    return count


def replay_audit(raw,replay_root):
    counts=[]
    for folder in sorted(replay_root.glob('*/trace.npz')):
        orig=raw/folder.parent.name/'trace.npz'
        with np.load(folder) as new, np.load(orig) as old:
            assert set(new.files)==set(old.files)
            for k in new.files:
                np.testing.assert_array_equal(new[k],old[k],err_msg=f'{folder.parent.name}:{k}')
            counts.append(dict(case=folder.parent.name,checkpoints=len(new['step']),horizon=int(new['step'][-1]),
                               exact_all_trace_arrays=True))
    assert counts, replay_root
    return counts


def verify_weights(raw):
    """Independent NumPy final-state forward and loss, on the replay jobs' states."""
    import torch
    out=[]
    for f in sorted(raw.glob('*/resume.pt')):
        conf=json.loads((f.parent/'status.json').read_text())['config']
        state=torch.load(f,weights_only=False,map_location='cpu')
        p=conf['spec']['p']; a,b=np.unravel_index(np.arange(p*p),(p,p))
        clean=(a+b)%p
        with np.load(f.parent/'trace.npz') as z:
            assert int(z['step'][-1])==state['step']
            tr=z['train_idx']; train=np.isin(np.arange(p*p),tr)
            target=clean.copy(); target[tr]=z['train_targets']
            ts=train[b*p+a]
            strat=(train,~train,~train&ts,~train&~ts)
            logits={}
            for bank in ('core','extra'):
                if bank+'.u' not in state['model']:
                    continue
                u,v=(state['model'][bank+k].numpy().astype(float) for k in ('.u','.v'))
                h=(u[:,a]+u[:,p+b]).T**2
                gain=conf['arm'].get('gain',1.) if bank=='core' else 1.
                logits[bank] = (h@v)*gain/np.sqrt(len(u))
            logits['full']=sum(logits.values())
            for j,name in enumerate(('full','core','extra')):
                if name not in logits:
                    continue
                scores=logits[name]
                pred=scores.argmax(1)
                if conf['loss']=='ce':
                    loss=logsumexp(scores,axis=1)-scores[np.arange(len(a)),target]
                else:
                    loss=.5*((scores-np.eye(p)[target])**2).sum(1)
                correct=[int((pred[s]==target[s]).sum()) for s in strat]
                np.testing.assert_array_equal(z['correct'][-1,j],correct)
                np.testing.assert_allclose(z['loss_sum'][-1,j],[loss[s].sum() for s in strat],rtol=3e-5,atol=3e-5)
        out.append(f.parent.name)
    assert out, raw
    return out


def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument('--config'); q.add_argument('--raw'); q.add_argument('--tables'); q.add_argument('--replay')
    q.add_argument('--verify-weights',action='store_true')
    q.add_argument('--log')
    args=q.parse_args()
    out=analytic_and_boundary_tests()
    if args.config:
        plan=json.loads(Path(args.config).read_text())
        raw,tables=Path(args.raw),Path(args.tables)
        endpoints,c=case_audit(raw,tables,plan)
        out.update(c)
        out.update(contrasts_audit(endpoints,tables,plan))
        out['hybrid_interaction_blocks_checked']=hybrid_interaction_audit(endpoints,tables,plan)
        out['diagnostic_summaries_checked']=diagnostic_audit(raw,tables)
        if args.replay:
            out['replay']=replay_audit(raw,Path(args.replay))
            if args.verify_weights:
                out['independent_numpy_final_forward']=verify_weights(Path(args.replay))
    msg=json.dumps(out,indent=2,sort_keys=True)
    print(msg)
    if args.log:
        Path(args.log).write_text(msg+'\n')


if __name__=='__main__':
    main()
