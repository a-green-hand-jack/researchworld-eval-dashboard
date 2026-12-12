"""Predictors, greedy paths, split-independent numerical kernels (scores in [0,1])."""
from dataclasses import dataclass
import numpy as np


def average_columns(x, median=False):
    m=np.isfinite(x)
    mu=np.full(x.shape[1],0.5)
    useful=m.any(axis=0)
    if median:
        mu[useful]=np.nanmedian(x[:,useful],axis=0)
    else:
        mu[useful]=np.nansum(x[:,useful],axis=0)/m[:,useful].sum(axis=0)
    return mu


@dataclass
class Gaussian:
    mu: np.ndarray
    cov: np.ndarray
    support: np.ndarray | None = None

    @classmethod
    def fit(cls,x,eta=20.,diag_floor=0.02**2, eig_floor=0.01**2,shrink=0.10):
        mu=average_columns(x)
        m=np.isfinite(x).astype(float)
        z=np.where(m,x-mu,0.)
        support=m.T@m
        p=z.T@z
        diag=np.maximum(np.diag(p)/np.maximum(np.diag(support)-1,1),diag_floor)
        # Equivalent to observed centered products / (n-1) * n/(n+eta) for n>=2.
        cov=np.where(support>=2,p/np.maximum(support-1,1)*support/(support+eta),0.)
        cov*=1-shrink
        np.fill_diagonal(cov,diag)
        ev,v=np.linalg.eigh(cov)
        cov=(v*np.maximum(ev,eig_floor))@v.T
        return cls(mu,cov,support.astype(int))

    def state(self, x, panel):
        panel=np.asarray(panel,dtype=int)
        cond=[]
        pred=np.broadcast_to(self.mu,x.shape).copy()
        if not len(panel):
            return pred,[(np.arange(len(x)),self.cov)]
        seen=np.isfinite(x[:,panel])
        codes=seen @ (np.int64(1)<<np.arange(len(panel),dtype=np.int64))
        ones=np.int64(1)<<np.arange(len(panel),dtype=np.int64)
        us, inv=np.unique(codes,return_inverse=True)
        for i,bits in enumerate(us):
            rows=np.flatnonzero(inv==i)
            probes=panel[(bits&ones)!=0]
            if not len(probes):
                cond.append((rows,self.cov))
                continue
            w=np.linalg.solve(self.cov[np.ix_(probes,probes)],self.cov[probes,:])
            pred[rows]+=(x[np.ix_(rows,probes)]-self.mu[probes])@w
            # real covariance update is used by the candidate evaluator.
            c=self.cov-self.cov[:,probes]@w
            cond.append((rows,(c+c.T)/2))
        return pred,cond

    def predict(self,x,panel,clip=True):
        p,_=self.state(x,panel)
        return np.clip(p,0,1) if clip else p


def soft_factor_fit(x,rank,shrink,max_iter=200,tol=1e-5):
    """Rank-constrained Soft-Impute on centered historical columns (no cold rows)."""
    m=np.isfinite(x)
    mu=average_columns(x)
    z=np.where(m,x-mu,0.)
    old=np.zeros_like(z)
    smax=np.linalg.svd(z,compute_uv=False)[0]
    penalty=shrink*smax
    fit_error=np.inf
    iterations=0
    for iterations in range(1,max_iter+1):
        u,s,vt=np.linalg.svd(np.where(m,z,old),full_matrices=False)
        s=np.maximum(s[:rank]-penalty,0.)
        new=(u[:,:rank]*s)@vt[:rank]
        fit_error=np.linalg.norm(new-old)/max(np.linalg.norm(new),1e-12)
        old=new
        if fit_error<=tol:
            break
    factors=vt[:rank].T*(s/max(1,np.sqrt(len(x)-1)))
    # Common floor; unobserved tasks have both the uniform mean and no loadings.
    return mu,factors,(iterations,float(fit_error))


def fold_in(mu,factors,noise):
    c=factors@factors.T
    # Ridge in standardized coordinates, equivalently conditioning with noisy probe returns.
    d=np.maximum(np.diag(c),0.02**2)
    return Gaussian(mu,c+np.diag(noise*d))


def cvar(v,mass=.25,axis=-1):
    """Mean of the largest mass of equally weighted finite groups, with fractional cutoff."""
    vs=np.sort(np.moveaxis(np.asarray(v),axis,-1),axis=-1)[...,::-1]
    mass=mass*vs.shape[-1]
    r=int(mass)
    top=vs[...,:r].sum(axis=-1)
    if r<mass:
        top=top+(mass-r)*vs[...,r]
    return top/mass


def target_indices(panel,targets,n):
    return np.asarray(targets if targets is not None else sorted(set(range(n))-set(panel)), dtype=int)


def pooled_path(cov,candidates,targets,kmax):
    n=len(cov)
    panel=[]
    C=cov.copy()
    for _ in range(kmax):
        remaining=[j for j in candidates if j not in panel]
        if targets is None:
            # Compare total *remaining* fitted variance at the same budget.
            # Includes composition benefit of querying a high-variance task.
            scores=[(np.trace(C)-np.sum(C[:,j]**2)/C[j,j])/(n-len(panel)-1) for j in remaining]
        else:
            scores=[-np.sum(C[targets,j]**2)/C[j,j] for j in remaining]
        j=remaining[np.argmin(scores)]
        col=C[:,j].copy()
        C-=np.outer(col,col)/C[j,j]
        panel.append(j)
    return panel


