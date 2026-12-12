"""Fully interacted OLS and two-round ReFeX-LASSO regression adjustment."""
import argparse
from pathlib import Path
import time

import numpy as np
import pandas as pd
from numba import njit

from .design import DESIGNS
from .graphs import rng, suite
from .models import inverse
from .simulate import MECHANISMS, RHOS, TAU, graph_setup, mechanism, obs_noise


IDS = (*range(9, 18), *range(27, 38))  # all medium-size factorial and topology cells
LAMBDA_FRACTIONS = np.geomspace(1., 0.005, 24)
METHODS_EXTENSION = ("chin_fraction", "refex", "post_refex")


@njit(cache=True)
def triangles(indptr, indices):
    out = []
    for i in range(len(indptr)-1):
        for p in range(indptr[i], indptr[i+1]):
            j = indices[p]
            if j <= i:
                continue
            a = p + 1
            b = indptr[j]
            while b < indptr[j+1] and indices[b] <= j:
                b += 1
            while a < indptr[i+1] and b < indptr[j+1]:
                x, y = indices[a], indices[b]
                if x == y:
                    out.append((i,j,x))
                    a += 1
                    b += 1
                elif x < y:
                    a += 1
                else:
                    b += 1
    result = np.empty((len(out), 3), dtype=np.int32)
    for l in range(len(out)):
        result[l,0], result[l,1], result[l,2] = out[l]
    return result


@njit(cache=True)
def ego_edge_counts(T, z):
    out = np.zeros((len(z), 3))  # mixed, treated/treated, total
    for q in range(len(T)):
        i,j,k = T[q]
        for a,b,c in ((i,j,k), (j,i,k), (k,i,j)):
            total = z[b]+z[c]
            if total == 1:
                out[a,0] += 1
            if total == 2:
                out[a,1] += 1
            out[a,2] += 1
    return out


def features(T, z, count, s, P):
    ego = ego_edge_counts(T, z)
    X = np.column_stack([s, count, ego[:,0]/np.maximum(ego[:,2],1),
                         ego[:,1]/np.maximum(ego[:,2],1)])
    mu = P @ X
    return np.column_stack([X, mu, np.maximum(P @ (X*X) - mu*mu, 0.)])


def gram_moments(X, Y, folds):
    joined = np.column_stack([X,Y])
    return np.array([joined[folds != i].T @ joined[folds != i] for i in range(3)]), joined.T @ joined


@njit(cache=True)
def lasso_path(G, cross, penalties):
    # G, cross already residualized by the unpenalized features. The original
    # feature scaling was held fixed across folds (preprocessing uses X only).
    out = np.zeros((len(penalties), len(cross)))
    coeff = np.zeros_like(cross)
    conv = np.ones(len(penalties), dtype=np.bool_)
    for i, lam in enumerate(penalties):
        for iteration in range(2000):
            biggest = 0.
            for j in range(len(cross)):
                if G[j,j] <= 1e-11:
                    continue
                r = cross[j] - (G[j] @ coeff) + G[j,j]*coeff[j]
                val = np.sign(r) * max(abs(r)-lam, 0.) / G[j,j]
                biggest = max(biggest, abs(coeff[j] - val))
                coeff[j] = val
            if biggest <= 1e-6 * (1 + np.max(np.abs(coeff))):
                break
        else:
            conv[i] = False
        out[i] = coeff
    return out, conv


def profile(M, forced, active, response):
    U = np.asarray(forced, dtype=int)
    A = np.asarray(active, dtype=int)
    B, _ = inverse(M[np.ix_(U,U)])
    R = M[np.ix_(U,A)]
    uy = M[U,response]
    G = M[np.ix_(A,A)] - R.T @ B @ R
    c = M[A,response] - R.T @ B @ uy
    return G, c, B, R, uy


def select(tr, full, sizes, forced, active, response):
    G,c,*_ = profile(full, forced, active, response)
    if np.max(np.abs(c), initial=0.) < 1e-11*sum(sizes)/2:
        return [], 0
    penalties = np.max(np.abs(c)) * LAMBDA_FRACTIONS / (sum(sizes)/2)
    order = [*forced, *active]
    cv = np.zeros(len(penalties))
    ok = np.ones(len(penalties), dtype=bool)
    for s, M in zip(sizes, tr):
        g, h, B, R, uy = profile(M, forced, active, response)
        coef, conv = lasso_path(g/s, h/s, penalties)
        ok &= conv
        coef = np.column_stack([(uy[None,:] - coef @ R.T) @ B.T, coef])
        hold = full - M
        cv += (np.einsum("ij,jk,ik->i", coef, hold[np.ix_(order,order)], coef) -
               2 * (coef @ hold[order,response]))  # held response squares constant by lambda
    coef, conv = lasso_path(G/(sum(sizes)/2), c/(sum(sizes)/2), penalties)
    ok &= conv
    if not ok.any():
        return [], len(ok)
    idx = np.argmin(np.where(ok, cv, np.inf))
    return [j for j, v in zip(active, coef[idx]) if abs(v) > 1e-7], int((~ok).sum())


