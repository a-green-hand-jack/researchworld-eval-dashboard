"""Benchmark prediction from few items: data, splits, IRT, designs, estimators, metrics."""
import numpy as np, joblib, os, hashlib
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import rankdata

DATA = os.environ.get('BP_DATA', '/work/data_raw')
OPENLLM = ['arc_challenge', 'bbh', 'gpqa', 'ifeval', 'mmlu_pro', 'musr', 'openllm_math']
HELM = ['commonsense', 'gsm', 'legalbench', 'math', 'med_qa', 'mmlu']
BENCHMARKS = OPENLLM + HELM
NS = [10, 20, 50, 100, 200]


def seed_of(*key):
    h = hashlib.sha256('|'.join(map(str, key)).encode()).digest()
    return int.from_bytes(h[:8], 'little')


def rng_of(*key):
    return np.random.default_rng(seed_of(*key))


# ---------------------------------------------------------------- data
def load_benchmark(name):
    """Return Y (models x items, float 0/1), names (list or None). Duplicate-name rows are dropped (identical)."""
    Y = np.asarray(joblib.load(f'{DATA}/{name}.jbl')).astype(np.float64)
    names = None
    if name in OPENLLM:
        names = joblib.load(f'{DATA}/{name}_models.jbl')
    elif os.path.exists(f'{DATA}/helm_model_list.txt'):
        lst = open(f'{DATA}/helm_model_list.txt').read().splitlines()
        if len(lst) == Y.shape[0]:
            names = lst
    if names is not None:
        assert len(names) == Y.shape[0]
        seen, keep = set(), []
        for i, n in enumerate(names):
            if n not in seen:
                seen.add(n); keep.append(i)
        Y = Y[keep]; names = [names[i] for i in keep]
    return Y, names


def family_of(name):
    return name.split('/')[0] if '/' in name else name.split('_')[0]


# ---------------------------------------------------------------- splits
def make_splits(Y, names, bench):
    """List of dicts {kind, rep, tgt (idx), src (idx)}."""
    M = Y.shape[0]
    acc = Y.mean(1)
    out = []
    def add(kind, rep, tgt):
        tgt = np.sort(np.asarray(tgt)); src = np.setdiff1d(np.arange(M), tgt)
        out.append(dict(kind=kind, rep=rep, tgt=tgt, src=src))
    nt = max(8, int(round(0.2 * M)))
    for r in range(10):
        rg = rng_of('split', bench, 'random', r)
        add('random', r, rg.permutation(M)[:nt])
    if names is not None:
        fam = np.array([family_of(n) for n in names])
        ufam = np.unique(fam)
        rg = rng_of('split', bench, 'family')
        order = rg.permutation(len(ufam))
        sizes = {f: (fam == f).sum() for f in ufam}
        folds = [[] for _ in range(5)]; load = [0] * 5
        for f in sorted(ufam[order], key=lambda f: -sizes[f]):   # greedy balanced
            k = int(np.argmin(load)); folds[k].append(f); load[k] += sizes[f]
        for k in range(5):
            add('family', k, np.where(np.isin(fam, folds[k]))[0])
    order = np.argsort(acc, kind='stable')
    for q, kind in [(0.5, 'top50'), (0.2, 'top20'), (0.1, 'top10')]:
        add(kind, 0, order[-max(8, int(round(q * M))):])
    add('bottom20', 0, order[:max(8, int(round(0.2 * M)))])
    return out


# ---------------------------------------------------------------- metrics
def spearman(a, b):
    ra, rb = rankdata(a, axis=-1), rankdata(b, axis=-1)
    ra = ra - ra.mean(-1, keepdims=True); rb = rb - rb.mean(-1, keepdims=True)
    den = np.sqrt((ra ** 2).sum(-1) * (rb ** 2).sum(-1))
    with np.errstate(invalid='ignore', divide='ignore'):
        return (ra * rb).sum(-1) / den


