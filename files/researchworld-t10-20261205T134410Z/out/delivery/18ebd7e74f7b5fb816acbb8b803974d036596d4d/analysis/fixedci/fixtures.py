"""Independent attribution regressions: conditioning, ties, and label complement."""
import argparse
from fractions import Fraction
from pathlib import Path

import numpy as np

from .cases import sha
from .exact import Experiment, allocation_weights, audit, design_risk
from .solve import Compact, box
from .tables import cond_file, pair, save, load, write_json


def _interval(e,w,fit):
    box_low,hull,box_meta=box(e,w)
    lp_low,t,lp_meta=fit.solve(w)
    assert t is not None
    lo=max(box_low,lp_low)
    hi=min(design_risk(e,t,w)[1],design_risk(e,hull,w)[1])
    assert lo<=hi
    return (lo,hi),t,{'class_bracket':pair(lo,hi),'box':box_meta,'compact':lp_meta,
                      'compact_design_risk':pair(*design_risk(e,t,w)),
                      'hull_design_risk':pair(*design_risk(e,hull,w))}


def tests(out):
    ans={}
    for N0,N1,n in [(1,2,1),(6,6,4)]:
        laws=('neutral',) if N0==1 else ('directional','neutral')
        p=allocation_weights(N0,N1,n)
        name=f'{N0}-{N1}-{n}'
        a_ans={}
        for law in laws:
            obs={}
            group={}
            lo=hi=Fraction(0)
            for n1,w in p.items():
                e=Experiment(N0,N1,n,n1)
                z,t,det=_interval(e,e.design(law),Compact(e))
                obs[n1]=det
                save(out/'fixtures'/'tables'/name/law/f'cond-{n1}',{'compact':t},det)
                lo+=w*z[0];hi+=w*z[1]
                if N0==1:
                    assert z[0]<=Fraction(37,60)<=z[1]+Fraction(1,10**10)
                    # For a deterministic interval, each logically possible total at
                    # every x is forced by some null composition with mass >.05.
                    for tt,H in enumerate(e.blocks):
                        ok=(e.s<=tt)&(tt<=e.ub)
                        assert np.all(20*H[:,ok].max(axis=0)>e.W)
            j=Experiment(N0,N1,n,min(p),'joint')
            pooled=Experiment(N0+N1,0,n)
            ju,jt,jdet=_interval(j,j.design(law),Compact(j))
            pu,pt,pdet=_interval(pooled,pooled.design('neutral'),Compact(pooled))
            save(out/'fixtures'/'tables'/name/law/'joint',{'compact':jt},jdet)
            save(out/'fixtures'/'tables'/name/law/'pooled',{'compact':pt},pdet)
            if N0==1:
                for (a,b) in (ju,pu):
                    assert a<=Fraction(3,5)<=b+Fraction(1,10**10)
                for tt,H in enumerate(j.blocks):
                    ok=(j.s<=tt)&(tt<=j.ub)
                    assert np.all(20*H[:,ok].max(axis=0)>j.W)
                group['forced_deterministic_optimum']=str(Fraction(2,3))
            if law=='neutral':
                assert max(ju[0],pu[0]) <= min(ju[1],pu[1])
            group.update({'conditional_each':obs,'conditional_SRS_optimum':pair(lo,hi),
                          'unconditional_score_optimum':jdet,'unconditional_pooled_optimum':pdet,
                          'conditioning_penalty':pair(max(0,lo-ju[1]),hi-ju[0]),
                          'SRS_score_value':pair(max(0,pu[0]-ju[1]),pu[1]-ju[0])})
            a_ans[law]=group
        ans[name]=a_ans
    # Complement implemented on the actual audited and sealed C1 table.
    e=Experiment(24,24,16,8)
    df,md=load(cond_file(out,(24,24,16),8))
    p=e.reflected_observations()
    dirlaw=e.design('directional'); revlaw=e.design('reverse')
    assert np.array_equal(revlaw[p],dirlaw)
    c1=df[md['policy']['directional']]
    reflected=c1.reflect(e)
    cc,_,by_t=audit(e,c1)
    rc,_,by_t_refl=audit(e,reflected)
    assert rc==cc
    assert all(np.array_equal(a,b[::-1]) for a,b in zip(by_t,by_t_refl[::-1]))
    risk=design_risk(e,c1,dirlaw)
    assert design_risk(e,reflected,revlaw)==risk
    rr,rt,rdet=_interval(e,revlaw,Compact(e))
    dt=md['risk_class_bounds']['directional']
    assert max(Fraction(dt['lo_rational']),rr[0])<=min(Fraction(dt['hi_rational']),rr[1])
    save(out/'fixtures'/'tables'/'complement'/'reverse_compact',{'compact':rt},rdet)
    ans['complement']={'fit_on':'24-24-16/8','reflected_width_under_reverse_law':pair(*risk),
                       'exact_margin_min':str(rc),'reverse_optimum':pair(*rr),
                       'directional_optimum':dt,'holds_all_composition_rows':True}
    ans['table_lock_sha256']=sha(out/'lock.json') if (out/'lock.json').exists() else None
    write_json(out/'fixtures'/'checks.json',ans)
    return ans


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,required=True)
    a=cli.parse_args(); tests(a.out)
