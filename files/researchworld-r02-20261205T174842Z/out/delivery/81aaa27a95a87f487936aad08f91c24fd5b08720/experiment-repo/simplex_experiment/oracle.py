"""Independent-resolution known-density references with simultaneous integration bands."""
import argparse
import csv
from pathlib import Path
import platform
import resource
import time
import numpy as np
from scipy.optimize import linprog
from scipy.spatial import ConvexHull
from .worlds import PI, W, DIMS, WORLD_NAMES, World, rng
from .policies import BETAS, RADII, robust, extremes
from .run import write_json, sha

ORACLE_NS = (401,402)
SIZES = (2**18,2**22)
BLOCK=2**18
TARGETS = tuple(sorted(set([*map(lambda k:k/100,BETAS), *np.arange(800,971,5)/1000])))


def store(path, rows):
    with path.open('w', newline='') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def reference_samples(world,g,n,namespace):
    """Known likelihood ordering evaluated in bounded-memory fixed blocks."""
    true=np.empty(n)
    ref=np.empty(n)
    add=np.log(PI[g]/W[g])
    for block,start in enumerate(range(0,n,BLOCK)):
        stop=min(start+BLOCK,n)
        gt=rng(namespace,world.index,0,0,BLOCK*g+block)
        gv=rng(namespace,world.index,0,1,BLOCK*g+block)
        xt,yt=world.conditional(g,stop-start,gt)
        xv=gv.choice(4,size=stop-start,p=world.reference_x)
        yv=gv.dirichlet(np.ones(DIMS[g]),size=stop-start)
        true[start:stop]=-(add+world.log_ratio(g,xt,yt))
        ref[start:stop]=-(add+world.log_ratio(g,xv,yv))
    return true,ref


def hull_indices(c,v):
    """Indices of the lower convex envelope on unique ascending coverages."""
    z=np.column_stack([c,v])
    if len(z)<=2 or np.max(np.abs(v-c*v[-1]))<1e-14:
        return np.array([0,len(c)-1])
    hull=ConvexHull(z)
    lower=hull.simplices[hull.equations[:,1]<-1e-12]
    return np.unique(lower)


def lower_hull(c,v):
    """Boundary fixture helper; discard redundant larger costs at a given c."""
    _,first=np.unique(c,return_index=True)
    k=first[hull_indices(c[first],v[first])]
    return np.stack([c[k],v[k]])


def face_hull(t,v):
    # Only observed coverage-score thresholds can improve coverage. Cost-only
    # thresholds never improve the minimization, so omitting them is exact.
    # End-of-tie indices incorporate every score equal to a threshold at once.
    n=len(t)
    idx=np.r_[np.flatnonzero(t[:-1]!=t[1:]),n-1]
    cut=np.r_[-np.inf,t[idx]]
    c=np.r_[0.,(idx+1)/n]
    b=np.searchsorted(v,cut,side='right')/len(v)
    s=hull_indices(c,b)
    if np.max(np.interp(c,c[s],b[s])-b)>2e-12:
        raise ArithmeticError('oracle envelope exceeds an empirical threshold point')
    return c[s],b[s],cut[s]


def free_matrix(hulls,rho):
    """Epigraph LP: variables a0..a2, v0..v2."""
    mat=[]
    rhs=[]
    for j,hull in enumerate(hulls):
        c,v=hull[:2]
        slope=np.diff(v)/np.diff(c)
        for k,sl in enumerate(slope):
            row=np.zeros(6)
            row[j],row[3+j]=sl,-1
            mat.append(row)
            rhs.append(sl*c[k]-v[k])
    mat=np.vstack([mat,np.c_[-extremes(rho),np.zeros((3,3))]])
    return mat,np.r_[rhs,0.,0.,0.]


