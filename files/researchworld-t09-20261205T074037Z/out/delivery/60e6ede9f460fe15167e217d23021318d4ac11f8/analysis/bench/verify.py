"""Independent numeric checks for significant definitions plus replay of delivered shards."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.integrate import trapezoid
from scipy.special import ndtr, logsumexp

from . import estimators as est
from .graphs import SPECS, describe_partition, load_graph, rng, write_json
from .run import METHODS, one_draw
from .summarize import read_confirm


def raw_arm(u,y):
    if not len(u): return None
    if np.max(u)==0: return np.array([y.mean(),0.])
    if np.ptp(u) <= 1.e-10: return None
    return np.linalg.lstsq(np.column_stack((np.ones(len(u)),u)),y,rcond=None)[0]


def window_reference(z,u,fold,y):
    gammas=[]
    scores=[]
    for a in (0,1):
        ga=[]; va=[]
        own = z==a
        for h in est.H:
            i = own&(u<=h)
            if raw_arm(u[i],y[i]) is None:
                ga.append(None); va.append(np.inf); continue
            gamma = np.zeros(len(u))
            gamma[i] = np.ones(i.sum())/i.sum() if np.max(u[i])==0 else np.linalg.pinv(np.c_[np.ones(i.sum()),u[i]])[0]
            ga.append(gamma)
            v=0.
            for f in range(5):
                train = i&(fold!=f); test = own&(fold==f)
                cf = raw_arm(u[train],y[train])
                if cf is None:
                    v = np.inf; break
                v += np.square(cf[0]+u[test]*cf[1]-y[test]).sum()
            va.append(v)
        gammas.append(ga); scores.append(va)
    return gammas,np.array(scores)


def check_windows():
    z = np.repeat([0,1],12)
    u = np.array([0,0,.05,.08,.12,.18,.22,.29,.33,.56,.66,.87,0,.025,.08,.13,.18,.24,.33,.41,.55,.68,.75,.96])
    f = np.random.default_rng(11).permutation(len(z)) % 5
    yy = z+.3*u+(2*z-1)*.39*u*u + .07*np.cos(7*u)
    fit,d = est.window_fits(z,u,f,yy[:,None])
    g,cv = window_reference(z,u,f,yy)
    cand = []
    tgrid = np.sort(np.unique(np.r_[u,0,1]))
    kernels = np.maximum(u[:,None]-tgrid[None,:],0)
    for i,v0 in enumerate(g[0]):
        for j,v1 in enumerate(g[1]):
            if v0 is None or v1 is None: continue
            k0,k1 = (w@kernels for w in (v0,v1))
            assert max(k0.max(),k1.max()) < 1e-14
            gamma = v1-v0
            for w in (v0,v1):
                np.testing.assert_allclose([w.sum(),w@u],[1.,0.],atol=2e-13)
            risk = gamma@gamma + (2.4*trapezoid(abs(k0)+abs(k1),tgrid))**2
            cand.append((risk,-i,-j,gamma))
    val,i,j,w = min(cand,key=lambda c:c[:3])
    np.testing.assert_allclose(fit['win'].estimate,w@yy,rtol=1e-10)
    np.testing.assert_allclose(fit['win'].settings['work_objective'],val,rtol=1e-10)
    full = g[1][-1]-g[0][-1]
    np.testing.assert_allclose(fit['full'].estimate,full@yy,rtol=1e-10)
    np.testing.assert_allclose(d['full_variance_unit'],full@full,rtol=1e-10)
    np.testing.assert_allclose(d['full_bias_unit'],trapezoid(abs(g[0][-1]@kernels)+abs(g[1][-1]@kernels),tgrid),rtol=1e-10)
    cs = [max(np.flatnonzero(np.isclose(cv[a],cv[a].min(),rtol=0,atol=1e-11))) for a in (0,1)]
    np.testing.assert_allclose(fit['cvwin'].estimate,(g[1][cs[1]]-g[0][cs[0]])@yy,rtol=1e-10)
    np.testing.assert_allclose(fit['cvwin'].cv_mse,(cv[0,cs[0]]+cv[1,cs[1]])/len(z),atol=1e-13)
    def score(l):
        gm = (1-l)*full+l*w
        return gm@gm+(2.4*np.dot(gm*(2*z-1),u*u)/2)**2
    lm = fit['mix'].settings['lam']
    assert 0<=lm<=1 and score(lm)<=min(score(l) for l in np.linspace(0,1,101))+1e-12
    np.testing.assert_allclose(fit['mix'].estimate,((1-lm)*full+lm*w)@yy,rtol=1e-10)
    for us,status in [(np.zeros(len(z)),'ok'),(np.full(len(z),.5),'arm_status_33')]:
        fx,_ = est.window_fits(z,us,f,yy[:,None]); assert fx['full'].status[0]==status
    # Full fit valid but no admissible training split (sole control excluded from its fold).
    z0 = np.ones(len(z),int); z0[0]=0
    fx,_ = est.window_fits(z0,u,f,yy[:,None]); assert fx['full'].status[0]=='ok' and fx['cvwin'].status[0]=='no_cv_pair_01'


def check_propensities():
    links = [(0,1),(0,3),(1,2),(2,3),(2,4),(3,4),(4,5)]
    i,j = map(np.array,zip(*links)); d = np.ones_like(i)
    a = sparse.csr_matrix((d,(i,j)),shape=(6,6)); a += a.T
    d = np.diff(a.indptr)
    labels = np.array([0,0,1,1,2,3])
    part = describe_partition(a,d,labels,'tiny')
    # Heterogeneous exact endpoint means: non-exposed rows don't get y(z_a).
    truth0,truth1 = np.arange(6.)/3,np.arange(6.)/2+.2
    ez = np.zeros((6,2))
    ht,hajek_ok = [],[]
    conditional_noise_var=[]
    for k in range(1<<4):
        z = ((k>>labels)&1).astype(bool)
        s = a@z.astype(int); u = np.where(z,d-s,s)/d
        exact = u==0
        ez[:,0] += exact&~z; ez[:,1] += exact&z
        y = np.where(exact,np.where(z,truth1,truth0),93.)
        fx,_ = est.full_exposure(z,u,part.k,y[:,None])
        coeff = np.where(exact,2.**part.k/len(z),0.)
        conditional_noise_var.append(.25*(coeff@coeff))
        empirical = np.dot(coeff*(2*z.astype(float)-1),y)
        np.testing.assert_allclose(fx['ht'].estimate,empirical,atol=1e-13)
        ht.append(empirical); hajek_ok.append((exact&z).any() and (exact&~z).any())
        assert (fx['hajek'].status[0]=='ok')==hajek_ok[-1]
    np.testing.assert_array_equal(ez/16,np.broadcast_to(np.exp2(-part.k.astype(float))[:,None],ez.shape))
    np.testing.assert_allclose(np.mean(ht), (truth1-truth0).mean())
    np.testing.assert_allclose(10**part.info['log10_ht_residual_mse_lower'],np.mean(conditional_noise_var))


def direct_cv_ridge(X,y,z,folds,idx,alpha):
    def fit(X,y):
        c=X.mean(0); s=X.std(0); keep=s*s>est.RANK_RTOL
        Z=(X[:,keep]-c[keep])/s[keep]
        yy=y-y.mean()
        if alpha:
            damp=np.sqrt(len(Z)*alpha)*np.eye(Z.shape[1]); Z=np.vstack([Z,damp]); yy=np.r_[yy,np.zeros(len(damp))]
        q=np.linalg.lstsq(Z,yy,rcond=None)[0]
        b=np.zeros(X.shape[1]); b[keep]=q/s[keep]
        return y.mean()-c@b,b
    se=0.; cf=[]
    for arm in (0,1):
        own=z==arm
        for j in range(5):
            test=own&(folds==j); train=own&~test
            a,b=fit(X[train][:,idx],y[train]); se+=np.square(y[test]-a-X[test][:,idx]@b).sum()
        cf.append(fit(X[own][:,idx],y[own]))
    return se/len(y),cf


def check_graph_replay(g,c,e):
    kset = sorted(set([0,249,500,999]) & set(c.draw))
    replayed = 0
    q = ['q_0p125_sd0p5','q_0p25_sd0p5','q_0p35_sd0p5']
    for j in kset:
        a,b=one_draw(g,67,j)
        for actual,report,keys in [(c,a,['design']),(e,b,['design','dgp'])]:
            exact = actual[actual.draw==j].drop(columns=[x for x in actual.columns if x.startswith('elapsed_')]).sort_values(keys).reset_index(drop=True)
            computed = pd.DataFrame(report)[exact.columns].sort_values(keys).reset_index(drop=True)
            for col in exact:
                np.testing.assert_array_equal(exact[col].isna(),computed[col].isna())
                # An unavailable numeric field can rehydrate as NaN or Arrow null.
                ok = exact[col].notna()
                pd.testing.assert_series_equal(exact.loc[ok,col],computed.loc[ok,col],check_dtype=False,
                                               check_exact=False,rtol=3e-11,atol=5e-12)
            replayed+=len(exact)
        z_al = rng(g.spec,67,j,2).integers(0,2,24,dtype=np.int32)[g.partitions[1].labels]
        z = z_al.astype(bool); x=g.adj@z_al; u=np.where(z,g.d-x,x)/g.d
        q_ref = [float(2*ndtr(-4*np.linalg.norm(np.maximum(t-u,0)**2))) for t in (.125,.25,.35)]
        row = c[(c.draw==j)&(c.design=='aligned')].iloc[0]
        np.testing.assert_allclose(row[q].to_numpy(float),q_ref,rtol=1e-10,atol=1e-14)
        ell=.5*z+.5*x/g.d
        yy=ell+.5*rng(g.spec,67,j,4).standard_normal(len(z))
        r=e[(e.draw==j)&(e.design=='aligned')&(e.dgp=='affine')].iloc[0]
        if r.full_status=='ok':
            cf=[raw_arm(u[z==a],yy[z==a])[0] for a in (0,1)]
            np.testing.assert_allclose(r.full_est,cf[1]-cf[0],atol=1e-8)
        X,x0,x1,menu=est.feature_menu(x/g.d,g.walk@(x/g.d),g.d,z)
        sel={name:idx for name,idx,_ in menu}
        for method in ('flex','rich'):
            if r[method+'_status']!='ok': continue
            inds=sel[r[method+'_family']]; alpha=float(r[method+'_alpha'])
            ss, cf=direct_cv_ridge(X,yy,z,g.fold,inds,alpha)
            did=cf[1][0]+x1[inds]@cf[1][1]-cf[0][0]-x0[inds]@cf[0][1]
            fm = np.empty(len(z))
            fm[~z] = cf[0][0]+X[~z][:,inds]@cf[0][1]
            fm[z] = cf[1][0]+X[z][:,inds]@cf[1][1]
            np.testing.assert_allclose([r[method+'_cv_mse'],r[method+'_est'],r[method+'_factual_mean_mse']],
                                       [ss,did,np.square(fm-ell).mean()],rtol=2e-5,atol=2e-7)
    return replayed


def check_stress_tails(g,e):
    """Independently reconstruct the largest CV-rich stress errors with direct least squares."""
    if not g.spec.stress:
        return 0
    checked = 0
    for design in ('node','aligned','shuffled'):
        for dgp in ('twohop_affine','degree_spill'):
            v=e[(e.design==design)&(e.dgp==dgp)&(e.rich_status=='ok')]
            if v.empty:
                continue
            r=v.loc[(v.rich_est-v.truth).abs().idxmax()]
            j=int(r.draw)
            random=lambda stream:rng(g.spec,67,j,stream)
            sh=int(random(1).integers(8)); assert r.shuffle==sh
            bits=random(2).integers(0,2,24,dtype=np.int32)
            z=(random(3).integers(0,2,len(g.d),dtype=np.int32) if design=='node'
               else bits[g.partitions[1 if design=='aligned' else 2+sh].labels]).astype(bool)
            s=(g.adj@z.astype(np.int32))/g.d
            s2=np.clip(g.walk@s,0,1)
            m=(z+s2)/2 if dgp=='twohop_affine' else (z+s)/2+.6*g.x*s
            y=m+.5*random(4).standard_normal(len(z))
            X,x0,x1,menu=est.feature_menu(s,s2,g.d,z)
            cols={name:idx for name,idx,_ in menu}[r.rich_family]
            mse,cf=direct_cv_ridge(X,y,z,g.fold,cols,float(r.rich_alpha))
            tau=cf[1][0]+x1[cols]@cf[1][1]-cf[0][0]-x0[cols]@cf[0][1]
            factual=np.empty(len(z))
            for arm in (0,1):
                factual[z==arm]=cf[arm][0]+X[z==arm][:,cols]@cf[arm][1]
            np.testing.assert_allclose([r.rich_est,r.rich_cv_mse,r.rich_factual_mean_mse],
                                       [tau,mse,np.square(factual-m).mean()],rtol=5e-4,atol=1e-6)
            checked+=1
    return checked


def check_outputs(c,e,x,summary):
    all_cases,n = 0,0
    level = pd.read_csv(summary/'overlap_levels.csv')
    bump = pd.read_csv(summary/'bump_matched.csv')
    exp = pd.read_csv(summary/'exposure.csv')
    for graph,v in c.items():
        for d in ('node','aligned','shuffled'):
            sel=v.design==d
            vals=v[sel]
            all_cases+=len(vals)
            nu=np.array([vals.onehop_n0.to_numpy(),vals.onehop_n1.to_numpy()])
            np.testing.assert_array_equal(nu.sum(0),vals.n)
            np.testing.assert_array_equal(vals.exposed0,vals.onehop_exact0)
            np.testing.assert_array_equal(vals.exposed1,vals.onehop_exact1)
            q = x[graph][x[graph].design==d]
            row=level.query('entity==@graph and level=="graph" and design==@d and bump_t==.25 and noise_sd==.5').iloc[0]
            assert row.n==len(q) and row.n_invisible==q.invisible_0p25.sum()
            np.testing.assert_allclose(row.mean_q_bstar2,q.q_0p25_sd0p5.mean()/16,rtol=1e-12,atol=2e-15)
            dr = exp.query('entity==@graph and design==@d').iloc[0]
            np.testing.assert_allclose(dr.realized_each_arm_mean,(vals.exposed0.sum()+vals.exposed1.sum())/(2*len(vals)),atol=1e-14)
            assert dr.hajek_available==((vals.exposed0>0)&(vals.exposed1>0)).sum()
        vv=e[graph].query('dgp in ["bump_plus","bump_minus"] and design != "node"').copy()
        vv['err2']=(vv.full_est-vv.truth)**2
        w=vv.pivot(index='draw',columns=['design','dgp'],values='err2').dropna()
        r=bump.query('entity==@graph').iloc[0]
        assert r.n==len(w)
        a,s=[np.sqrt(np.asarray(w[k]).mean()) for k in ('aligned','shuffled')]
        np.testing.assert_allclose([a,s,a-s],[r.left,r.right,r['diff']],rtol=1e-12,atol=2e-15)
        v1=e[graph].query('dgp=="opposite"')[['draw','design','full_est','truth']]
        merged=v1.merge(v[['draw','design','mean_bias_opposite','ols_noise_shock']],on=['draw','design']).dropna()
        np.testing.assert_allclose(merged.full_est-merged.truth,merged.mean_bias_opposite+merged.ols_noise_shock,atol=1e-10)
        # Exact HT equals zero whenever neither arm has any exact-exposed rows.
        zs=v.query('exposed0==0 and exposed1==0')[['draw','design']]
        add=e[graph].merge(zs,on=['draw','design'])
        assert (add.ht_est==0).all()
        for method in METHODS:
            fact = method+'_factual_mean_mse'
            if fact in e[graph]:
                ok = e[graph][method+'_status'].eq('ok')
                assert np.isfinite(e[graph].loc[ok,fact].to_numpy(dtype=float)).all(), (graph,method)
            if method=='map2':continue
            ep = e[graph].query('dgp=="bump_plus"')
            em = e[graph].query('dgp=="bump_minus"')
            inv = v.invisible_0p25.to_numpy()
            np.testing.assert_array_equal(ep[method+'_status'].to_numpy()[inv],em[method+'_status'].to_numpy()[inv])
            np.testing.assert_allclose(ep[method+'_est'].to_numpy(float)[inv],em[method+'_est'].to_numpy(float)[inv],atol=1e-9,rtol=0)
        n+=1
    return all_cases,n


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--confirm',type=Path)
    p.add_argument('--topup',type=Path)
    p.add_argument('--summary',type=Path)
    p.add_argument('--archive',type=Path)
    p.add_argument('--write',type=Path)
    a=p.parse_args()
    check_windows();check_propensities()
    out={'window_weight_kernel_mixture_and_heldout_checks':'passed','propensity_and_ht_enumeration':'passed'}
    if a.confirm:
        counts=json.loads(Path('plan/counts.json').read_text())['confirm_draws']
        c,e,x,_,_=read_confirm(a.confirm,a.topup,counts)
        cases,graphs=check_outputs(c,e,x,a.summary)
        out.update(all_case_checks=cases,graphs=graphs)
        out.update(replay_rows=0,stress_tail_direct_checks=0)
        for spec in SPECS:
            g=load_graph(spec,a.archive)
            out['replay_rows']+=check_graph_replay(g,c[spec.name],e[spec.name])
            out['stress_tail_direct_checks']+=check_stress_tails(g,e[spec.name])
    if a.write: write_json(a.write,out)
    print(json.dumps(out,indent=2))


if __name__=='__main__': main()
