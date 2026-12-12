"""Binary tinyBenchmarks p-IRT / g-pIRT, with a dense hierarchical 2PL solver.

The logit is sum_d(a_id * theta_rd - b_i), matching the pinned 2PL.
Use the pinned model and independent Normal/Gamma guide families, Adam
schedule and one ELBO sample/update. Dense matrix multiplication replaces
expanding and gathering one length-D vector per observed response.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.cluster import KMeans

from .data import seed

DIM = 10
EPOCHS = 2000
LR = 0.1
DECAY = 0.9999


def vi_logits(a, theta, b, *, gather=False):
    if gather:
        return (theta[:,None,:]*a[None,:,:]-b.reshape(1,-1,1)).sum(dim=-1)
    return theta@a.T-a.shape[1]*b.T


def two_pl(source, key, *, epochs=EPOCHS, dims=DIM, gather=False):
    import torch
    from torch import distributions as dist
    from torch.nn.functional import binary_cross_entropy_with_logits

    torch.set_num_threads(1)
    torch.manual_seed(seed(*key) % (2**63-1))
    y = torch.tensor(source, dtype=torch.float32)
    r,n = y.shape
    params = []

    def pair(shape):
        p = [torch.nn.Parameter(torch.zeros(shape)) for _ in (0,1)]
        params.extend(p)
        return tuple(p)

    groups = [(pair((m,d)), pair((d,)), pair((d,))) for m,d in ((r,dims),(n,dims),(n,1))]
    opt = torch.optim.Adam(params, lr=LR)
    scheduler = torch.optim.lr_scheduler.ExponentialLR(opt, gamma=DECAY)
    best = float('inf')
    checks = []
    best_epoch = None
    for epoch in range(1,epochs+1):
        opt.zero_grad(set_to_none=True)
        z = []
        kl = 0.
        for (loc,ls), (hloc,hls), (la,lb) in groups:
            q = dist.Normal(loc, ls.exp(), validate_args=False)
            qmu = dist.Normal(hloc,hls.exp(), validate_args=False)
            qu = dist.Gamma(la.exp(),lb.exp(), validate_args=False)
            zc,hm,u = q.rsample(),qmu.rsample(),qu.rsample()
            # Sampled trace ELBO, including hyperpriors equivalent to pinned code.
            kl = kl + (q.log_prob(zc)-dist.Normal(hm,1/u,validate_args=False).log_prob(zc)).sum()
            kl = kl + (qmu.log_prob(hm)-dist.Normal(0.,10.,validate_args=False).log_prob(hm)).sum()
            kl = kl + (qu.log_prob(u)+u).sum()  # Gamma(1,1) has log density -u
            z.append(zc)
        theta,a,b = z
        obj = binary_cross_entropy_with_logits(vi_logits(a,theta,b,gather=gather), y, reduction='sum')+kl
        value = obj.item()
        if not np.isfinite(value):
            raise FloatingPointError(f'non-finite 2PL objective at epoch {epoch}')
        obj.backward()
        opt.step()
        scheduler.step()
        if epoch == 1 or epoch == epochs or epoch % 200 == 0:
            checks.append((epoch,value/y.numel()))
        if value < best:
            best = value
            best_epoch = epoch
            # Native training exports means immediately after the selected update.
            means = [g[0][0].detach().numpy().copy() for g in groups]
    theta,a,b = means
    eta = theta@a.T-dims*b.T
    nll = float((np.logaddexp(0,eta)-eta*source).mean())
    return a.astype(float), b.ravel().astype(float), dict(epochs=epochs,dims=dims,best_epoch=best_epoch,
            best_elbo_loss_per_bit=best/y.numel(), elbo_trace=checks, posterior_mean_nll=nll)


def item_curve(theta,a,b):
    return expit(np.clip(theta[:,None,:]*a[None,:,:]-b[None,:,None],-30.,30.).sum(axis=-1))


def infer_abilities(y, a, b):
    """Analytic gradient of pinned clipped item curve and epsilon-stabilized NLL."""
    def fg(theta, yi):
        z = a*theta-b[:,None]
        p = expit(np.clip(z,-30.,30.).sum(axis=1))
        eps = 1e-10
        obj = -(yi*np.log(p+eps)+(1-yi)*np.log1p(eps-p)).sum()
        dz = ((1-yi)/(1-p+eps)-yi/(p+eps))*p*(1-p)
        grad = (dz[:,None]*a*(np.abs(z)<30.)).sum(axis=0)
        return obj,grad

    status = dict(n_targets=len(y), bfgs_other_exit=0, used_bounded_retry=0, failed_ability=0, small_gradient_retained=0)
    out = []
    for row in y:
        fit = minimize(fg, np.zeros(a.shape[1]), args=(row,), jac=True, method='BFGS',
                       options=dict(gtol=1e-5,maxiter=500))
        x = fit.x
        if not fit.success or not np.all(np.isfinite(x)):
            status['bfgs_other_exit'] += 1
            if np.all(np.isfinite(x)) and np.linalg.norm(fit.jac,ord=np.inf)<=1e-4:
                status['small_gradient_retained'] += 1
            else:
                status['used_bounded_retry'] += 1
                retry = minimize(fg, np.clip(x,-100.,100.) if np.all(np.isfinite(x)) else np.zeros(a.shape[1]),
                    args=(row,), jac=True, method='L-BFGS-B',bounds=[(-100.,100.)]*a.shape[1],options=dict(maxiter=1000,gtol=1e-6))
                if np.all(np.isfinite(retry.x)) and np.isfinite(retry.fun):
                    if not np.isfinite(fit.fun) or retry.fun <= fit.fun+1e-8:
                        x = retry.x
                if not retry.success:
                    status['failed_ability'] += 1
        if not np.all(np.isfinite(x)):
            raise FloatingPointError('no finite target ability')
        out.append(x)
    return np.stack(out),status


def cluster_items(a,b,k,random_state):
    x = np.column_stack((a,b))
    km = KMeans(n_clusters=k,n_init=1,random_state=random_state).fit(x)
    # Constrain the anchor to be a member of its own cluster (no collisions).
    labels = km.labels_.copy()
    # If KMeans returns fewer clusters (all identical), split largest eligible clusters.
    reassign = 0
    for c in np.flatnonzero(np.bincount(labels,minlength=k)==0):
        donor = int(np.argmax(np.bincount(labels,minlength=k)))
        js = np.flatnonzero(labels==donor)
        labels[js[-1]] = c
        reassign += 1
    ids = []
    for c in range(k):
        js = np.flatnonzero(labels==c)
        ids.append(js[np.argmin(((x[js]-x[js].mean(axis=0))**2).sum(axis=1))])
    return np.array(ids),np.bincount(labels,minlength=k)/len(labels),dict(n_iter=int(km.n_iter_),empty_reassigned=reassign)


def pirt(a,b,ids,y):
    theta,status = infer_abilities(y,a[ids],b[ids])
    rem = np.setdiff1d(np.arange(len(b)),ids,assume_unique=True)
    # Batch chunks to avoid an unnecessary peak in ranks/prediction at largest shape.
    totals = [item_curve(theta0,a[rem],b[rem]).sum(axis=1) for theta0 in np.array_split(theta,max(1,(len(theta)+15)//16))]
    return (y.sum(axis=1)+np.concatenate(totals))/len(b),status


def calibrate_mix(a,b,validation,source,budgets):
    # Pinned approximate p-IRT bias calibration: inferred on even IDs, scored on odd IDs.
    theta,status = infer_abilities(validation[:,::2], a[::2], b[::2])
    b_abs = float(np.abs(item_curve(theta,a[1::2],b[1::2]).mean(axis=1)-validation[:,1::2].mean(axis=1)).mean())
    var = float(source.var(axis=1).mean())
    wt = {k: ((b_abs**2)/(var/(4*k)+b_abs**2) if var or b_abs else 0.) for k in budgets}
    return wt,dict(b_abs=b_abs,source_average_row_variance=var,ability=status)