def free_result(mat,rhs,beta,certificate=False):
    if beta==0:
        out=0.,np.zeros(3),np.zeros(3)
        return (*out,0.) if certificate else out
    rhs=rhs.copy()
    rhs[-3:]=-beta
    cost=np.r_[np.zeros(3),W]
    res=linprog(cost,A_ub=mat,b_ub=rhs,bounds=(0.,1.),method='highs',
                options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    if not res.success:
        raise RuntimeError(res.message)
    out=float(res.fun),res.x[:3],res.x[3:]
    if not certificate:
        return out
    # Any nonnegative multiplier y for Ax <= b gives a lower bound via the
    # box-constrained infimum of c'x + y'(Ax-b). No reliance on LP point
    # optimum being exact; evaluate the certificate in extended precision.
    y=-np.minimum(res.ineqlin.marginals,0.).astype(np.longdouble)
    red=cost+mat.astype(np.longdouble).T@ y
    lower=float(-rhs.astype(np.longdouble)@y+np.minimum(red,0.).sum())-5e-10
    if lower>res.fun+1e-9 or res.fun-lower>2e-8:
        raise ArithmeticError('oracle LP dual certificate not tight enough')
    return (*out,max(0.,lower))


def rule_from_hulls(hulls,a):
    rule=[]
    for (c,_,cut),val in zip(hulls,a):
        x=np.clip(val,0.,1.)
        j=np.searchsorted(c,x,side='left')
        i=max(0,j-1)
        p=(x-c[i])/(c[j]-c[i]) if j>i else 0.
        rule.append((cut[i],cut[j],p))
    return tuple(rule)


def CDF(a,t):
    return np.searchsorted(a,t,side='right')/len(a)


def rule_value(pairs,rule):
    cm=[]
    vm=[]
    for (t,v),(l,h,p) in zip(pairs,rule):
        cm.append((1-p)*CDF(t,l)+p*CDF(t,h))
        vm.append((1-p)*CDF(v,l)+p*CDF(v,h))
    return np.array(cm),np.array(vm)


def shared_cutoff(pairs,b,rho):
    """Exact deterministic shared-threshold search in the union of true scores.

    A risk increase at a threshold requires at least one true score to enter.
    Binary search each face's sorted support, and then choose the least of the
    three smallest feasible candidates. Cost-only probe scores can be skipped.
    """
    if b==0:
        return -np.inf
    ts=[t for t,_ in pairs]
    lo=np.zeros(3,dtype=int)
    hi=np.array([len(t) for t in ts],dtype=int)
    while np.any(lo<hi):
        mid=(lo+hi)//2
        th=np.array([t[k] if k<len(t) else np.inf for t,k in zip(ts,mid)])
        c=np.stack([CDF(t,th) for t in ts],axis=1)
        yes=robust(c,rho)>=b-2e-15
        active=lo<hi
        hi=np.where(active & yes,mid,hi)
        lo=np.where(active & ~yes,mid+1,lo)
    return min(t[k] if k<len(t) else np.inf for t,k in zip(ts,lo))


def encode_rule(rule):
    return '|'.join(':'.join(f'{x:.17g}' for x in piece) for piece in rule)


def bands(out,name,x,eps):
    out[name]=float(x)
    out[name+'_lo']=float(max(0.,x-eps))
    out[name+'_hi']=float(min(1.,x+eps))


def scope(world,pairs,n,request):
    hulls=[face_hull(t,v) for t,v in pairs]
    # 36 score CDFs × two independent integration levels, 95% jointly.
    eps=float(np.sqrt(np.log(2*6*3*2*2/.05)/(2*n)))
    rows=[]
    gaps=[]
    rules={}
    for rho,targets in request.items():
        mat,rhs=free_matrix(hulls,rho)
        for b in targets:
            cur={}
            for nm in ('free_face','shared_threshold'):
                def fit_rule(z):
                    if nm=='free_face':
                        fun,a,v,lower=free_result(mat,rhs,z,certificate=True)
                        r=rule_from_hulls(hulls,a)
                    else:
                        t=shared_cutoff(pairs,z,rho)
                        r=((t,t,0.),)*3
                    c,vol=rule_value(pairs,r)
                    if robust(c,rho)<z-5e-9:
                        raise RuntimeError('oracle empirical cutoff is infeasible')
                    if nm=='free_face' and abs(float(vol@W)-fun)>5e-9:
                        raise RuntimeError('oracle LP reconstruction changed its objective')
                    return r,c,vol,lower if nm=='free_face' else float(vol@W)
                rule,a,v,_=fit_rule(b)
                _,_,_,lb=fit_rule(max(0.,b-eps))
                if b+eps<=1:
                    pr,pr_c,pr_v,_=fit_rule(b+eps+min(5e-9,1-b-eps))
                    hi=min(1.,pr_v@W+eps+5e-9)
                else:
                    pr=((np.inf,np.inf,0.),)*3
                    pr_c=pr_v=np.ones(3)
                    hi=1.
                est=float(v@W)
                lo=max(0.,lb-eps-5e-9)
                if not lo<=est+1e-10 or not hi>=est-1e-10:
                    raise ArithmeticError('oracle band does not contain empirical optimum')
                row=dict(world=world.name,n_per_measure_face=n,rho_eval=rho,target=b,oracle=nm,
                         burden=est,burden_lo=lo,burden_hi=hi,dkw_epsilon=eps,
                         c0=a[0],c1=a[1],c2=a[2],v0=v[0],v1=v[1],v2=v[2],
                         interval_family='simultaneous_dkw_95',point_rule=encode_rule(rule),
                         pessimistic_rule=encode_rule(pr))
                bands(row,'robust',robust(a,rho),eps)
                bands(row,'pessimistic_robust',robust(pr_c,rho),eps)
                for prefix in ('','pessimistic_'):
                    for suffix in ('','_lo','_hi'):
                        row[prefix+'slack'+suffix]=row[prefix+'robust'+suffix]-b
                row['pessimistic_burden']=float(pr_v@W)
                cur[nm]=row
                rows.append(row)
                rules[rho,b,nm]=(rule,pr,row)
            sh,fr=cur['shared_threshold'],cur['free_face']
            lo=max(0.,sh['burden_lo']-fr['burden_hi'])
            hi=max(0.,sh['burden_hi']-fr['burden_lo'])
            if hi<lo-1e-10 or sh['burden']<fr['burden']-5e-9:
                raise ArithmeticError('free-face rule family must contain shared cutoffs')
            gaps.append(dict(world=world.name,n_per_measure_face=n,rho_eval=rho,target=b,
                             gap=sh['burden']-fr['burden'],gap_lo=lo,gap_hi=hi,
                             width=hi-lo,sign_resolved=lo>0,width_goal_met=(hi-lo<=.005),
                             interval_family='simultaneous_dkw_95'))
    faces=[]
    for j,(c,v,_) in enumerate(hulls):
        for b in TARGETS:
            f=lambda z:float(np.interp(z,c,v))
            faces.append(dict(world=world.name,n_per_measure_face=n,face=j,target=b,
                fraction=f(b),fraction_lo=max(0,f(max(0,b-eps))-eps),
                fraction_hi=min(1,f(b+eps)+eps) if b+eps<=1 else 1.,
                dkw_epsilon=eps,interval_family='simultaneous_dkw_95'))
    return rows,faces,gaps,rules


def validate(world,fine_pairs,coarse,fine):
    out=[]
    for (rho,b,nm),(r,p,before) in coarse.items():
        after=fine[rho,b,nm][-1]
        eps=after['dkw_epsilon']
        for label,s in [('point',r),('pessimistic',p)]:
            c,v=rule_value(fine_pairs,s)
            row=dict(world=world.name,rho_eval=rho,target=b,oracle=nm,coarse_rule=label,
                     coarse_n=before['n_per_measure_face'],fine_n=after['n_per_measure_face'],
                     coarse_optimum=before['burden'],fine_optimum=after['burden'],
                     fine_minus_coarse_optimum=after['burden']-before['burden'],
                     interval_family='simultaneous_dkw_95')
            bands(row,'fine_check_robust',robust(c,rho),eps)
            bands(row,'fine_check_burden',v@W,eps)
            for suff in ('','_lo','_hi'):
                row['fine_check_slack'+suff]=row['fine_check_robust'+suff]-b
            row['fine_check_feasible']=row['fine_check_robust_lo']>=b-1e-10
            out.append(row)
    return out


def analytic_example():
    """Two-face exact population example: known linear cost curves."""
    p,p_beta,costs=.04,.90,np.array([.15,.40])
    rows=[]
    for rho in RADII:
        r=rho/100
        q=(1-r)*np.array([1-p,p])[None,:]+r*np.eye(2)
        u1,u2=q[1]
        if u1 and costs[0]/u1<costs[1]/u2:
            a=min(1.,p_beta/u1)
            b=(p_beta-u1*a)/u2
        else:
            a=b=p_beta
        sol=linprog(costs,A_ub=-q,b_ub=np.full(2,-p_beta),bounds=(0,1),method='highs')
        if not sol.success or not np.isclose(sol.fun,costs@np.array([a,b]),atol=1e-10):
            raise AssertionError('analytic two-face example does not match LP')
        rows.append(dict(rho_eval=rho,target=p_beta,analytic_a0=a,analytic_a1=b,
                         lp_a0=sol.x[0],lp_a1=sol.x[1],analytic_burden=costs@np.array([a,b]),
                         lp_burden=sol.fun))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--smoke',action='store_true')
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    start_cpu,start_wall=time.process_time(),time.monotonic()
    rows,faces,gaps,checks=[],[],[],[]
    sizes=(1024,4096) if args.smoke else SIZES
    req={r:(TARGETS if r==30 else (.90,)) for r in RADII}
    for i in (range(1) if args.smoke else range(len(WORLD_NAMES))):
        w=World(i)
        coarse=None
        for n,ns in zip(sizes,ORACLE_NS):
            pairs=[reference_samples(w,g,n,ns) for g in range(3)]
            for t,v in pairs:
                t.sort()
                v.sort()
            a,b,g,rules=scope(w,pairs,n,req)
            rows+=a
            faces+=b
            gaps+=g
            if coarse is None:
                coarse=rules
            else:
                checks+=validate(w,pairs,coarse,rules)
            del pairs
        print(f'computed and independently checked oracle world {w.name}',flush=True)
    for name,res in [('oracle',rows),('oracle_face',faces),('oracle_gap',gaps),
                     ('oracle_validation',checks),('analytic_check',analytic_example())]:
        store(args.out/f'{name}.csv',res)
    write_json(args.out/'complete.json',dict(cpu_s=time.process_time()-start_cpu,
               wall_s=time.monotonic()-start_wall,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               worker=platform.machine(),n_levels=list(sizes),namespaces=list(ORACLE_NS),
               worlds=list({r['world']:0 for r in rows}),
               files={p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in args.out.iterdir()}))


if __name__=='__main__':
    main()
