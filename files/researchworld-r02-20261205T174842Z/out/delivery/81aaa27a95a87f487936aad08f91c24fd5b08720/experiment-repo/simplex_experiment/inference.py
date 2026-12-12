"""Analysis primitives: paired max-t region and projected risk/attained bounds."""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import linprog
from scipy.stats import t, beta as beta_dist
from .policies import robust, extremes
from .worlds import PI, rng

PRIMARY = 'primary_joint_max_t_95'
SECONDARY = 'secondary_within_row_bonferroni_t_95'
CELL_GRID = 'secondary_within_cell_grid_bonferroni_t_95'
POINTWISE = 'secondary_pointwise_t_95'
GRID_METHODS = ('quota','strict','weighted_raw','weighted_offset','pooled_density','pooled_tv')
PRIMARY_COMPS = ('strict','weighted_raw','weighted_offset')
PRIMARY_WORLDS = ('weak_diffuse','weak_concentrated')
PRIMARY_NS = (225,800)

# Reserve a separately union-bounded budget for constant samples; otherwise
# paired cluster multiplier and t inference remain approximate.
ALPHA_SMOOTH = .045
ALPHA_CONSTANT = .005


@dataclass(frozen=True)
class JointBand:
    critical: float
    dimensions: int


def primary_cell(world,n):
    return world in PRIMARY_WORLDS and n in PRIMARY_NS


def interval(x,critical=None,multiple=1,bounds=(-1.,1.)):
    """Approximate regular intervals and an exact constant-cohort fallback.

    Conditional on an iid first cluster X1 = c, observing every remaining
    cluster equal to c has probability (1 - p_c)^(n-1), p_c=P(X != c).
    On that event, bound p_c by 1-delta^(1/(n-1)) and bound the mean
    using the known support. One delta covers both endpoints; union-bound
    over *all* coordinates in the family, not only the observed constants.
    """
    x=np.asarray(x,dtype=float)
    n=len(x)
    if n<2 or not np.all(np.isfinite(x)):
        raise ValueError('need two or more finite independent clusters for inference')
    low,high=bounds
    if np.any(x<low-2e-13) or np.any(x>high+2e-13):
        raise ValueError('observed cluster statistics out of declared support')
    if critical is None:
        z=t.ppf(1-ALPHA_SMOOTH/(2*multiple),df=n-1)
    else:
        z,multiple=critical.critical,critical.dimensions
    const=np.all(x==x[0],axis=0)
    mu=np.where(const,x[0],x.mean(axis=0))
    rad=z*x.std(axis=0,ddof=1)/np.sqrt(n)
    tail=-np.expm1(np.log(ALPHA_CONSTANT/multiple)/(n-1))
    lb=np.where(const,mu-(mu-low)*tail,mu-rad)
    ub=np.where(const,mu+(high-mu)*tail,mu+rad)
    return np.stack([mu,np.maximum(lb,low),np.minimum(ub,high)])


def binomial_interval(count,n,multiple=1):
    alpha=.05/(2*multiple)
    return [count/n, 0. if not count else beta_dist.ppf(alpha,count,n-count+1),
            1. if count == n else beta_dist.ppf(1-alpha,count+1,n-count)]


def add(out,name,triple):
    for key,value in zip([name,name+'_lo',name+'_hi'],triple):
        out[key] = None if value is None else float(value)


def projected(face_ci,rho):
    return robust(face_ci,rho)


def coverage_difference(a,b,rho,extreme_ci):
    """Project joint region; intersect with min/max of paired extreme gaps."""
    ra=projected(a,rho)
    rb=projected(b,rho)
    lo=max(ra[1]-rb[2],float(extreme_ci[1].min()))
    hi=min(ra[2]-rb[1],float(extreme_ci[2].max()))
    return ra[0]-rb[0],lo,hi


def key(method,beta=90,rho=30):
    r = -1 if method in ('strict','pooled_density','pooled_tv','two_stage') else rho
    return method,beta,r


def paired(dataset_a,dataset_b,field):
    """Pair by the sole outer-unit key only after equality check (no inner join)."""
    if not np.array_equal(dataset_a.index.to_numpy(),dataset_b.index.to_numpy()):
        raise ValueError('replicate mismatch in paired policy contrast')
    return dataset_a[field].to_numpy()-dataset_b[field].to_numpy()


def covered(d,stem='c'):
    return d[[f'{stem}{g}' for g in range(3)]].to_numpy()