def central_path(cov,candidates,targets,kmax,diverse=False):
    sd=np.sqrt(np.diag(cov))
    R=np.abs(cov/sd[:,None]/sd[None,:])
    # Maximum coverage tracks diversity over the entire probe--target universe.
    col=np.arange(len(cov)) if targets is None else np.asarray(targets)
    if not diverse:
        ranks=R[np.ix_(col,candidates)].mean(axis=0)
        return [candidates[i] for i in np.argsort(-ranks,kind='stable')[:kmax]]
    coverage=np.zeros(len(col))
    panel=[]
    for _ in range(kmax):
        rem=[j for j in candidates if j not in panel]
        gain=np.maximum(R[np.ix_(col,rem)]-coverage[:,None],0).sum(axis=0)
        j=rem[np.argmax(gain)]
        panel.append(j)
        np.maximum(coverage,R[col,j],out=coverage)
    return panel


def row_loss(x,p):
    n=np.isfinite(x).sum(axis=1)
    diff=x-p
    ae=np.divide(np.nansum(np.abs(diff),axis=1),n,out=np.full(len(n),np.nan),where=n>0)
    se=np.divide(np.nansum(diff**2,axis=1),n,out=np.full(len(n),np.nan),where=n>0)
    return ae,se


def transfer_path(x, groups, inner, candidates, targets, kmax, lam, tau=.02):
    """All validation rows replayed once. Compare candidate to its matched no-probe loss."""
    n,d=x.shape
    unq,gids=np.unique(groups,return_inverse=True)
    ng=len(unq)
    panel=[]
    hist=[]
    known=np.isfinite(x)
    defaults=np.empty_like(x)
    for va,dec in inner:
        defaults[va]=np.where(known[va],(x[va]-dec.mu)**2,0.)
    for k in range(kmax):
        rem=[j for j in candidates if j not in panel]
        states=[]
        for va,dec in inner:
            xv=x[va]
            pred,masks=dec.state(xv,panel)
            states.append((va,pred,masks,xv-pred))
        best=None
        for j in rem:
            target=target_indices(panel+[j],targets,d)
            count=known[:,target].sum(axis=1)
            rows=count>0
            sumg=np.bincount(gids[rows],minlength=ng)
            e=np.empty(n)
            for va,pred,masks,r in states:
                new=pred[:,target].copy()
                for rr,c in masks:
                    h=c[target,j]/c[j,j]
                    new[rr]+=np.nan_to_num(r[rr,j],nan=0.)[:,None]*h
                err=x[np.ix_(va,target)]-np.clip(new,0,1)
                e[va]=np.nansum(err**2,axis=1)
            l0=defaults[:,target].sum(axis=1)
            b0=np.bincount(gids[rows],weights=l0[rows]/count[rows],minlength=ng)
            b1=np.bincount(gids[rows],weights=e[rows]/count[rows],minlength=ng)
            eligible=sumg>0
            rel=(b1[eligible]-b0[eligible])/(b0[eligible]+sumg[eligible]*tau**2)
            mean=float(np.mean(rel))
            upper=float(cvar(rel))
            cost=(1-lam)*mean+lam*upper
            # Strongly avoid reordering numeric ties due to BLAS rounding.
            if best is None or cost < best[0]-1e-12:
                best=(cost,j,mean,upper,len(rel),sum(len(s[2]) for s in states))
        panel.append(best[1])
        hist.append(dict(k=k+1,task=best[1],objective=best[0],mean_relative=best[2],cvar_relative=best[3],families=best[4],val_mask_solves=best[5],candidates=len(rem)))
    return panel,hist


def gain_cells(imputer,x,panel,j,target):
    """Schur identity on common, fully returned probes; no clipping, cellwise valid target support."""
    qs=list(panel)+[j]
    target=np.asarray(target)
    rr=np.flatnonzero(np.isfinite(x[:,qs]).all(axis=1))
    pred,states=imputer.state(x[rr],panel)
    if not len(rr):
        return rr,{n:np.empty((0,len(target))) for n in ('forecast','realized','alignment','cost')}
    assert len(states)==1
    C=states[0][1]
    h=C[target,j]/C[j,j]
    y=x[np.ix_(rr,target)]
    eligible=np.isfinite(y)
    r=y-pred[:,target]
    step=(x[rr,j]-pred[:,j])[:,None]*h
    after=imputer.predict(x[rr],qs,clip=False)[:,target]
    empirical=r**2-(y-after)**2
    alignment=2*r*step
    cost=step**2
    assert np.allclose(empirical,alignment-cost,atol=2e-12,rtol=1e-9,equal_nan=True)
    return rr,dict(forecast=np.where(eligible,C[target,j]**2/C[j,j],np.nan),realized=empirical,
                   alignment=alignment,cost=np.where(eligible,cost,np.nan))