def kendall(a, b):
    """Kendall tau-b along last axis (a,b: (..., T)); O(T^2)."""
    da = np.sign(a[..., :, None] - a[..., None, :]); db = np.sign(b[..., :, None] - b[..., None, :])
    num = (da * db).sum((-1, -2))
    den = np.sqrt((da ** 2).sum((-1, -2)) * (db ** 2).sum((-1, -2)))
    with np.errstate(invalid='ignore', divide='ignore'):
        return num / den


# ---------------------------------------------------------------- IRT (multidimensional 2PL, MAP)
def _softplus(x):
    return np.logaddexp(0, x)


def _unpack(x, S, N, d):
    return x[:S * d].reshape(S, d), x[S * d:S * d + N * d].reshape(N, d), x[S * d + N * d:]


def mirt_loss_grad(x, Yf, S, N, d, lam_t, lam_a, lam_b):
    T, A, b = _unpack(x, S, N, d)
    L = (T.astype(np.float32) @ A.T.astype(np.float32)) + b.astype(np.float32)
    e = np.exp(-np.abs(L))
    sp = np.maximum(L, 0) + np.log1p(e)                 # softplus(L)
    P = np.where(L >= 0, 1.0, e) / (1.0 + e)            # sigmoid(L)
    loss = float((sp - Yf * L).sum(dtype=np.float64)) + 0.5 * lam_t * (T ** 2).sum() + 0.5 * lam_a * (A ** 2).sum() + 0.5 * lam_b * (b ** 2).sum()
    G = P - Yf
    g = np.concatenate([(G @ A.astype(np.float32) + lam_t * T).ravel(), (G.T @ T.astype(np.float32) + lam_a * A).ravel(), G.sum(0, dtype=np.float64) + lam_b * b])
    return loss, g.astype(np.float64)


def fit_mirt(Y, d, lam_t=1.0, lam_a=1.0, lam_b=0.01, seed=0, maxiter=300):
    """logit P(Y_mi=1) = theta_m . a_i + b_i ; N(0,1/lam) priors. Returns theta (S,d), A (N,d), b (N,)."""
    S, N = Y.shape
    rg = np.random.default_rng(seed)
    p0 = np.clip(Y.mean(0), 0.02, 0.98)
    b0 = np.log(p0 / (1 - p0))
    th0 = 0.1 * rg.standard_normal((S, d)); A0 = 0.1 * rg.standard_normal((N, d))
    if d >= 1:   # warm start from an SVD of the centred responses (sign/scale only roughly)
        Z = (Y - Y.mean(0, keepdims=True))
        U, s, Vt = np.linalg.svd(Z, full_matrices=False) if S * N < 4e6 else _rsvd(Z, d, rg)
        k = min(d, len(s))
        th0[:, :k] = U[:, :k] * np.sqrt(S) * 0.5
        A0[:, :k] = (Vt[:k].T * s[:k] / np.sqrt(S)) * 0.5 / np.sqrt(S) * 4
    x0 = np.concatenate([th0.ravel(), A0.ravel(), b0])

    Yf = Y.astype(np.float32)

    def f(x):
        return mirt_loss_grad(x, Yf, S, N, d, lam_t, lam_a, lam_b)

    res = minimize(f, x0, jac=True, method='L-BFGS-B', options=dict(maxiter=maxiter, maxcor=20))
    T, A, b = _unpack(res.x, S, N, d)
    return dict(theta=T, A=A, b=b, loss=res.fun, nit=res.nit, d=d, lam_t=lam_t)


def _rsvd(Z, k, rg, over=10):
    Q = rg.standard_normal((Z.shape[1], k + over))
    Q, _ = np.linalg.qr(Z @ Q)
    for _ in range(2):
        Q, _ = np.linalg.qr(Z.T @ Q); Q, _ = np.linalg.qr(Z @ Q)
    B = Q.T @ Z
    Ub, s, Vt = np.linalg.svd(B, full_matrices=False)
    return Q @ Ub, s, Vt


