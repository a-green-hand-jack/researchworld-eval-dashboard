"""Reload primary inputs, independently replay invariants, and audit summaries."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import hypergeom, t as student

from audit import exact_critical
from run import PROTOCOL, simulation_cells


def assert_equal(x,y,label):
    if not np.array_equal(x,y):
        raise AssertionError(label)


def independently_replay(matrix, order, case, m, cfg, take):
    N=m['N']; n=m['n']; R=N-n; K=m['K']; looks=np.array(m['looks'])
    split=order[:,:n+looks[-1]]
    menu=np.asarray(m.get('menu',np.arange(K)))
    stakes=np.asarray(cfg['stakes'])
    alpha=m['alpha']
    keys=lambda key: case[key][take]
    for s in range(0,len(split),120):
        sel=slice(s,s+120)
        P=split[sel]
        votes=np.stack([matrix[P[:,:n],k].sum(axis=1) for k in menu],axis=1)
        scores=votes.copy()
        # Use integer lexicographic tie weights, not production np.argmax on raw counts.
        J=menu[np.argmax(K*scores-np.arange(K),axis=1)]
        ys=matrix[P,J[:,None]]
        y0=matrix[P,0]
        x=ys-y0
        sj=np.sum(ys[:,:n],axis=1)
        s0=np.sum(y0[:,:n],axis=1)
        target=np.sum(matrix[:,J],axis=0)-sj
        null_default=matrix[:,0].sum()-s0
        expected=dict(winner=J,search_correct=sj,search_default_correct=s0,
                      oracle_correct=target,oracle_default_correct=null_default,
                      winner_q=np.count_nonzero(matrix[:,J]-matrix[:,0,None],axis=0)/N,
                      winner_delta=(matrix[:,J].sum(axis=0)-matrix[:,0].sum())/N)
        trail={name: np.stack([v[:,n:n+t].sum(axis=1) for t in looks],axis=1)
               for name,v in [('audit_correct',ys),('audit_gain_count',x),
                              ('audit_discordants',(x!=0)),('audit_wins',(x==1))]}
        expected.update(trail)
        for t in m['score_sizes']:
            expected[f'fixed_audit_correct_{t}']=np.sum(ys[:,n:n+t],axis=1)
            expected[f'fixed_audit_gain_count_{t}']=np.sum(x[:,n:n+t],axis=1)
            c=expected[f'fixed_audit_correct_{t}']
            l=keys(f'fixed_acc_lo_count_{t}')[sel]
            h=keys(f'fixed_acc_hi_count_{t}')[sel]
            assert np.min(l-c)>=0 and np.max(h-c)<=R-t
            cutoff=alpha/2
            assert (hypergeom.sf(c-1,R,l,t)>=cutoff).all()
            assert (hypergeom.cdf(c,R,h,t)>=cutoff).all()
            active=l>c
            assert (hypergeom.sf(c[active]-1,R,l[active]-1,t)<cutoff).all()
            active=h<c+R-t
            assert (hypergeom.cdf(c[active],R,h[active]+1,t)<cutoff).all()
        for name,v in expected.items():
            assert_equal(v,keys(name)[sel],(m['name'],name))
        for den in m['threshold_denominators']:
            ast=np.asarray([0,*looks])
            tag=f'_d{den}'
            tau=0. if den==0 else 1/den
            # Work directly on X, as opposed to production's D coordinates.
            xt=(1.+x)/2
            prev=np.column_stack([np.zeros(len(J)),xt.cumsum(axis=1)[:,:-1]])
            bound=xt[:,:n].sum(axis=1)+(1+tau)*R/2
            u=np.clip((bound[:,None]-prev)/(N-np.arange(xt.shape[1])),0,1)
            factor=1+stakes[None,None,:]*(xt-u)[:,:,None]
            logs=np.log(factor)
            discount=np.sum(logs[:,:n,:],axis=1)-np.log(K)
            gains=np.column_stack([np.zeros(len(J),dtype=int),trail['audit_gain_count']])
            s0=np.zeros((len(J),1,len(stakes)))
            cumulative=np.concatenate([s0,np.cumsum(logs[:,n:],axis=1)[:,looks-1,:]],axis=1)
            evA=logsumexp(cumulative,axis=2)-np.log(len(stakes))
            evF=logsumexp(cumulative+discount[:,None,:],axis=2)-np.log(len(stakes))
            evH=np.logaddexp(evA,evF)-np.log(2)
            for key,scores in [('audit',evA),('pooled',evF),('hybrid',evH),('search_credit_stakes',discount)]:
                np.testing.assert_allclose(keys('log_'+key+tag)[sel],scores,atol=1e-10,rtol=1e-10)
            min_true=gains-(R-ast)
            det=(min_true>0) if den==0 else (den*min_true>R)
            methods={k:((v>-np.log(alpha))|det,ast) for k,v in [('audit',evA),('pooled',evF),('hybrid',evH)]}
            methods['search_only']=(evF[:,[0]]>-np.log(alpha),[0])
            s=x[:,:n].sum(axis=1)
            methods['naive']=((s[:,None]>0) if den==0 else (den*s[:,None]>n),[0])
            # Separate numerical formulation of the squared complement prediction SE.
            x_search=x[:,:n].astype(float)
            centered_ss=np.square(x_search-s[:,None]/n).sum(axis=1)
            qt=student.ppf(1-alpha,n-1)
            bd=s/n-qt*np.sqrt(centered_ss*N/((n-1)*n*R))
            np.testing.assert_allclose(bd,keys('reuse_t_bound'+tag)[sel],atol=1e-13,rtol=1e-13)
            methods['reuse_t']=(bd[:,None]>tau,[0])
            # Exact critical cutoffs checked independently by combinatorial enumeration
            # in test_audit; here reassemble the entire scheduled stopping policy.
            b=trail['audit_discordants']; w=trail['audit_wins']
            for k,points,spend in [('exact_group',np.arange(len(looks)),alpha/len(looks)),
                                    ('exact_fixed',[len(looks)-1],alpha)]:
                l=np.asarray(looks[points])
                rr=[]
                for point in points:
                    c=np.asarray([exact_critical(R,int(looks[point]),int(bi),den,spend) for bi in b[:,point]])
                    rr.append((w[:,point]>=c)|det[:,point+1])
                methods[k]=(np.stack(rr,axis=1),l)
            for k,(path,times) in methods.items():
                q=np.min(np.where(path & (J[:,None]!=0),times,np.inf),axis=1)
                q=np.where(np.isfinite(q),q,-1).astype(np.int16)
                assert_equal(q,keys(k+tag)[sel],(m['name'],k+tag))


def check_matrix(matrix):
    with np.load(matrix) as f:
        y=f['y']; pred=f['pred']; ids=f['ids']; g=f['gold']; n_opt=f['n_options']
        assert_equal(y,(pred==g[:,None]).astype(np.int8),'score source')
        assert len(set(ids))==len(y) and ((pred>=0)&(pred<n_opt[:,None])).all()
        source=matrix.with_name('inference.parquet')
        if source.exists():
            raw=pd.read_parquet(source)
            assert_equal(raw['question_id'].to_numpy(), np.repeat(ids,y.shape[1]),'parquet IDs')
            assert_equal(raw['template_id'].to_numpy(),np.tile(np.arange(y.shape[1]),len(ids)),'parquet templates')
            assert_equal(raw['n_options'].to_numpy(),np.repeat(n_opt,y.shape[1]),'parquet option counts')
            # Independently choose the lowest-index maximizer among eligible
            # labels from the recorded score buffer and reconcile with keys.
            logits=raw[list('ABCDEFGHIJ')].to_numpy().reshape(*y.shape,10)
            assert_equal(np.isfinite(logits),np.broadcast_to(np.arange(10)<n_opt[:,None,None],logits.shape),'available logits')
            check=np.argmax(np.nan_to_num(logits,nan=-np.inf),axis=-1)
            assert_equal(check,pred,'parquet logit argmax')
            assert_equal(raw['prediction'].to_numpy(),np.take(list('ABCDEFGHIJ'),pred).ravel(),'parquet selected labels')
    return y


def replay_set(inputs,matrix, cfg, domain):
    count=0
    paths=[]
    for fd in inputs:
        for mf in sorted(fd.glob('*.json')):
            m=json.loads(mf.read_text())
            if m.get('domain')==domain:
                paths.append((mf,m))
    expected = (len(list(simulation_cells(cfg))) if domain=='synthetic' else
                len(cfg['real']['search_sizes'])*((len(cfg['real']['menu_sizes'])-1)*cfg['real']['menu_paths']+1))
    assert len(paths)==expected,(domain,len(paths),expected)
    if domain=='real':
        y=check_matrix(matrix)
        fd=paths[0][0].parent
        with np.load(fd/'real_permutations.npz') as f:
            P=f['prefixes']
        assert len(P)==cfg['repetitions']
        rng=np.random.Generator(np.random.PCG64(cfg['real']['permutation_seed']))
        for m in P:
            assert len(np.unique(m))==len(m) and (0<=m).all() and (m<len(y)).all()
            assert_equal(m,rng.permutation(len(y))[:len(m)],'real permutation seed reconciliation')
    else:
        d=cfg['simulation']; Ns=len(d['fixed_panel_seeds'])
        ps=[]
        nmax=max(c[-1] for c in simulation_cells(cfg))
        for i in range(Ns):
            gen=np.random.Generator(np.random.PCG64([d['permutation_seed'],i]))
            ps.append(np.stack([gen.permutation(d['size'])[:nmax+d['looks'][-1]] for _ in range(cfg['repetitions']//Ns)]))
    for mf,m in paths:
        with np.load(mf.with_suffix('.npz')) as f:
            x=dict(f)
        assert len(x['winner'])==cfg['repetitions']
        if domain=='real':
            assert_equal(x['episode'],np.arange(len(P)),'real episodes'); assert (x['panel']==0).all()
            independently_replay(y,P,x,m,cfg,np.ones(len(P),dtype=bool))
        else:
            with np.load(mf.parent/(m['panel_set']+'_panels.npz')) as f:
                labs=f['panels']
            for i,P in enumerate(ps):
                selected=x['panel']==i
                assert_equal(x['episode'][selected],np.arange(len(P)),'sim episodes')
                yi=labs[i]; di=yi[:,1:]-yi[:,[0]]
                assert (np.sum(yi[:,0])==len(yi)//2 and np.isin(yi,[0,1]).all())
                assert_equal((di==1).sum(axis=0),m['panels'][i]['wins'],'panel win counts')
                assert_equal((di==-1).sum(axis=0),m['panels'][i]['losses'],'panel loss counts')
                independently_replay(yi,P,x,m,cfg,selected)
        count+=len(x['winner'])
        print('Verified full horizon',m['name'],flush=True)
    return count


def check_decision_summaries(inputs, summary, domain):
    df=pd.read_csv(summary/'decisions.csv')
    df=df[df.domain==domain]
    rs=pd.read_csv(summary/'reuse.csv')
    report_path=summary/'reports.csv'
    reports=pd.read_csv(report_path) if report_path.exists() else pd.DataFrame()
    for fd in inputs:
        for path in sorted(fd.glob('*.json')):
            m=json.loads(path.read_text())
            if m.get('domain')!=domain:
                continue
            d=df[df.cell==m['name']]
            assert len(d)>0, m['name']
            with np.load(path.with_suffix('.npz')) as f:
                R=m['N']-m['n']; n=m['n']
                g=(f['oracle_correct']-f['oracle_default_correct'])/R
                a=f['oracle_correct']/R
                reuse_g=(f['search_correct']-f['search_default_correct'])/n
                reuse_a=f['search_correct']/n
                rsrow=rs[rs.cell==m['name']].iloc[0]
                known=[np.mean(reuse_a-a), np.mean(np.abs(reuse_a-a)), np.mean(reuse_g-g), np.mean(np.abs(reuse_g-g))]
                np.testing.assert_allclose(known,rsrow[['accuracy_bias','accuracy_mae','gain_bias','gain_mae']].to_numpy(dtype=float),rtol=1e-8,atol=1e-10)
                if len(reports):
                    for r in reports[reports.cell==m['name']].itertuples():
                        alo=f[f'fixed_acc_lo_count_{r.t}']; ahi=f[f'fixed_acc_hi_count_{r.t}']
                        vc=f['oracle_correct']; ce=(alo<=vc)&(vc<=ahi)
                        assert ce.sum()==r.fresh_accuracy_coverage_count
                        ac=f[f'fixed_audit_correct_{r.t}']/r.t-a
                        ga=f[f'fixed_audit_gain_count_{r.t}']/r.t-g
                        np.testing.assert_allclose([np.mean(ac),np.mean(np.abs(ac)),np.mean(ga),np.mean(np.abs(ga)),np.mean(ahi-alo)/R],
                            [r.accuracy_fresh_bias,r.accuracy_fresh_mae,r.gain_fresh_bias,r.gain_fresh_mae,r.fresh_accuracy_width],rtol=1e-8,atol=1e-10)
                J=f['winner']; B=len(J)
                for r in d.itertuples():
                    den=0 if r.tau==0 else round(1/r.tau)
                    alt=g>r.tau
                    unadjusted=f[r.method+f'_d{den}']
                    chosen=(0<=unadjusted)&(unadjusted<=r.cap)
                    if r.method in ('naive','reuse_t','search_only'):
                        audit_calls=np.zeros(B)
                    elif r.method=='exact_fixed':
                        audit_calls=2*r.cap*(J!=0)
                    else:
                        audit_calls=2*np.minimum(np.where(unadjusted==-1,r.cap,unadjusted),r.cap)*(J!=0)
                    assert (chosen&alt).sum()==r.true_certificates
                    assert (chosen&~alt).sum()==r.false_certificates
                    assert alt.sum()==r.oracle_alternative and (B-alt.sum())==r.oracle_null
                    np.testing.assert_allclose(np.mean(audit_calls), r.mean_audit_calls,rtol=1e-8,atol=1e-8)


def check_real_nested(cases,summary,cfg):
    paths=cfg['real']['menu_paths']
    full=max(cfg['real']['menu_sizes'])
    def unpack(n,k,path):
        with np.load(cases/f'real_n{n}_k{k}_p{0 if k==full else path}.npz') as f:
            return f['search_correct'],f['oracle_correct']
    for row in pd.read_csv(summary/'nested.csv').itertuples():
        s=[];f=[]
        for p in range(paths) if row.path==-1 else [row.path]:
            small=unpack(row.n,row.K_small,p); large=unpack(row.n,row.K_large,p)
            s.extend(large[0]-small[0]); f.extend(large[1]-small[1])
        s=np.asarray(s); f=np.asarray(f)
        assert len(s)==row.episode_count
        assert np.sum(s>0)==row.strictly_improves_search and np.sum(s==0)==row.search_ties
        assert np.sum(f<0)==row.loses_fresh and np.sum(f>0)==row.wins_fresh and np.sum(f==0)==row.ties_fresh
        assert np.sum((s>0)&(f<0))==row.joint_reversals
        R=cfg['real']['size']-row.n
        np.testing.assert_allclose([s.mean()/row.n, f.mean()/R, np.mean((s>0)&(f<0))],
                                   [row.search_change,row.fresh_change,row.joint_rate],rtol=1e-8,atol=1e-10)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['real','synthetic']);p.add_argument('cases',type=Path)
    p.add_argument('--matrix',type=Path);p.add_argument('--summary',type=Path)
    p.add_argument('--protocol',type=Path,default=PROTOCOL)
    args=p.parse_args()
    cfg=json.loads(args.protocol.read_text())
    print('Checked cases:',replay_set([args.cases],args.matrix,cfg,args.mode),flush=True)
    if args.summary:
        check_decision_summaries([args.cases],args.summary,args.mode)
        if args.mode=='real':
            check_real_nested(args.cases,args.summary,cfg)
        print('Score errors, fixed-score coverage, decision counts and capped costs independently reconciled.',flush=True)
    print('Case-manifest SHA-256:',hashlib.sha256(''.join(p.name+hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(args.cases.iterdir()) if p.is_file()).encode()).hexdigest(),flush=True)


if __name__=='__main__':
    main()
