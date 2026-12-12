"""One- and two-bin finite-population tails; see CERTIFICATION.md for error proof."""
import numpy as np
from numba import njit

ERR = 1e-10
FLOOR = 1e-280
AMBIG, CAP, CROSSED, EMPTY_BIN, CONSTANT, WALD_SINGULAR, BET_EMPTY, WALD_FALLBACK = 1, 2, 4, 8, 16, 32, 64, 128
NUMERIC = AMBIG | CAP


@njit(cache=True)
def weights(M, K, m, w, s):
    """Mode-scaled weights and unnormalized inclusive suffixes."""
    a = max(0, m-(M-K))
    b = min(K, m)
    mode = min(b, max(a, ((m+1)*(K+1))//(M+2)))
    w[mode] = 1.
    for x in range(mode, b):
        num = (K-x)*(m-x)
        den = (x+1)*(M-K-m+x+1)
        w[x+1] = max(FLOOR, w[x]*(num/den))
    for x in range(mode, a, -1):
        num = x*(M-K-m+x)
        den = (K-x+1)*(m-x+1)
        w[x-1] = max(FLOOR, w[x]*(num/den))
    s[b+1] = 0.
    for x in range(b, a-1, -1):
        s[x] = s[x+1]+w[x]
    return a, b


@njit(cache=True)
def separated(p, c):
    """-1 certified p<=cutoff, +1 certified p>cutoff, 0 ambiguous."""
    if p < c-ERR:
        return -1
    if p > c+ERR:
        return 1
    return 0


@njit(cache=True)
def marginal(M, m, x, cutoff):
    if m == 0 or m == M or x == 0:
        return x, 0
    l, r = x, M-m+x
    w, s = np.empty(m+1), np.empty(m+2)
    flag = 0
    while l < r:
        k = (l+r)//2
        a, b = weights(M, k, m, w, s)
        p = s[x]/s[a]  # x in support by construction
        v = separated(p, cutoff)
        if v < 0:
            l = k+1
        else:
            r = k
            if v == 0:
                flag |= AMBIG
    return l, flag


@njit(cache=True)
def marginal_interval(M, m, x, cutoff):
    l, f = marginal(M, m, x, cutoff)
    u, g = marginal(M, m, m-x, cutoff)
    return l, M-u, f|g


def workspace(M, m):
    # m below refers to the entire audit size when both strata share this allocation bound.
    assert 0 <= m <= min(sum(M), 1024) and max(M) <= 1_000_000 and min(M) > 0
    return (np.empty((M[0]+1, m+2)), np.empty((M[1]+1, m+2)),
            np.empty((M[0]+1, m+2)), np.empty((M[1]+1, m+2)),
            np.full(M[0]+1, -1, dtype=np.int64), np.full(M[1]+1, -1, dtype=np.int64))


@njit(cache=True)
def getrow(M, K, m, token, w, s, stamps):
    if stamps[K] != token:
        a, b = weights(M, K, m, w[K], s[K])
        stamps[K] = token
    else:
        a = max(0, m-(M-K))
        b = min(K, m)
    return a,b


@njit(cache=True)
def prob(q, k0, k1, ws):
    M0, M1, m0, m1, h0, h1, d, token = q
    a, b = getrow(M0, k0, m0, token, ws[0], ws[2], ws[4])
    c, e = getrow(M1, k1, m1, token, ws[1], ws[3], ws[5])
    if h1 == 0:
        i = (d+h0-1)//h0 if h0 else a
        if i <= a:
            return 1.
        if i > b:
            return 0.
        return ws[2][k0,i]/ws[2][k0,a]
    total = 0.
    for i in range(a,b+1):
        j = (d-h0*i+h1-1)//h1
        if j <= e:
            total += ws[0][k0,i]*ws[3][k1,max(j,c)]
    return total/(ws[2][k0,a]*ws[3][k1,c])


@njit(cache=True)
def profile(q, t, box, cutoff, cap, ws):
    l0,u0,l1,u1 = box
    if t < l0+l1:
        return -1, 0, 0
    if t >= u0+u1:
        v = separated(prob(q,u0,u1,ws),cutoff)
        return v, int(v == 0)*AMBIG, 1
    a,b = max(l0,t-u1), min(u0,t-l1)
    # DFS with a logarithmic stack. Keep searching after uncertain leaves: a positive
    # point witness anywhere certifies nonrejection even if another leaf was ambiguous.
    left = np.empty(64,np.int64)
    right = np.empty(64,np.int64)
    left[0], right[0] = a,b
    size, examined, flag = 1,0,0
    while size:
        if examined >= cap:
            return 0, flag|CAP, examined
        size -= 1
        l,u = left[size],right[size]
        examined += 1
        upper = separated(prob(q,u,t-l,ws),cutoff)
        if upper < 0:
            continue
        if l == u:
            if upper > 0:
                return 1, 0, examined
            flag |= AMBIG
            continue
        mid = (l+u)//2
        if separated(prob(q,mid,t-mid,ws),cutoff) > 0:
            return 1,0,examined
        left[size],right[size] = l,mid
        left[size+1],right[size+1] = mid+1,u
        size += 2
    if flag:
        return 0,flag,examined
    return -1,0,examined


@njit(cache=True)
def solve_lower(q, x0, x1, box, cutoff, cap, ws):
    M0, M1, m0, m1, h0, h1, _, token = q
    q = M0,M1,m0,m1,h0,h1,h0*x0+h1*x1,token
    # On certainty of rejection at k, ideal monotonicity rules out all totals <=k.
    # On unknown, continue ONLY to the left. Never use unknown as a rejection.
    l, r = x0+x1, M0+M1-m0-m1+x0+x1+1  # one-past-support sentinel
    flag, nodes = 0,0
    while l < r:
        k = (l+r)//2
        v,f,c = profile(q,k,box,cutoff,cap,ws)
        flag |= f
        nodes += c
        if v == -1:
            l = k+1
        else:
            r = k
    return l,flag,nodes


@njit(cache=True)
def fit_strata(M0, M1, m0, m1, x0, x1, ws, token, cap, mode):
    """Return integer count bounds, flags and profiled nodes (local/full/rect=0/1/2)."""
    z = EMPTY_BIN if m0*m1 == 0 else 0
    if M0+M1 == m0+m1:
        return x0+x1,x0+x1,z,0
    if mode == 2:
        l0,u0,f = marginal_interval(M0,m0,x0,.0125)
        l1,u1,g = marginal_interval(M1,m1,x1,.0125)
        return finalize(M0+M1,m0+m1,x0+x1,l0+l1,u0+u1,z|f|g,0)
    h0,h1 = M0*m1,M1*m0
    if m0 == 0:
        h1 = 1
    if m1 == 0:
        h0 = 1
    q = M0,M1,m0,m1,h0,h1,0,token
    qref = M0,M1,m0,m1,h0,h1,0,token+1
    if mode == 0:
        l0,u0,f0 = marginal_interval(M0,m0,x0,.00125)
        l1,u1,f1 = marginal_interval(M1,m1,x1,.00125)
        box = (l0,u0,l1,u1)
        refl = (M0-u0,M0-l0,M1-u1,M1-l1)
        z |= f0|f1
        cutoff = .0225
    else:
        box = (0,M0,0,M1)
        refl = box
        cutoff = .025
    a,f,b = solve_lower(q,x0,x1,box,cutoff,cap,ws)
    c,g,d = solve_lower(qref,m0-x0,m1-x1,refl,cutoff,cap,ws)
    return finalize(M0+M1,m0+m1,x0+x1,a,M0+M1-c,z|f|g,b+d)


@njit(cache=True)
def finalize(M, m, x, a, b, flags, n_nodes):
    a,b = max(a,x),min(b,M-m+x)
    if a > b:
        return x,M-m+x,flags|CROSSED,n_nodes
    return a,b,flags,n_nodes