# ---------------------------------------------------------------- batched penalised logistic regression
def fit_logit(X, y, w, off, pen, iters=25):
    """Maximise sum_i w_i [y_i eta_i - softplus(eta_i)] - 0.5 sum_j pen_j beta_j^2, eta = off + X beta.
    X (B,n,p), y (B,n), w (B,n), off (B,n) or broadcastable, pen (p,). Damped Newton. Returns beta (B,p)."""
    B, n, p = X.shape
    beta = np.zeros((B, p))
    I = np.diag(pen)[None]
    for _ in range(iters):
        eta = np.clip(off + np.einsum('bnp,bp->bn', X, beta), -30, 30)
        mu = expit(eta)
        g = np.einsum('bnp,bn->bp', X, w * (y - mu)) - pen * beta
        W = w * mu * (1 - mu)
        H = np.einsum('bnp,bn,bnq->bpq', X, W, X) + I
        step = np.linalg.solve(H, g[..., None])[..., 0]
        nrm = np.linalg.norm(step, axis=1, keepdims=True)
        step = step * np.minimum(1.0, 4.0 / np.maximum(nrm, 1e-12))
        beta = beta + step
        if np.abs(step).max() < 1e-7:
            break
    return beta


# ---------------------------------------------------------------- designs: return idx (R,n), omega (R,n) summing to 1
def design_srs(N, n, R, rg, **_):
    idx = np.stack([rg.permutation(N)[:n] for _ in range(R)])
    return idx, np.full((R, n), 1.0 / n)


def design_strat(N, n, R, rg, pdiff, **_):
    """Stratify items sorted by source difficulty into n contiguous equal-size strata; one random item per stratum."""
    idx = np.empty((R, n), int); om = np.empty((R, n))
    for r in range(R):
        order = np.argsort(pdiff + 1e-9 * rg.random(N), kind='stable')
        parts = np.array_split(order, n)
        idx[r] = [rg.choice(p) for p in parts]
        om[r] = [len(p) / N for p in parts]
    return idx, om


def design_anchor(N, n, R, rg, emb, **_):
    """k-means anchors: items nearest to centroids; weights = cluster sizes (Vivek et al.; tinyBenchmarks)."""
    from sklearn.cluster import KMeans
    idx = np.empty((R, n), int); om = np.zeros((R, n))
    for r in range(R):
        km = KMeans(n_clusters=n, n_init=1, max_iter=60, random_state=int(rg.integers(2 ** 31)), algorithm='lloyd').fit(emb)
        lab = km.labels_
        used = set(); k = 0
        for c in range(n):
            mem = np.where(lab == c)[0]
            if len(mem) == 0:
                continue
            dist = ((emb[mem] - km.cluster_centers_[c]) ** 2).sum(1)
            idx[r, k] = mem[np.argmin(dist)]; om[r, k] = len(mem) / N; used.add(idx[r, k]); k += 1
        while k < n:            # fewer non-empty clusters than n: pad with zero-weight unused items
            j = int(rg.integers(N))
            if j not in used:
                used.add(j); idx[r, k] = j; om[r, k] = 0.0; k += 1
    return idx, om


def design_info(N, n, R, rg, irt, **_):
    """Greedy D-optimal item selection on source-averaged Fisher information of the ability model (deterministic)."""
    T, A, b = irt['theta'], irt['A'], irt['b']
    d = A.shape[1]
    X = np.concatenate([A, np.ones((N, 1))], 1)       # features of eta = theta.a + b ; info wrt theta
    P = expit(T @ A.T + b)                              # (S,N)
    Wt = (P * (1 - P)).mean(0)                          # (N,)  source-averaged p(1-p)
    Ia = Wt[:, None, None] * A[:, :, None] * A[:, None, :]   # (N,d,d)
    M = np.eye(d) * 1.0
    chosen = []
    avail = np.ones(N, bool)
    for _ in range(n):
        Mi = np.linalg.inv(M)
        # logdet(M+I_i)-logdet(M) = logdet(I + M^-1 I_i); I_i = w a a^T rank one -> log(1 + w a^T M^-1 a)
        gain = np.log1p(Wt * np.einsum('ij,jk,ik->i', A, Mi, A))
        gain[~avail] = -np.inf
        j = int(np.argmax(gain)); chosen.append(j); avail[j] = False
        M = M + Ia[j]
    idx = np.tile(np.array(chosen), (R, 1))
    return idx, np.full((R, n), 1.0 / n)


