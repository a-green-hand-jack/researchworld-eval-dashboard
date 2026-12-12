"""Information barriers, matched folds, seeded target rotations and static nested selectors."""
from dataclasses import dataclass
import re

import numpy as np

from models import Covariance

SEEDS = (6143,14219,27103)
N_DRAWS = 24


def rng(*key):
    return np.random.default_rng(np.random.SeedSequence(list(key)))


def train_test(fold,seed,grouped=True):
    ids = np.arange(len(fold))
    n_train = len(ids)-int(np.bincount(fold).max())
    for i in range(int(fold.max())+1):
        test = ids[fold==i]
        remaining = ids[fold!=i]
        train = np.sort(rng(seed,100+int(grouped),i).permutation(remaining)[:n_train])
        yield train,test


def folds(groups,k,seed):
    unique, idx, ct = np.unique(groups,return_inverse=True,return_counts=True)
    k = min(k,len(unique))
    assert k>=2
    order = rng(seed,12).permutation(len(unique))
    order = order[np.argsort(-ct[order],kind='stable')]
    loads = np.zeros(k,dtype=int)
    gfold = np.zeros(len(unique),dtype=int)
    for g in order:
        f = int(np.argmin(loads))
        gfold[g] = f
        loads[f] += ct[g]
    block_folds = gfold[idx]
    row_folds = np.empty(len(groups),dtype=int)
    row_folds[rng(seed,19).permutation(len(groups))] = np.repeat(np.arange(k),loads)
    assert np.array_equal(np.bincount(row_folds),np.bincount(block_folds))
    return dict(blocked=block_folds,row=row_folds)


def task_partitions(task,types,oll=False,related=False):
    d = len(task)
    if oll:
        labels = np.arange(d)
    elif not related:
        labels = np.empty(d,dtype=int)
        cursor = 0
        for i,kind in enumerate(sorted(set(types))):
            indices = np.flatnonzero(np.asarray(types)==kind)
            indices = rng(29081,i).permutation(indices)
            labels[indices] = (cursor+np.arange(len(indices))) % 3
            cursor += len(indices)
    else:
        synonyms = [r'^ArXivHierarchicalClustering',r'^CQADupstack',r'^Massive',r'^MedrxivClustering',r'^StackExchangeClustering']
        key = [next((p for p in synonyms if re.search(p,t)),t) for t in task]
        labels = folds(key,3,29081)['blocked']
    return [(np.flatnonzero(labels!=t),np.flatnonzero(labels==t)) for t in sorted(set(labels))]


def tail_mean(v,fraction=.25,axis=-1):
    v = np.sort(v,axis=axis)
    v = np.moveaxis(v,axis,-1)
    n = v.shape[-1]
    if n == 0:
        return np.full(v.shape[:-1],np.nan)
    # For n<4, take the fractional mass of the worst family; not more than one effective family.
    mass = fraction*n
    w = np.clip(np.arange(n)+1-n+mass,0,1)
    return (v*w).sum(axis=-1)/mass


def targets_for(t,all_tasks,panel):
    return np.setdiff1d(all_tasks,panel,assume_unique=False) if t is None else t


def pooled_panel(model,a,t,k):
    full = np.arange(len(model.mean))
    panel = []
    diag = np.diag(model.cov)
    for _ in range(k):
        post = model.posterior(panel)
        def gain(j):
            target = targets_for(t,full,panel+[j])
            after = np.diag(post)[target] - post[target,j]**2/post[j,j]
            return np.mean(diag[target] - after)
        best = max((int(j) for j in a if j not in panel), key=gain)
        panel.append(best)
    return panel


def singleton_panel(model,a,t,k):
    full = np.arange(len(model.mean))
    def gain(j):
        t0 = targets_for(t,full,[j])
        return np.mean(model.cov[t0,j]**2)/model.cov[j,j]
    return sorted(map(int,a),key=lambda j:-gain(j))[:k]


def diversity_panel(model,a,k):
    # Greedy k-medoids-style facility location on available probe tasks. Absolute correlations permit inversions.
    sd = np.sqrt(np.diag(model.cov))
    sim = np.abs(model.cov[np.ix_(a,a)]/(sd[a,None]*sd[None,a]))
    prev = np.zeros(len(a))
    picked = []
    for _ in range(k):
        gains = np.maximum(sim,prev[:,None]).sum(axis=0)
        gains[picked] = -np.inf
        j = int(np.argmax(gains))
        picked.append(j)
        prev = np.maximum(prev,sim[:,j])
    return a[picked].tolist()


@dataclass
class Replay:
    data: np.ndarray
    group: np.ndarray
    inner: dict
    fits: dict

    @classmethod
    def fit(cls,x,group,seed):
        split = folds(group,4,seed)
        inner = {c:list(train_test(f,seed,c=='blocked')) for c,f in split.items()}
        fitted = {c:[Covariance.fit(x[tr]) for tr,_ in sets] for c,sets in inner.items()}
        return cls(x,group,inner,fitted)

    def panel(self,scheme,a,t,k,weight):
        """Panel selection via held-out historical squared losses and incremental conditioning.

        Maintain posterior covariance per validation row because query availability differs.
        Outer masks/labels cannot enter this object; data are constructed from outer training only.
        """
        x = self.data
        d = x.shape[1]
        full = np.arange(d)
        available = np.isfinite(x)
        _,code = np.unique(self.group,return_inverse=True)
        nf = int(code.max())+1
        init = np.empty_like(x)
        cov = np.empty((len(x),d,d),dtype=float)
        for (_,te),cv in zip(self.inner[scheme],self.fits[scheme],strict=True):
            init[te] = cv.mean
            cov[te] = cv.cov
        current = init.copy()
        true = np.where(available,x,0)
        zero_err = np.where(available,(init-true)**2,0.)
        path, audit = [], []
        def score(candidate):
            ts = targets_for(t,full,path+[candidate])
            count = available[:,ts].sum(axis=1)
            s = count>0
            den = np.bincount(code[s],minlength=nf)
            def group_mse(e):
                row = e[s].sum(axis=1)/count[s]
                return np.bincount(code[s],weights=row,minlength=nf)/np.maximum(den,1)
            base = group_mse(zero_err[:,ts])
            resid = np.where(available[:,candidate],true[:,candidate]-current[:,candidate],0.)
            gain = cov[:,ts,candidate] / cov[:,candidate,candidate,None] * resid[:,None]
            pred = np.clip(current[:,ts]+gain,0,1)
            error = np.where(available[:,ts],(pred-true[:,ts])**2,0.)
            rel = (group_mse(error)-base)/(base+.02**2)
            return float((1-weight)*np.mean(rel)+weight*tail_mean(rel)),int(sum(den==0))
        for _ in range(k):
            best = min(((score(int(j)),int(j)) for j in a if j not in path),key=lambda x:x[0][0])
            (obj,nempty),j = best
            path.append(j)
            audit.append(dict(objective=obj,inner_families=nf,inner_empty_families=nempty))
            # The old covariance/prediction is retained exactly for rows that don't return j.
            ok = available[:,j]
            c = cov[ok,:,j]
            update = c/c[:,j,None]
            current[ok] += update*(x[ok,j]-current[ok,j])[:,None]
            cov[ok] -= c[:,:,None]*update[:,None,:]
        return path,audit


def random_panels(a,k,seed,rot):
    return [rng(seed,38194,rot+1,draw).permutation(a)[:k].tolist() for draw in range(N_DRAWS)]
