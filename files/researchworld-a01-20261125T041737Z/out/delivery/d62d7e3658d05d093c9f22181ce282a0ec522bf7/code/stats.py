import numpy as np
from cfp import borda_scores

def density_stat(S, t, sigma=None):
    """Prespecified diagnostic of the Brief: pi_t = mean_j (score of the m_t-th rival above t on j - S_tj), m_t from the
    Borda pass lower bound L_lb = max(gap_lead - n, gap_lead/2), m_t = max(1, ceil(L_lb / n)); g_t = best rival mean - mean_t.
    Returns dict (points and z versions). If fewer than m_t rivals are above t on a task, the best rival's score is used."""
    M, n = S.shape
    sigma = S.std(0) if sigma is None else sigma
    B = borda_scores(S); rv = np.delete(np.arange(M), t)
    gap = max(0.0, B[rv].max() - B[t])
    Llb = max(gap - n, gap / 2)
    m = max(1, int(np.ceil(Llb / n - 1e-12)))
    ref = np.empty(n)
    for j in range(n):
        up = np.sort(S[rv, j][S[rv, j] > S[t, j]])
        ref[j] = (up[min(m, len(up)) - 1] if len(up) else S[t, j]) - S[t, j]
    mean = S.mean(1)
    g = max(0.0, mean[rv].max() - mean[t])
    zs = S / sigma; zm = zs.mean(1); gz = max(0.0, zm[rv].max() - zm[t])
    return dict(gap_lead=gap, L_lb=Llb, m_t=m, pi_pts=float(ref.mean()), g_pts=float(g),
                pi_z=float((ref / sigma).mean()), g_z=float(gz))


def borda_relaxed_lb(S, t, c=None, h=None):
    """Post-hoc diagnostic (not in the Brief): relaxation of the Borda ILP that keeps only the pass-count bound.
    min cost of any plan with total pass-credit >= L_lb = max(gap_lead - n, gap_lead/2) (nesting kept, rival constraints dropped).
    Every feasible Borda plan has credit >= L_lb, so this is a valid lower bound on the exact CFP_Borda."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix
    M, n = S.shape
    c = np.ones(n) if c is None else c; h = 100 - S[t] if h is None else h
    B = borda_scores(S); rv = np.delete(np.arange(M), t)
    gap = max(0.0, B[rv].max() - B[t]); Llb = max(gap - n, gap / 2)
    if Llb <= 0: return 0.0
    cols = []
    for j in range(n):
        above = np.where((S[:, j] >= S[t, j]) & (np.arange(M) != t) & (S[:, j] - S[t, j] <= h[j] + 1e-12))[0]
        above = above[np.argsort(S[above, j], kind="stable")]
        prev = S[t, j]
        for l, r in enumerate(above, 1):
            cols.append((j, l, c[j] * (S[r, j] - prev), 0.5 if S[r, j] == S[t, j] else 1.0)); prev = S[r, j]
    nv = len(cols)
    if nv == 0 or sum(x[3] for x in cols) < Llb - 1e-9: return float("inf")
    ob = np.array([x[2] for x in cols]); g = np.array([x[3] for x in cols])
    idx = {(x[0], x[1]): v for v, x in enumerate(cols)}
    er, ec, ev, lo, hi = [], [], [], [], []; nr = 0
    for (j, l), v in idx.items():
        if l > 1: er += [nr, nr]; ec += [v, idx[(j, l - 1)]]; ev += [1.0, -1.0]; lo.append(-np.inf); hi.append(0.0); nr += 1
    er += [nr] * nv; ec += list(range(nv)); ev += list(g); lo.append(Llb); hi.append(np.inf); nr += 1
    A = coo_matrix((ev, (er, ec)), shape=(nr, nv)).tocsr()
    res = milp(ob, constraints=LinearConstraint(A, lo, hi), integrality=np.ones(nv), bounds=Bounds(0, 1))
    return float(res.fun) if res.x is not None else float("inf")