# ---------------------------------------------------------------- estimators
def est_mean(ys, om, **_):
    return (ys * om[:, None, :]).sum(-1)                # ys (R,T,n), om (R,n) -> (R,T)


def _theta_map(ys, idx, irt, pen_t):
    """MAP ability (no intercept) for each (draw,target): offset b, features A[idx]."""
    R, T, n = ys.shape
    A, b = irt['A'], irt['b']
    X = np.broadcast_to(A[idx][:, None], (R, T, n, A.shape[1])).reshape(R * T, n, -1)
    off = np.broadcast_to(b[idx][:, None], (R, T, n)).reshape(R * T, n)
    y = ys.reshape(R * T, n)
    th = fit_logit(X, y, np.ones_like(y), off, np.full(A.shape[1], pen_t))
    return th.reshape(R, T, -1)


def _pop_mean_pred(th, c, irt, idx_mask=None):
    """mean over all N items of sigma(b + c + A th): th (R,T,d), c (R,T) -> (R,T), and per-draw unseen mean."""
    A, b = irt['A'], irt['b']
    R, T, d = th.shape
    L = (th.reshape(R * T, d) @ A.T + b + c.reshape(R * T, 1))
    P = expit(L).reshape(R, T, -1)
    return P


def est_pirt(ys, idx, om, irt, N, **_):
    R, T, n = ys.shape
    th = _theta_map(ys, idx, irt, irt['lam_t'])
    P = _pop_mean_pred(th, np.zeros((R, T)), irt)
    mask = np.ones((R, N), bool); np.put_along_axis(mask, idx, False, 1)
    unseen = (P * mask[:, None]).sum(-1) / mask.sum(-1)[:, None]
    lam = n / N
    return lam * est_mean(ys, om) + (1 - lam) * unseen


def est_gpirt(ys, idx, om, irt, N, lam_gp, **_):
    z1 = est_mean(ys, om); z2 = est_pirt(ys, idx, om, irt, N)
    return lam_gp * z1 + (1 - lam_gp) * z2


def est_cal(ys, idx, om, irt, N, pen_cal, free_slope=False, **_):
    """Calibrated model-assisted estimator: weighted ridge logistic fit of y on [1, A_i] with offset b_i (free
    intercept, optionally free difficulty slope), prediction averaged over ALL items, plus design-weighted mean
    residual (generalised difference estimator)."""
    R, T, n = ys.shape
    A, b = irt['A'], irt['b']
    d = A.shape[1]
    cols = [np.ones((R, n, 1)), A[idx]]
    pen = [1e-3] + [pen_cal] * d
    off = b[idx]
    if free_slope:           # coefficient on b_i (shrunk to 0 => difficulty scale fixed at the source value)
        cols.append((b[idx])[..., None]); pen.append(pen_cal)
    X1 = np.concatenate(cols, -1)
    p = X1.shape[-1]
    X = np.broadcast_to(X1[:, None], (R, T, n, p)).reshape(R * T, n, p)
    offb = np.broadcast_to(off[:, None], (R, T, n)).reshape(R * T, n)
    w = np.broadcast_to((om * n)[:, None], (R, T, n)).reshape(R * T, n)
    y = ys.reshape(R * T, n)
    beta = fit_logit(X, y, w, offb, np.array(pen))
    c = beta[:, 0]; th = beta[:, 1:1 + d]
    eta_S = np.clip(offb + np.einsum('bnp,bp->bn', X, beta), -30, 30)
    resid = ((y - expit(eta_S)) * om.repeat(T, 0)).sum(-1) if False else ((y - expit(eta_S)).reshape(R, T, n) * om[:, None, :]).sum(-1)
    L = th @ A.T + b + c[:, None]
    if free_slope:
        L = L + beta[:, -1:] * b
    Pall = expit(L).reshape(R, T, N).mean(-1)
    return Pall + resid


