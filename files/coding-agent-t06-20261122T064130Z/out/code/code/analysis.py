"""Per-leaderboard analysis: certified attacks, honest-noise benchmarks, bootstrap."""
import numpy as np, pandas as pd, zlib, hashlib, os
from scipy.stats import kendalltau
import bt

OPS = ['drop', 'relabel', 'insert']


def seed_seq(board_id, purpose, rep=0):
    return np.random.SeedSequence([zlib.crc32(board_id.encode()), zlib.crc32(purpose.encode()), rep])


def code_rev():
    h = hashlib.sha256()
    here = os.path.dirname(os.path.abspath(__file__))
    for f in ['bt.py', 'analysis.py', 'data.py', 'leaderboards.py', 'run_board.py']:
        p = os.path.join(here, f)
        if os.path.exists(p):
            h.update(open(p, 'rb').read())
    return h.hexdigest()[:12]


def board_hash(board):
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(board.C).tobytes()); h.update(np.ascontiguousarray(board.A).tobytes()); h.update(np.ascontiguousarray(board.B).tobytes())
    return h.hexdigest()[:16]


def target_pairs(M, R=10, top_js=(3, 4, 5)):
    """positional targets (1-indexed ranks): adjacent (r, r+1) for r<=R, plus (1, j) for j in top_js. Returns list (event, r1, r2)."""
    pairs = [(f'adj{r}', r, r + 1) for r in range(1, min(R, M - 1) + 1)]
    pairs += [(f'top1v{j}', 1, j) for j in top_js if j <= M]
    return pairs


def analyze_board(board, lam=1e-3, w=None, R=10, ops=OPS, pair_only_too=True, order=None):
    """Certified minimal modification counts at positional targets. Returns DataFrame (one row per event x op)."""
    w = bt.fit(board, lam=lam) if w is None else w
    o = bt.ranking(w, board.M) if order is None else order
    Hinv = np.linalg.inv(bt.hessian(board, w, lam=lam))
    n = board.n
    rows = []
    for ev, r1, r2 in target_pairs(board.M, R):
        i, j = int(o[r1 - 1]), int(o[r2 - 1])
        gap = w[i] - w[j]
        se = bt.se_gap(Hinv, i, j)
        for op in ops:
            res = bt.attack_pair(board, i, j, op, lam=lam, w0=w)
            kp = bt.attack_pair(board, i, j, op, lam=lam, w0=w, pair_only=True)['k_ub'] if pair_only_too else np.inf
            k_ub = min(res['k_ub'], kp)
            rows.append(dict(event=ev, op=op, r1=r1, r2=r2, i=i, j=j, gap=gap, se_hess=se, z_hess=gap / se, p_ij=float(bt.sigmoid(gap)),
                             k_unc=res['k_ub'], k_static=res['k_static'], k_adaptive=res['k_adaptive'], k_pair=kp, k_ub=k_ub,
                             eps=k_ub / n, n=n, direct_frac=res['direct_frac'], pred_lin=res['pred_lin']))
    return pd.DataFrame(rows)


def random_modify(board, op, k, rng, C=None):
    """Random k modifications (honest-noise analogue): drop k random comparisons / relabel k random comparisons to a random other outcome."""
    C = board.C if C is None else C
    flat = C.ravel().astype(np.int64)
    k = int(min(k, flat.sum()))
    take = rng.multivariate_hypergeometric(flat, k)
    C2 = C.copy()
    if op == 'drop':
        return C2 - take.reshape(C.shape)
    # relabel: each chosen comparison goes to a uniformly random *other* outcome
    tk = take.reshape(C.shape).astype(np.int64)
    C2 = C2 - tk
    for y in range(3):
        for t in np.nonzero(tk[:, y])[0]:
            others = [yy for yy in range(3) if yy != y]
            s = rng.multinomial(tk[t, y], [0.5, 0.5])
            C2[t, others[0]] += s[0]; C2[t, others[1]] += s[1]
    return C2


