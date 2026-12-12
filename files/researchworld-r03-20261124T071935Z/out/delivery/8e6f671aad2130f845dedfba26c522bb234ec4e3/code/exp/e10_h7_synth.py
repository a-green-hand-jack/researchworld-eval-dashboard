"""E10: synthetic family-shift world for H7 (request idea #9 and amendment 1-4; spec idea-repo idea/method_and_theory.md section 4, H7 (ii), (iii)).
usage: python3 -I exp/e10_h7_synth.py CELLSET REPS OUT [SEED] [REP0]    -> OUT/e10_<CELLSET>_s<SEED>_r<REP0>.parquet
World (N = 48 benchmarks, unit variance, spectra of exp/e1_d3.py, kind 'power' = the E1 spectrum, 'power_t4' = Student-t(4) latents/noise, 'pow0.8r24' = 24 factors with the rank grid capped at 12):
family f has loadings L_f = L + s * D_f, D_f[j, :] iid N(0,1) times ||L[j, :]|| (s = relative loading perturbation; rows clipped to norm^2 <= 0.97, psi_f = 1 - ||L_f[j]||^2) and latent mean
m_f ~ N(0, s^2 I_r).  F history families of M/F models (balanced) or, 'unbalanced', F = 8 with one family holding 60% of the history; G = 3 further, fresh, held-out families per rep
(each a unit, with n_g = max(M/F, 8) models for the unit's own noisy measured MSE and 2000 fresh models for the ORACLE curve).  Fit: FA with the rank chosen by held-out likelihood on the history
(ranks 0..12), S(k) = greedy A_comp of the fit, k in KS (extended to 40).  Per unit and k: oracle MSE of the fit on the complement of S(k) over 2000 fresh models of the held-out family; the
unit's own measured MSE; naive and d3 forecasts (a=5.3 b=3.2 e=-1.7 fixed); fit's floor_hat and the held-out family's true floor (psi_g / sd^2).
Inner folds (H6): K = min(F, 10) leave-family-group-out folds of the history, fitted at the outer rank, M = inner size; rho_j(k) = sqrt(measured MSE / d3 MSE) on the inner test models.  Stored: rho_hat
(mean over (j, k): the H6 mean statistic), pooled 0.1/0.9 quantiles, per-k mean and per-k conformal quantiles (level ceil((n+1)q)/n, 'higher'), the number of inner folds.
Cells: grid125 (M=125, F=8, s x h full), fsweep (M in 60,125; F in 3,4,8,16 and 8-unbalanced; s in 0,.25,.5; h=.6), msweep (F=8, M in 30,60,500; s in 0,.25,.5; h=.6),
literal (the spec's literal scaling, E10_LITERAL=1: M=125, F=8, h=.6, s in .1,.25,.5), cal_<A1|A2|HELMMMLU|HELMLITE|OLMB40|OLMB6> (s calibration worlds at the real matrix' N, M, F, rank, h; s step .05), axes (power_t4 and pow0.8r24 at M=125, F=8, h=.6, s in 0,.1,.25,.5), cal_<name> (calibration to the real matrices, see CAL below)."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import fa as FA, bselect as SEL, theory as TH
from e1_d3 import truth as truth0, sample


def truth(kind, h, N, rng):
    """'pw<r>': the E1 power spectrum (exponent 1.5) truncated to r factors (calibration worlds); other kinds as exp/e1_d3.py"""
    if kind.startswith('pw'):
        r = int(kind[2:]); s2 = np.arange(1, r + 1) ** -1.5; s2 /= s2.sum()
        Q, _ = np.linalg.qr(rng.standard_normal((N, r))); L = np.sqrt(N * h * s2)[None, :] * Q; nrm = (L ** 2).sum(1)
        L = L * np.sqrt(np.minimum(nrm, 0.97) / nrm)[:, None]; return L, 1 - (L ** 2).sum(1)
    return truth0(kind, h, N, rng)
A, B, EE = 5.3, 3.2, -1.7
KS = [1, 2, 3, 5, 8, 12, 20, 30, 40]; RANKS = [0, 1, 2, 3, 4, 6, 8, 12]
N, G, NTEST, KIN = int(os.environ.get('E10_N', 48)), 3, 2000, 10
KS = [k for k in KS if k <= N - 3]; RANKS = [r for r in RANKS if r <= max(1, N // 2)]
LITERAL = os.environ.get('E10_LITERAL', '0') == '1'     # 1: entries N(0,1) * ||row|| as worded in the spec (perturbation norm s * sqrt(r) * ||row||)


def d3_of(pr, M, S):
    r = pr['Lam'].shape[1]
    naive = TH.bayes_error(pr['Lam'], pr['psi'], S) if r else float(pr['psi'][np.setdiff1d(np.arange(len(pr['psi'])), S)].mean())
    qk = float(r - np.trace(FA.gain_matrix(pr['Lam'], pr['psi'], S)[1])) if r else 0.0
    return naive, qk, naive * np.exp((A + B * qk) / (M - EE))


def fit_std(X, r, seed):
    mu, sd = X.mean(0), X.std(0, ddof=1); Z = (X - mu) / sd
    return FA.fit_fa(Z, np.ones(Z.shape, bool), r, seed=seed), (mu, sd)


def curve(pr, ms, Xte, M, ks=KS):
    """measured MSE on the complement of S (A_comp order of pr) of Xte (raw units), naive, qk, d3, floor_hat"""
    mu, sd = ms; Z = (Xte - mu) / sd
    order = SEL.greedy_design(pr, range(N), max(ks), 'A_comp') if pr['Lam'].shape[1] else np.arange(max(ks)); out = {}
    for k in ks:
        S = order[:k]; T = np.setdiff1d(np.arange(N), S)
        pred = FA.predict_fa(pr, S, Z[:, S]); meas = float(((pred[:, T] - Z[:, T]) ** 2).mean())
        nv, qk, d3 = d3_of(pr, M, S); out[k] = dict(measured=meas, naive=nv, qk=qk, d3=d3, floor_hat=float(pr['psi'][T].mean()), mean_pred=float((Z[:, T] ** 2).mean()), T=T)
    return out


def family(L0, s, rng, r):
    """loadings and latent mean of one family"""
    rown = np.linalg.norm(L0, axis=1, keepdims=True)
    if not LITERAL: rown = rown / np.sqrt(L0.shape[1])       # entries N(0,1) * ||row|| / sqrt(r): the perturbation has relative size s in expectation (s is 'the relative loading perturbation')
    Lf = L0 + s * rng.standard_normal(L0.shape) * rown
    nrm = (Lf ** 2).sum(1); Lf = Lf * np.sqrt(np.minimum(nrm, 0.97) / nrm)[:, None]
    return Lf, 1 - (Lf ** 2).sum(1), s * rng.standard_normal(r)


def draw(Lf, pf, mf, n, rng, heavy):
    z = (lambda *sh: rng.standard_t(4, sh) / np.sqrt(2.0)) if heavy else (lambda *sh: rng.standard_normal(sh))
    return (z(n, Lf.shape[1]) + mf) @ Lf.T + np.sqrt(pf) * z(n, N)


def run_world(kind, h, M, Fn, s, bal, rep, seed):
    rng = np.random.default_rng([seed, rep, M, Fn, int(h * 100), int(s * 100), int(bal), sum(map(ord, kind))])
    L0, _ = truth(kind, h, N, rng); r0 = L0.shape[1]; heavy = kind.endswith('_t4')
    sizes = np.full(Fn, M // Fn) if bal else np.array([int(0.6 * M)] + [int(0.4 * M) // (Fn - 1)] * (Fn - 1))
    fams = [family(L0, s, rng, r0) for _ in range(Fn)]
    X = np.vstack([draw(*fams[f], int(sizes[f]), rng, heavy) for f in range(Fn)]); fam = np.repeat(np.arange(Fn), sizes); Mh = len(X)
    mu, sd = X.mean(0), X.std(0, ddof=1); Z = (X - mu) / sd
    r, _ = FA.cv_select_rank(Z, np.ones(Z.shape, bool), RANKS, seed=rep)
    pr = FA.fit_fa(Z, np.ones(Z.shape, bool), r, seed=rep)
    K = min(Fn, KIN); rr = np.random.default_rng([seed, rep, 606]); uf = rr.permutation(Fn); fio = {f: i % K for i, f in enumerate(uf)}; fi_in = np.array([fio[f] for f in fam])
    rho = {k: [] for k in KS}
    for j in range(K):
        tr, te = np.where(fi_in != j)[0], np.where(fi_in == j)[0]
        if len(te) == 0: continue
        p2, ms2 = fit_std(X[tr], r, seed=rep * 100 + j); c2 = curve(p2, ms2, X[te], len(tr))
        for k in KS: rho[k].append(np.sqrt(c2[k]['measured'] / c2[k]['d3']))
    allr = np.concatenate([rho[k] for k in KS]); n_in = len(rho[KS[0]])
    cq = {q: {k: float(np.quantile(rho[k], min(1.0, np.ceil((len(rho[k]) + 1) * q) / len(rho[k])), method='higher')) for k in KS} for q in (0.1, 0.9)}
    order = SEL.greedy_design(pr, range(N), max(KS), 'A_comp') if r else np.arange(max(KS))
    rows = []
    for g in range(G):
        Lg, pg, mg = family(L0, s, rng, r0)
        Xo = draw(Lg, pg, mg, NTEST, rng, heavy); Xn = draw(Lg, pg, mg, max(M // Fn, 8), rng, heavy)
        co, cn = curve(pr, (mu, sd), Xo, Mh), curve(pr, (mu, sd), Xn, Mh)
        for k in KS:
            T = co[k]['T']
            rows.append(dict(kind=kind, h=h, M=Mh, F=Fn, s=s, bal=bal, rep=rep, unit=g, k=k, r_true=r0, r_fit=r, n_inner=n_in, qk=co[k]['qk'], oracle=co[k]['measured'], measured=cn[k]['measured'],
                             naive=co[k]['naive'], d3=co[k]['d3'], mean_pred=co[k]['mean_pred'], literal=LITERAL, floor_hat=co[k]['floor_hat'], floor_mse=float((pg[T] / sd[T] ** 2).mean()),
                             rho_mean=float(allr.mean()), rho_q10=float(np.quantile(allr, 0.1)), rho_q90=float(np.quantile(allr, 0.9)), rho_k_mean=float(np.mean(rho[k])),
                             rho_k_c10=cq[0.1][k], rho_k_c90=cq[0.9][k]))
    return rows


# real matrix -> (history size of the fit M, number of history families F, rank r, h = 1 - mean psi); N is passed as E10_N: A1 202, A2 30, HELMMMLU 57, HELMLITE 10, OLMB40 40, OLMB6 6
CAL = {'A1': (72, 24, 3, 0.75), 'A2': (90, 30, 4, 0.84), 'HELMMMLU': (56, 14, 2, 0.87), 'HELMLITE': (64, 15, 2, 0.78), 'OLMB40': (1080, 30, 6, 0.78), 'OLMB6': (1080, 30, 3, 0.79)}


def cells(name):
    c = []
    if name == 'grid125':
        c = [('power', h, 125, 8, s, 1) for h in (0.3, 0.6, 0.85) for s in (0.0, 0.1, 0.25, 0.5)]
    elif name == 'fsweep':
        c = [('power', 0.6, M, F, s, b) for M in (60, 125) for s in (0.0, 0.25, 0.5) for F, b in ((3, 1), (4, 1), (8, 1), (16, 1), (8, 0)) if not (M == 125 and F == 8 and b == 1)]
    elif name == 'msweep':
        c = [('power', 0.6, M, 8, s, 1) for M in (30, 60, 500) for s in (0.0, 0.25, 0.5)]
    elif name == 'axes':
        c = [(k, 0.6, 125, 8, s, 1) for k in ('power_t4', 'pow0.8r24') for s in (0.0, 0.1, 0.25, 0.5)]
    elif name.startswith('cal_'):                                # calibration of s to the real matrices: F, M, r, h of the real matrix (E10_N = its N), s in 0..0.5 step 0.05
        M, Fn, r, h = CAL[name[4:]]
        c = [('pw%d' % r, h, M, Fn, round(s, 2), 1) for s in np.arange(0, 0.51, 0.05)]
    elif name == 'literal':
        c = [('power', 0.6, 125, 8, s, 1) for s in (0.1, 0.25, 0.5)]
    elif name.startswith('part'):                               # part<i>of<n> of the union, for parallel jobs
        i, n = [int(x) for x in name[4:].split('of')]
        allc = [x for nm in ('grid125', 'fsweep', 'msweep', 'axes') for x in cells(nm)]
        c = allc[i::n]
    return c


if __name__ == '__main__':
    name, reps, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 7171; rep0 = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    os.makedirs(outdir, exist_ok=True); rows = []; t0 = time.time()
    for kind, h, M, Fn, s, bal in cells(name):
        for rep in range(rep0, rep0 + reps): rows += run_world(kind, h, M, Fn, s, bal, rep, seed)
        print(name, kind, h, M, Fn, s, bal, round(time.time() - t0), flush=True)
    pd.DataFrame(rows).to_parquet(f"{outdir}/e10_{name}_s{seed}_r{rep0}.parquet"); print('done', round(time.time() - t0))