def arm_operator(gram, target):
    Mp, null = inverse(gram)
    if np.max(np.abs(null.T @ target), initial=0.) > 1e-7:
        return None
    a = Mp @ target
    if np.max(np.abs(gram @ a - target), initial=0.) > 1e-6:
        return None
    return a


def endpoint_fit(grams, responses, cols, target):
    op = [arm_operator(grams[j][np.ix_(cols,cols)], target[j,cols]) for j in (0,1)]
    if any(x is None for x in op):
        return np.full(responses[0].shape[1], np.nan)
    return op[1] @ responses[1][cols] - op[0] @ responses[0][cols]


def trial(spec, rep, d, P, b, groups, folds, truth, T, endpoint):
    n = len(b)
    g = rng(2, spec.id, rep)
    bits = g.integers(0, 2, size=n).astype(float)[:d.k]
    raw, block = g.standard_normal(n), g.standard_normal(20)
    z, count, s = d.exposure(bits)
    s2 = np.clip(P @ s, 0., 1.)
    y = (0.75 + 0.25*b[:,None] + TAU*z[:,None] + mechanism(z,s,s2,b))[:,:,None]
    Y = (y + obs_noise(raw, block, groups)[:,None,:]).reshape(n,-1)
    f = features(T, z, count, s, P)
    mu, sd = f.mean(axis=0), f.std(axis=0)
    sd[sd < 1e-10] = 1.
    f = (f-mu)/sd
    target = (endpoint-mu)/sd
    # Within-arm OLS refit uses an intercept, static b, and selected graph features.
    static = [b] if np.std(b) > 1e-12 else []
    core = 1+len(static)
    X = np.column_stack([np.ones(n), *static, f])
    target = np.column_stack([np.ones(2), np.zeros((2,len(static))), target])
    mask = z == 1
    armX = [X[~mask],X[mask]]
    G = [xx.T @ xx for xx in armX]
    XY = [xx.T @ Y[mm] for xx,mm in zip(armX,[~mask,mask])]
    chin = endpoint_fit(G, XY, list(range(core+1)), target)
    # Selection is pooled, forcing intercept, treatment and any baseline column.
    # Appending treatment last keeps feature indices equal to endpoint refit indices.
    Xz = np.column_stack([X,z])
    tr, full = gram_moments(Xz, Y, folds)
    fc = [*range(core), X.shape[1]]
    sizes = [np.count_nonzero(folds != i) for i in range(3)]
    stage1 = list(range(core,core+4))
    stage2 = list(range(core+4,core+12))
    rows = []
    for j,name in enumerate(MECHANISMS):
        for l,rho in enumerate(RHOS):
            k = j*len(RHOS) + l
            resp = Xz.shape[1] + k
            first, noncv1 = select(tr, full, sizes, fc, stage1, resp)
            second, noncv2 = select(tr, full, sizes, fc+first, stage2, resp) if first else ([],0)
            post, noncvp = select(tr, full, sizes, fc, stage1+stage2, resp)
            xys = [x[:,k:k+1] for x in XY]
            rf = endpoint_fit(G, xys, [*range(core), *first, *second], target)[0]
            prf = endpoint_fit(G, xys, [*range(core), *post], target)[0]
            rows.append({"graph_id":spec.id,"rep":rep,"design":d.name,"mechanism":name,"rho":rho,
                         "truth":truth[j],"estimate_chin_fraction":chin[k],"estimate_refex":rf,
                         "estimate_post_refex":prf,
                         "refex_feature_mask":sum(1<<(a-core) for a in first+second),
                         "post_refex_feature_mask":sum(1<<(a-core) for a in post),
                         "refex_lambda_candidates_nonconvergent":noncv1+noncv2,
                         "post_refex_lambda_candidates_nonconvergent":noncvp})
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", default="data")
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--reps", default=400, type=int)
    p.add_argument("--ids", default=",".join(map(str,IDS)))
    p.add_argument("--designs", default=",".join(DESIGNS))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for i in map(int, args.ids.split(",")):
        start = time.monotonic()
        spec = suite()[i]
        P,b,groups,folds,truth,designs,_ = graph_setup(spec,args.data_dir)
        A = designs["individual"].A
        T = triangles(A.indptr,A.indices)
        n = len(b)
        endpoint = np.vstack([features(T,np.full(n,z),z*np.diff(A.indptr),np.full(n,z),P).mean(axis=0)
                                for z in (0.,1.)])
        for d in args.designs.split(","):
            rows = []
            for rep in range(args.reps):
                rows.extend(trial(spec,rep,designs[d],P,b,groups,folds,truth,T,endpoint))
            pd.DataFrame(rows).to_parquet(args.output/f"literature_{i:02d}_{d}.parquet",index=False)
        print(f"{i}: {len(T)} triangles, {args.reps} replicates/design, {time.monotonic()-start:.2f}s",flush=True)


if __name__ == "__main__":
    main()
