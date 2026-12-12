"""Exact continuous score frontiers; cost/witness for every breadth up to d."""
import numpy as np
from numba import njit

# Computational guard for comparisons at equality, not the requested lead.
TOL = 1e-12
MEAN, MEDIAN, QUARTILE = 0, 1, 2
RULES = ('mean','median','lower_quartile')


def scores(x):
    d = x.shape[-1]
    z = np.sort(x, axis=-1)
    return np.stack((np.mean(x, axis=-1), (z[..., (d-1)//2]+z[..., d//2])/2,
                     z[..., (d+3)//4-1]), axis=-1)


@njit(cache=True)
def score(x, rule):
    d = len(x)
    if rule == MEAN:
        return np.sum(x)/d
    sx = np.sort(x)
    if rule == MEDIAN:
        return (sx[(d-1)//2] + sx[d//2])/2
    return sx[(d+3)//4-1]


@njit(cache=True)
def frontier(x, cap, t, rule):
    d = len(x)
    costs = np.full(d+1, np.inf)
    w = np.zeros((d+1,d))
    if t > 1 + TOL:
        return costs, w
    if score(x,rule) >= t - TOL:
        return np.zeros(d+1), w
    u = x+cap
    if score(u,rule) < t - TOL:
        return costs, w
    if rule == MEAN:
        order = np.argsort(-cap)
        need = (t - score(x,rule))*d
        tmp = np.zeros(d)
        remain = need
        for j in range(d):
            i = order[j]
            tmp[i] = min(cap[i], remain)
            remain -= tmp[i]
            if remain <= d*TOL:
                costs[j+1:] = need
                w[j+1:] = tmp
                break
        return costs, w
    desc = np.argsort(-x)
    if rule == QUARTILE or d % 2:
        q = d//2 if rule == MEDIAN else (d+3)//4-1
        r = d-q-np.sum(x >= t-TOL)
        tmp = np.zeros(d)
        done = 0
        total = 0.
        for i in desc:
            if x[i] < t-TOL and u[i] >= t-TOL:
                tmp[i] = min(t-x[i],cap[i])
                total += tmp[i]
                done += 1
                if done == r:
                    costs[r:] = total
                    w[r:] = tmp
                    break
        return costs,w
    # Lower/upper central thresholds a and b. The sample may have ties.
    m = d//2
    lo = max(0.,2*t-1)
    cuts = np.empty(4*d+2)
    cuts[0] = lo
    cuts[1] = t
    for i in range(d):
        cuts[2+4*i] = x[i]
        cuts[3+4*i] = u[i]
        cuts[4+4*i] = 2*t-x[i]
        cuts[5+4*i] = 2*t-u[i]
    below_hi = np.empty(d, np.int64)
    below_low = np.empty(d, np.int64)
    middle_hi = np.empty(d, np.int64)
    pre_b = np.zeros(d+1)
    pre_m = np.zeros(d+1)
    chosen = np.zeros(d,np.bool_)
    tmp = np.zeros(d)
    for candidate in cuts:
        if candidate < lo-TOL or candidate > t+TOL:
            continue
        a = max(lo,min(t,candidate))
        b = 2*t-a
        h=l=bh=bl=mh=0
        for i in desc:
            if x[i] >= b-TOL:
                h+=1
                l+=1
            elif x[i] >= a-TOL:
                l+=1
                if u[i] >= b-TOL:
                    middle_hi[mh]=i
                    pre_m[mh+1]=pre_m[mh]+min(b-x[i],cap[i])
                    mh+=1
            else:
                if u[i] >= b-TOL:
                    below_hi[bh]=i
                    pre_b[bh+1]=pre_b[bh]+min(b-x[i],cap[i])
                    bh+=1
                if u[i] >= a-TOL:
                    below_low[bl]=i
                    bl+=1
        H,L=max(0,m-h),max(0,m+1-l)
        for v in range(max(0,H-mh),min(H,bh)+1):
            nlow=max(0,L-v)
            if bl-v < nlow:
                continue
            k=H+nlow
            cost=pre_b[v]+pre_m[H-v]
            if cost >= costs[k]:
                continue
            chosen[:] = False
            tmp[:] = 0.
            for j in range(v):
                i=below_hi[j]
                tmp[i]=min(b-x[i],cap[i]); chosen[i]=True
            for j in range(H-v):
                i=middle_hi[j]
                tmp[i]=min(b-x[i],cap[i])
            n=0
            for j in range(bl):
                if n==nlow:
                    break
                i=below_low[j]
                if not chosen[i]:
                    tmp[i]=min(a-x[i],cap[i]); cost+=tmp[i]; n+=1
            if cost < costs[k]:
                costs[k]=cost
                w[k]=tmp
    for k in range(1,d+1):
        if costs[k-1] <= costs[k]:
            costs[k]=costs[k-1]
            w[k]=w[k-1]
    return costs,w


@njit(cache=True)
def batch(x, caps, thresholds, rules):
    """caps[row,task]; thresholds[row,column] aligned with rules[column]."""
    n,d=x.shape
    q=len(rules)
    costs=np.empty((n,q,d+1))
    witnesses=np.empty((n,q,d+1,d))
    for i in range(n):
        for r in range(q):
            costs[i,r],witnesses[i,r]=frontier(x[i],caps[i],thresholds[i,r],rules[r])
    return costs,witnesses


@njit(cache=True)
def batch_cost(x,caps,thresholds,rules):
    n,d=x.shape
    q=len(rules)
    costs=np.empty((n,q,d+1))
    for i in range(n):
        for r in range(q):
            costs[i,r]=frontier(x[i],caps[i],thresholds[i,r],rules[r])[0]
    return costs