def est_reg(ys, idx, om, src_full, Ysrc, N, **_):
    """Ridge regression (GCV) of source full-benchmark accuracy on source responses to the sampled items."""
    R, T, n = ys.shape
    out = np.empty((R, T))
    ym = src_full.mean(); yc = src_full - ym
    for r in range(R):
        X = Ysrc[:, idx[r]]; xm = X.mean(0); Xc = X - xm
        U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
        Uy = U.T @ yc
        best = None
        for alpha in np.logspace(-2, 3, 11) * max(1.0, s[0] ** 2 / 1000):
            f = s ** 2 / (s ** 2 + alpha)
            # GCV
            res = yc - U @ (f * Uy)
            h = (U ** 2) @ f
            loo = (res / (1 - h)) ** 2
            sc = loo.mean()
            if best is None or sc < best[0]:
                best = (sc, alpha)
        alpha = best[1]
        coef = Vt.T @ ((s / (s ** 2 + alpha)) * Uy)
        out[r] = ym + (ys[r] - xm) @ coef
    return np.clip(out, 0, 1)


def est_same(ys, idx, om, irt, N, pen_t, kappa=None, **_):
    """Shift-adaptive model-assisted estimator. Model part: MAP ability (prior precision pen_t), population mean of
    predicted probabilities Zm. Discrepancy delta = design-weighted mean of (y - p_hat) over the sample.
    Zhat = Zm + kappa*delta with kappa = b2/(b2+v), b2 = max(delta^2 - v, 0), v = estimated variance of delta
    (kappa=0: pure model, kappa=1: difference estimator). Returns Zhat (R,T) and kappa (R,T)."""
    R, T, n = ys.shape
    A, b = irt['A'], irt['b']
    th = _theta_map(ys, idx, irt, pen_t)
    P = _pop_mean_pred(th, np.zeros((R, T)), irt)                 # (R,T,N)
    Zm = P.mean(-1)
    pS = np.take_along_axis(P, np.broadcast_to(idx[:, None], (R, T, n)), 2)
    res = ys - pS
    delta = (res * om[:, None, :]).sum(-1)
    neff = 1.0 / (om ** 2).sum(-1)                                  # Kish effective sample size per draw
    var = (om[:, None, :] * (res - delta[..., None]) ** 2).sum(-1) / np.maximum(neff[:, None] - 1, 1) * (1 - neff[:, None] / N)
    var = np.maximum(var, 1e-6)
    b2 = np.maximum(delta ** 2 - var, 0.0)
    kap = b2 / (b2 + var) if kappa is None else np.full_like(delta, kappa)
    return Zm + kap * delta, kap