def random_baseline(board, orig, lam, rng, R=100, mults=(1, 10)):
    """For each (event, op in drop/relabel): fraction of R random modifications of size mult*k_ub that produce the event."""
    w = bt.fit(board, lam=lam)
    out = []
    for _, r in orig.iterrows():
        if r.op not in ('drop', 'relabel') or not np.isfinite(r.k_ub):
            continue
        for m in mults:
            k = int(r.k_ub * m)
            if k >= board.n:
                out.append(dict(event=r.event, op=r.op, mult=m, k=k, hit_frac=np.nan)); continue
            hits = 0
            for _ in range(R):
                C2 = random_modify(board, r.op, k, rng)
                ww = bt.fit(board, C2, lam=lam, x0=w)
                hits += int(ww[int(r.i)] - ww[int(r.j)] < -1e-9)
            out.append(dict(event=r.event, op=r.op, mult=m, k=k, hit_frac=hits / R))
    return pd.DataFrame(out)


def resample_counts(board, rng, cluster=True):
    if board.clusters is not None and cluster:
        K = board.clusters.shape[0]
        wts = np.bincount(rng.integers(0, K, K), minlength=K)
        return np.einsum('k,kts->ts', wts.astype(float), board.clusters)
    flat = board.C.ravel()
    return rng.multinomial(int(round(flat.sum())), flat / flat.sum()).reshape(board.C.shape).astype(float)


def bootstrap(board, lam, B, board_id, R=10, cluster=True, ops=OPS):
    """Bootstrap the data; returns (attack rows per rep [positional events], swap table for original-ranking adjacent pairs, rank-corr)."""
    w0 = bt.fit(board, lam=lam)
    o0 = bt.ranking(w0, board.M)
    Hinv0 = np.linalg.inv(bt.hessian(board, w0, lam=lam))
    attack_rows, swap_rows, tau_rows, theta = [], [], [], []
    for b in range(B):
        rng = np.random.default_rng(seed_seq(board_id, 'boot', b))
        C = resample_counts(board, rng, cluster)
        bb = bt.Board(board.names, board.A, board.B, board.H, C, use_gamma=board.use_gamma)
        w = bt.fit(bb, lam=lam, x0=w0)
        theta.append(w[:board.M])
        ob = bt.ranking(w, board.M)
        # fixed-name order of the original top-(R+1)
        for r in range(1, min(R, board.M - 1) + 1):
            i, j = o0[r - 1], o0[r]
            swap_rows.append(dict(rep=b, r=r, swapped=int(w[i] < w[j]), gap=w[i] - w[j]))
        top = o0[:min(R + 1, board.M)]
        tau_rows.append(dict(rep=b, tau_all=kendalltau(w0[:board.M], w[:board.M])[0], tau_top=kendalltau(w0[top], w[top])[0],
                             top1_same=int(ob[0] == o0[0])))
        df = analyze_board(bb, lam=lam, w=w, R=R, ops=ops, order=ob)
        df['rep'] = b
        attack_rows.append(df)
    return pd.concat(attack_rows, ignore_index=True), pd.DataFrame(swap_rows), pd.DataFrame(tau_rows), np.array(theta)


def split_half(board, lam, board_id, S=200):
    """Split-half reliability: random halves (without replacement), Kendall tau of the two fitted rankings; top-1 agreement."""
    flat = board.C.ravel().astype(np.int64)
    n = int(flat.sum())
    rows = []
    for s in range(S):
        rng = np.random.default_rng(seed_seq(board_id, 'split', s))
        h1 = rng.multivariate_hypergeometric(flat, n // 2)
        h2 = flat - h1
        w1 = bt.fit(board, h1.reshape(board.C.shape).astype(float), lam=lam)
        w2 = bt.fit(board, h2.reshape(board.C.shape).astype(float), lam=lam)
        t1 = np.argsort(-w1[:board.M])[:10]; t2 = np.argsort(-w2[:board.M])[:10]
        rows.append(dict(rep=s, tau=kendalltau(w1[:board.M], w2[:board.M])[0], top1_same=int(t1[0] == t2[0]),
                         top10_overlap=len(set(t1) & set(t2)) / min(10, board.M)))
    return pd.DataFrame(rows)