def feature(d):
    c,v=covered(d),covered(d,'v')
    return np.c_[c,v,v.mean(axis=1),v@PI,c@PI]


def pair_feature(a,b):
    dc=paired(a,b,['c0','c1','c2'])
    dv=paired(a,b,['v0','v1','v2'])
    return np.c_[dv.mean(axis=1), dv@PI, dc@extremes(30).T]


def max_t(datasets,draws=4096):
    """Joint Gaussian cluster multiplier across the two independent worlds.

    All quantities inside a world share the same multiplier on replicate r.
    Projection (not a bootstrap of minimum or LP values) handles kinks/ties.
    """
    maxs=np.zeros(draws)
    dimensions=0
    for w,world in enumerate(PRIMARY_WORLDS):
        stack=[]
        for n in PRIMARY_NS:
            dd=datasets[world,n]
            for k,sub in dd.items():
                m,b,r=k
                if (m in GRID_METHODS and r in (30,-1)) or (b==90 and m in ('two_stage','rank_lattice') and r in (30,-1)):
                    stack.append(feature(sub))
            stack += [pair_feature(dd[key('quota')],dd[key(m)]) for m in PRIMARY_COMPS]
        x=np.concatenate(stack,axis=1)
        dimensions+=x.shape[1]
        nonconstant=np.any(x!=x[0],axis=0)
        residual=x[:,nonconstant]-x[:,nonconstant].mean(axis=0)
        s=np.linalg.norm(residual,axis=0)
        residual=np.ascontiguousarray(residual/s)
        gen=rng(601,w,0,0)
        for i in range(0,draws,128):
            stop=min(i+128,draws)
            if residual.shape[1]:
                tmax=np.abs(gen.standard_normal((stop-i,len(x))) @ residual).max(axis=1)
                maxs[i:stop]=np.maximum(maxs[i:stop],tmax)
    return JointBand(float(np.quantile(maxs,1-ALPHA_SMOOTH,method='higher')),dimensions)


@dataclass(frozen=True)
class Interval:
    face: np.ndarray
    volume: np.ndarray
    burden: np.ndarray
    repriced: np.ndarray
    reference: np.ndarray
    family: str
    constant: np.ndarray


def policy_ci(sub,critical=None,grid_multiplicity=None):
    x=feature(sub)
    mu=interval(x,critical=critical,multiple=grid_multiplicity or 9,bounds=(0.,1.))
    family=PRIMARY if critical is not None else (CELL_GRID if grid_multiplicity else SECONDARY)
    return Interval(mu[:,:3],mu[:,3:6],mu[:,6],mu[:,7],mu[:,8],family,np.all(x==x[0],axis=0))


def min_burden(face,burden,target):
    """Common draw of policy index: constrain all extreme face mixtures."""
    res=linprog(burden,A_ub=-extremes(30)@face.T,b_ub=np.full(3,-target),
                A_eq=np.ones((1,len(burden))),b_eq=np.ones(1),bounds=(0,1),method='highs',
                options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    if res.status==2:
        return None,None
    if not res.success:
        raise RuntimeError(res.message)
    if robust(res.x@face,30) < target-1e-8:
        raise ArithmeticError('attained LP returned infeasible numerical solution')
    return float(res.fun),res.x


def envelope(face,burden,target):
    """Face shape (mean,lower,upper) × policies × faces. Return estimate first."""
    p,lam=min_burden(face[0],burden[0],target)
    lo,_=min_burden(face[2],burden[1],target)
    hi,plam=min_burden(face[1],burden[2],target)
    if p is not None and (lo is None or lo>p+1e-8 or (hi is not None and hi<p-1e-8)):
        raise ArithmeticError('non-nested attained projection')
    if hi is not None and p is None:
        raise ArithmeticError('pessimistic feasibility without point feasibility')
    support=('verified' if hi is not None else 'unverified' if p is not None
             else 'point_infeasible' if lo is not None else 'optimistic_infeasible')
    return [p,lo,hi],lam,plam,support


def negative_decision(triple,margin):
    mean,lo,hi=triple
    if mean is None or lo is None or hi is None:
        return 'unverified'
    if hi < -margin:
        return 'material_negative'
    if lo > margin:
        return 'material_positive'
    if hi < 0:
        return 'negative_not_materially_resolved'
    if lo > 0:
        return 'positive_not_materially_resolved'
    return 'sign_unresolved'