def est_stack(ys, idx, om, Ysrc, N, alphas=None, **_):
    """Ridge 'model-stacking' difference estimator. For each (draw, target): ridge regression (with free intercept)
    of the sampled responses y_S on the source models' responses to the same items; the fitted function f_i =
    c + w . Ysrc[:, i] is evaluated on ALL N items. alpha chosen by leave-one-item-out (closed form).
    Returns dict: model (mean_all f), diff (model + LOO-corrected mean residual), kappa-shrunk 'same' version."""
    R, T, n = ys.shape
    S = Ysrc.shape[0]
    Zm = np.empty((R, T)); Zd = np.empty((R, T)); Zs = np.empty((R, T)); Kp = np.empty((R, T)); Br = np.empty((R, T))
    Fall = Ysrc.T                                          # (N,S)
    Fall_c = Fall - Fall.mean(0)
    mu_all = Fall.mean(0)
    for r in range(R):
        F = Ysrc[:, idx[r]].T                              # (n,S)
        fm = F.mean(0); Fc = F - fm
        U, s, Vt = np.linalg.svd(Fc, full_matrices=False)  # Fc = U s Vt  (n x k)
        y = ys[r].T                                        # (n,T)
        ym = y.mean(0)
        yc = y - ym
        Uy = U.T @ yc                                      # (k,T)
        best = None
        grid = np.logspace(-3, 2, 11) * (s[0] ** 2)
        scs = []
        for a in grid:
            f = s ** 2 / (s ** 2 + a)                      # (k,)
            fit = U @ (f[:, None] * Uy)
            h = ((U ** 2) @ f) + 1.0 / n                   # leverage incl. intercept
            res = yc - fit
            loo = res / (1 - h)[:, None]
            scs.append((loo ** 2).mean(0))
        scs = np.array(scs)                                # (G,T)
        ai = scs.argmin(0)
        for t in range(T):
            a = grid[ai[t]]
            f = s ** 2 / (s ** 2 + a)
            w = Vt.T @ ((s / (s ** 2 + a)) * Uy[:, t])     # (S,)
            c = ym[t] - fm @ w
            pred_all = c + Fall @ w
            fit_S = U @ (f * Uy[:, t]) + ym[t]
            h = ((U ** 2) @ f) + 1.0 / n
            loo_res = (y[:, t] - fit_S) / (1 - h)
            res_in = y[:, t] - fit_S
            Zm[r, t] = np.clip(pred_all, 0, 1).mean()
            delta = (loo_res * om[r]).sum()
            neff = 1.0 / (om[r] ** 2).sum()
            v = max((om[r] * (loo_res - delta) ** 2).sum() / max(neff - 1, 1) * (1 - neff / N), 1e-6)
            b2 = max(delta ** 2 - v, 0.0); k = b2 / (b2 + v)
            Zd[r, t] = Zm[r, t] + delta
            Zs[r, t] = Zm[r, t] + k * delta; Kp[r, t] = k
            Br[r, t] = (om[r] * loo_res ** 2).sum()
    return dict(model=Zm, diff=Zd, same=Zs, kappa=Kp, brier=Br)


# ---------------------------------------------------------------- select-and-correct estimator (SAC)
def _sample_fit(ys, idx, w, irt, pen, intercept):
    """Weighted ridge-logistic fit per (draw,target) on sample items. w: (R,n) or (R,T,n). Returns beta (R,T,p)."""
    R, T, n = ys.shape
    A, b = irt['A'], irt['b']
    d = A.shape[1]
    X1 = A[idx]
    if intercept:
        X1 = np.concatenate([np.ones((R, n, 1)), X1], -1)
        pv = np.array([1e-3] + [pen] * d)
    else:
        pv = np.full(d, pen)
    X = np.broadcast_to(X1[:, None], (R, T, n, X1.shape[-1])).reshape(R * T, n, -1)
    off = np.broadcast_to(b[idx][:, None], (R, T, n)).reshape(R * T, n)
    w = np.broadcast_to(w if w.ndim == 3 else w[:, None], (R, T, n)).reshape(R * T, n)
    beta = fit_logit(X, ys.reshape(R * T, n), w, off, pv)
    return beta.reshape(R, T, -1)


def _logits(beta, idx_items, irt, intercept):
    """logit for items (R,m) given beta (R,T,p): returns (R,T,m)."""
    A, b = irt['A'], irt['b']
    if intercept:
        c, th = beta[..., :1], beta[..., 1:]
    else:
        c, th = 0.0, beta
    return np.einsum('rtd,rmd->rtm', th, A[idx_items]) + b[idx_items][:, None] + c


