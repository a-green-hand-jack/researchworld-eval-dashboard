"""Coverage of the true k_q by the history-only procedure of src/kcv.py (experiment-repo#7, F2).
usage: python -m src.kcv_sim OUT_DIR [--reps R] [--shard i/n]
Simulated history M x N (30% MCAR), rows in families; latent u_i = sqrt(tau) a_f + sqrt(1-tau) b_i (tau = family share of latent variance, 0 = iid).
True curve: the predictor fitted on the whole history at the rank the procedure chose for each k, evaluated on fresh rows from NEW families (complete rows,
one random S per row, targets all other columns), std errors ~ 1% of the curve; true E(0) = mean squared history-standardised z of the same rows.
True k_q = first grid k at which the (isotonic) true curve is <= (1-q) E(0). One output line per (config, tau, rep, q) with the estimate, its interval and the true value."""
import os, sys, json, argparse
import numpy as np
from . import fa, kcv

KS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32]   # rows keep ~42 of 60 columns, so k <= 32 is evaluable
CFG = [('clean', 2, 0.3), ('clean', 4, 0.2), ('clean', 8, 0.2), ('tail', 8, 0.5), ('tail', 16, 0.2), ('tail', 16, 0.05)]
N, M, N_FRESH = 60, 200, 1500


def spectrum(kind, r, s2):
    if kind == 'clean': return np.full(r, (1 - s2) / r)
    g = 0.5 ** np.arange(r); return g / g.sum() * (1 - s2)


def run_one(kind, r, s2, tau, rep, B):
    rng = np.random.default_rng(1000 * rep + 10 * r + int(100 * tau) + (7 if kind == 'tail' else 0))
    g = spectrum(kind, r, s2); W = rng.standard_normal((N, r)) * np.sqrt(g); psi = np.full(N, s2)
    a_col = rng.uniform(30, 70, N); c_col = rng.uniform(5, 15, N)
    nfam = 24; fam = rng.integers(0, nfam, M)
    A = rng.standard_normal((nfam, r)); U = np.sqrt(tau) * A[fam] + np.sqrt(1 - tau) * rng.standard_normal((M, r))
    Xh = a_col + c_col * (U @ W.T + np.sqrt(psi) * rng.standard_normal((M, N)))
    Xh[rng.random((M, N)) < 0.3] = np.nan
    ok = (~np.isnan(Xh)).sum(1) >= 12; Xh, fam = Xh[ok], fam[ok]
    recs = kcv.inner_curve(Xh, fam, KS, seed=rep)
    R, rank_k = kcv.curve_rows(recs)
    curve, kq, E0 = kcv.curve_and_kq(R, KS, kcv.QS, B=B, seed=rep)
    # truth
    Z, mask, mu, sd = fa.standardise(Xh)
    Uf = rng.standard_normal((N_FRESH, r))                      # fresh families: no shared component, iid rows of the marginal law
    Xf = a_col + c_col * (Uf @ W.T + np.sqrt(psi) * rng.standard_normal((N_FRESH, N)))
    Zf = (Xf - mu) / sd
    E0t = float((Zf ** 2).mean())
    et = []
    for k in KS:
        Wf, pf = fa.fit_fa(Z, mask, min(rank_k[k], N - 2), n_iter=80)
        e = 0.0
        for i in range(N_FRESH):
            S = rng.choice(N, k, replace=False); T = np.setdiff1d(np.arange(N), S)
            e += ((fa.predict_fa(Wf, pf, S, T, Zf[i, S][None])[0][0] - Zf[i, T]) ** 2).mean()
        et.append(e / N_FRESH)
    kt = kcv.kq_of(KS, np.array(et), E0t, kcv.QS)
    out = []
    for a, q in enumerate(kcv.QS):
        row = kq.iloc[a]
        out.append(dict(kind=kind, r=r, s2=s2, tau=tau, rep=rep, q=q, k_hat=row.k, lo=row.lo, hi=row.hi, frac_nr=row.frac_not_reached, k_true=kt[a], E0_hat=E0, E0_true=E0t,
                        err_hat=curve.err.tolist(), err_true=et))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--reps', type=int, default=25); ap.add_argument('--shard', default='0/1'); ap.add_argument('--B', type=int, default=300)
    ap.add_argument('--taus', default='0,0.5'); a = ap.parse_args()
    si, sn = map(int, a.shard.split('/')); os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f'kcv_sim_{si}of{sn}.jsonl')
    done = set()
    if os.path.exists(path):
        for l in open(path): d = json.loads(l); done.add((d['kind'], d['r'], d['s2'], d['tau'], d['rep']))
    units = [(c, float(t), rep) for c in CFG for t in a.taus.split(',') for rep in range(a.reps)]
    for u, ((kind, r, s2), tau, rep) in enumerate(units):
        if u % sn != si or (kind, r, s2, tau, rep) in done: continue
        rows = run_one(kind, r, s2, tau, rep, a.B)
        with open(path, 'a') as f:
            for row in rows: f.write(json.dumps(row) + '\n')
        print('done', kind, r, s2, tau, rep, flush=True)


if __name__ == '__main__':
    main()
