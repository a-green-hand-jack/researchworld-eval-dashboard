"""Optional, post-core sensitivity: protect widths relative to randomized LR.

The primary policy and all its evaluation rows stay sealed. Fit only at the
predeclared C1 allocation, with no benchmark truth input. The sensitivity is
not another confirmatory contrast or a cross-frame deployed policy.
"""
import argparse
from fractions import Fraction
from math import ceil
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, csc_matrix, hstack

from .cases import sha
from .exact import D, LAWS, Experiment, Table, design_risk, repair
from .report import minus
from .solve import Compact
from .tables import cond_file, load, pair, save, write_json

MARGIN=Fraction(1,100)
BUFFER=Fraction(1,10_000_000)


def sweep(e, candidate, ref):
    """Exact fixed-composition width differences; includes every K, not only the locked frames."""
    dv=candidate.d().astype(object)-ref.d()
    return {(t-int(k),int(k)):Fraction(int(a@dv),e.W*D*e.N)
            for t,aa in enumerate(e.blocks) for k,a in zip(e.K1[t],aa)}


def interpolate(out, w, ref):
    """Mix endpoint laws with LR, rounding outward to preserve exact coverage."""
    a=((D-w)*out.a.astype(object)+w*ref.a.astype(object)+D-1)//D
    b=((D-w)*out.b.astype(object)+w*ref.b.astype(object))//D
    return Table(a.astype(np.int64),b.astype(np.int64))


def protect(e,cp,lr,directional,mode,law):
    start=perf_counter()
    V=cp.V;X=e.X;N=e.N
    # Extra d variables equal normalized expected full width at each x.
    j=np.arange(V)
    r=np.r_[np.repeat(np.arange(X),e.miss),np.repeat(np.arange(X),e.miss),np.arange(X)]
    eq=coo_matrix((np.r_[np.full(V,-1./N),np.full(V,1./N),np.ones(X)],
                   (r,np.r_[j,j+V,2*V+np.arange(X)])),shape=(X,2*V+X)).tocsc()
    if mode=='skeptical_mixture_laws':
        protection=[law[v]/D for v in ('neutral','reverse','rare')]
    elif mode=='every_composition':
        protection=[np.asarray(z,dtype=float)/e.W for m in e.blocks for z in m]
    else:
        raise ValueError(mode)
    P=np.asarray(protection)
    G=hstack((cp.G,csc_matrix((cp.G.shape[0],X))),format='csc')
    G2=hstack((csc_matrix((len(P),2*V)),csc_matrix(P)),format='csc')
    from scipy.sparse import vstack
    ref_width=lr.d()/D/N
    obj=np.r_[np.zeros(2*V),law['directional']/D]
    lp=linprog(obj,A_ub=vstack((G,G2),format='csc'),
               b_ub=np.r_[cp.hh,P@ref_width+float(MARGIN-BUFFER)],
               A_eq=eq,b_eq=np.zeros(X),bounds=(0,1),method='highs-ds',
               options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9,
                        'time_limit':120.})
    meta={'status':int(lp.status),'message':lp.message,'scope':mode,
          'protected_risk_rows':len(P),'requested_margin':str(MARGIN),
          'solver_width_buffer':str(BUFFER)}
    if not lp.success:
        return lr,meta|{'selected':'LR_fallback','solve_seconds':perf_counter()-start}
    z=np.rint(D*np.clip(lp.x[:2*V],0,1)).astype(np.int64)
    a=np.maximum.accumulate(z[cp.grid],axis=1)
    b=np.minimum(a,np.maximum.accumulate(z[cp.grid+V],axis=1))
    tab=Table.logical(e); t=e.s[:,None]+np.arange(e.miss)
    tab.a[t,np.arange(X)[:,None]]=a;tab.b[t,np.arange(X)[:,None]]=b
    tab,pre,_=repair(e,tab)
    def comparisons(c):
        br={j:minus(pair(*design_risk(e,c,w)),pair(*design_risk(e,lr,w))) for j,w in law.items()}
        sc=sweep(e,c,lr)
        wid=max(sc.values());arg=max(sc,key=sc.get)
        worst=(max(Fraction(br[j]['hi_rational']) for j in ('neutral','reverse','rare'))
               if mode=='skeptical_mixture_laws' else wid)
        return br,sc,wid,arg,worst
    m=0
    br,rows,wid,arg,worst=comparisons(tab)
    if worst>MARGIN:
        # A 1e-7 safety margin dominates worst-case dyadic CDF outward rounding
        # and the lower quantization of the observation masses at this scale.
        m=min(D,ceil((1-(MARGIN-BUFFER)/worst)*D))
        tab=interpolate(tab,m,lr)
        tab,_,_=repair(e,tab)
        br,rows,wid,arg,worst=comparisons(tab)
        if worst>MARGIN:
            tab=lr;m=D
            br,rows,wid,arg,worst=comparisons(tab)
    assert worst<=MARGIN
    tab,last,_=repair(e,tab)
    assert not last['mix_cells']
    base=sweep(e,directional,lr)
    summary=meta|{'selected':'width_protected_CDF' if m<D else 'LR_fallback',
                  'directed_width':pair(*design_risk(e,tab,law['directional'])),
                  'unconstrained_directional_width':pair(*design_risk(e,directional,law['directional'])),
                  'protection_lr_mix_cells':m,'coverage_audit_before_LR_mixture':pre,
                  'final_coverage_audit':last,'directional_width_vs_LR_all_laws':br,
                  'full_grid_max_width_loss_vs_LR':{'value':float(wid),'exact':str(wid),'argmax_K':arg},
                  'unconstrained_full_grid_max_width_loss_vs_LR':float(max(base.values())),
                  'fixed_composition_excess_widths':{f'{k[0]}-{k[1]}':str(v) for k,v in rows.items()},
                  'solve_seconds':perf_counter()-start}
    return tab,summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=a.out; e=Experiment(24,24,16,8); cp=Compact(e)
    law={j:e.design(j) for j in LAWS}
    t,m=load(cond_file(root,(24,24,16),8))
    lock=sha(root/'lock.json')
    res={}
    for mode in ('skeptical_mixture_laws','every_composition'):
        w,z=protect(e,cp,t['lr'],t[m['policy']['directional']],mode,law)
        save(root/'sensitivity'/'tables'/mode,{'bounded_loss':w},z)
        res[mode]={k:v for k,v in z.items() if k!='fixed_composition_excess_widths'}
    write_json(root/'sensitivity'/'results.json',{'status':'optional_post_core_sensitivity_only',
               'base_lock_sha256':lock,'base_allocation':(24,24,16,8),'variants':res})
    print('Bounded-loss sensitivity audited',flush=True)


if __name__=='__main__':
    main()