def _pop_mean(beta, irt, intercept, N):
    A, b = irt['A'], irt['b']
    R, T, p = beta.shape
    c, th = (beta[..., 0], beta[..., 1:]) if intercept else (np.zeros((R, T)), beta)
    L = th.reshape(R * T, -1) @ A.T + b + c.reshape(R * T, 1)
    return expit(L).mean(-1).reshape(R, T)


def est_sac(ys, idx, om, irt_p, irt_c, Ysrc, N, pen_t, pen_cal, rg, K=5):
    """Candidates predict the item-level success of the target from the sampled items only:
       f_pirt (IRT MAP ability, prior pen_t), f_cal (IRT + free intercept), f_stack (ridge on source responses),
       f_srs (constant ybar).  Each candidate's out-of-fold (K-fold; LOO for stack) weighted Brier score on the
       sample picks one; the estimate is Zm_f + kappa*delta_f with delta_f the OOF mean residual and
       kappa = b2/(b2+v).  Returns dict of per-candidate estimates and the SAC estimate."""
    R, T, n = ys.shape
    fold = np.stack([rg.permutation(n) % K for _ in range(R)])                      # (R,n)
    out = {}
    cand_Z, cand_B, cand_D, cand_V = [], [], [], []

    def finish(Zm, resid):                                   # resid (R,T,n) OOF residuals
        delta = (resid * om[:, None, :]).sum(-1)
        neff = 1.0 / (om ** 2).sum(-1)
        v = (om[:, None, :] * (resid - delta[..., None]) ** 2).sum(-1) / np.maximum(neff[:, None] - 1, 1) * (1 - neff[:, None] / N)
        v = np.maximum(v, 1e-6)
        b2 = np.maximum(delta ** 2 - v, 0.0)
        kap = b2 / (b2 + v)
        brier = (om[:, None, :] * resid ** 2).sum(-1)
        return Zm + kap * delta, brier, kap, delta

    for name, irt, pen, icpt in [('same', irt_p, pen_t, False), ('cal', irt_c, pen_cal, True)]:
        w_all = (om * n)                                      # (R,n)
        beta = _sample_fit(ys, idx, w_all, irt, pen, icpt)
        Zm = _pop_mean(beta, irt, icpt, N)
        pS_oof = np.empty((R, T, n))
        for k in range(K):
            wk = w_all * (fold != k)                           # (R,n) zero weight on held-out fold
            bk = _sample_fit(ys, idx, wk, irt, pen, icpt)
            Lk = _logits(bk, idx, irt, icpt)                   # (R,T,n)
            m = (fold == k)[:, None, :]
            pS_oof = np.where(m, expit(Lk), pS_oof)
        Z, brier, kap, delta = finish(Zm, ys - pS_oof)
        out[name] = Z; out[name + '_kappa'] = kap
        cand_Z.append(Z); cand_B.append(brier)
    st = est_stack(ys, idx=idx, om=om, Ysrc=Ysrc, N=N)
    # recompute stack's LOO Brier cheaply through the same API: approximate by re-deriving residual variance
    # (est_stack returns Z only), so stack Brier is computed in est_stack_brier below
    out['stack_diff'] = st['diff']; out['stack_model'] = st['model']
    cand_Z.append(st['same']); cand_B.append(st['brier'])
    ybar = (ys * om[:, None, :]).sum(-1)
    loo_srs = (ys - ybar[..., None]) * (n / (n - 1))
    cand_Z.append(ybar); cand_B.append((om[:, None, :] * loo_srs ** 2).sum(-1))
    out['srs'] = ybar
    CZ = np.stack(cand_Z); CB = np.stack(cand_B)            # (J,R,T)
    j = CB.argmin(0)
    out['sac'] = np.take_along_axis(CZ, j[None], 0)[0]
    out['sac_choice'] = j
    return out
