"""Synthetic verification: T1 (exact MSE formula for known B,D) and scaling grid for T4/T5 (needed k vs rank, coherence, noise, spectrum, history size).
usage: run_synth.py t1 | grid SHARD NSHARDS ; outputs results/synth_*.csv"""
import sys, os, itertools, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lib import *
from exp import seed_of
OUT = os.path.join(os.path.dirname(__file__), '..', 'results'); os.makedirs(OUT, exist_ok=True)

def make(rng, p, r, coh, nu, gamma):
    a = np.exp(coh * rng.normal(size=p))                                   # row scales: coh=0 incoherent, coh>0 spiky leverage
    s = (np.arange(1, r + 1) ** -gamma)
    B = (rng.normal(size=(p, r)) * s) * a[:, None]
    D = nu * (B ** 2).sum(1) + 1e-3
    return B, D

def mu_coherence(B):
    U, _, _ = np.linalg.svd(B, full_matrices=False); return float(B.shape[0] / B.shape[1] * (U ** 2).sum(1).max())

def t1():
    rows = []
    for seed in range(5):
        rng = np.random.default_rng(seed_of('t1', seed)); p, r = 40, 4
        B, D = make(rng, p, r, 0.7, 0.5, 0.5); Sig = B @ B.T + np.diag(D)
        T = list(range(30, 40)); C = list(range(30))
        for name in ['random', 'greedyA']:
            for k in [1, 2, 4, 8, 16]:
                S = list(rng.choice(C, k, replace=False)) if name == 'random' else greedy_select(Sig, C, T, k, 'A')
                BS, DS = B[S], D[S]
                M = np.linalg.inv(np.eye(r) + BS.T @ (BS / DS[:, None]))
                pred = D[T] + np.einsum('tr,rs,ts->t', B[T], M, B[T])
                n = 200000; F = rng.normal(size=(n, r)); Y = F @ B.T + rng.normal(size=(n, p)) * np.sqrt(D)
                P = gauss_cond(Sig, np.zeros(p), Y[:, S], S, T)
                emp = ((P - Y[:, T]) ** 2).mean(0)
                # also posterior variance from gauss_cond
                _, V = gauss_cond(Sig, np.zeros(p), Y[:5, S], S, T, True)
                rows.append(dict(seed=seed, selector=name, k=k, max_rel_dev_formula=float(np.max(np.abs(emp - pred) / pred)), max_rel_dev_postvar=float(np.max(np.abs(V - pred) / pred)),
                                 mean_pred=float(pred.mean()), mean_emp=float(emp.mean()), mc_se=float(np.max(emp / np.sqrt(n / 2)) )))
    df = pd.DataFrame(rows); df.to_csv(f'{OUT}/synth_t1.csv', index=False)
    print(df.groupby('selector')[['max_rel_dev_formula', 'max_rel_dev_postvar']].max())

KS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32]
def grid_cell(r, coh, nu, gamma, M, rep, p=60, ntest=1500):
    rng = np.random.default_rng(seed_of('grid', r, coh, nu, gamma, M, rep))
    B, D = make(rng, p, r, coh, nu, gamma); Sig = B @ B.T + np.diag(D); var = np.diag(Sig)
    T = list(rng.choice(p, 12, replace=False)); C = [j for j in range(p) if j not in T]
    floor = float(np.mean(D[T] / var[T]))
    Ytest = rng.normal(size=(ntest, r)) @ B.T + rng.normal(size=(ntest, p)) * np.sqrt(D)
    if M is None:
        Sig_h = Sig; mu_h = np.zeros(p); fa = None
    else:
        Y = rng.normal(size=(M, r)) @ B.T + rng.normal(size=(M, p)) * np.sqrt(D)
        mu_h = Y.mean(0); sdh = Y.std(0); fa = FA(r, iters=200).fit((Y - mu_h) / sdh); Sig_h = fa.cov() * np.outer(sdh, sdh)
    out = []
    emp_ridge = None
    for k in KS:
        for sel in ['greedyA', 'random', 'qr']:
            reps = 1 if sel != 'random' else 5
            es = []; er = []
            for d in range(reps):
                if sel == 'greedyA': S = greedy_select(Sig_h, C, T, k, 'A', W=np.diag(1.0 / np.diag(Sig_h)[T]))   # W matches the variance-normalised metric
                elif sel == 'qr' and M is not None: S = select_qr((Y - mu_h) / sdh, C, k)
                elif sel == 'qr': S = select_qr(rng.normal(size=(2000, r)) @ B.T + rng.normal(size=(2000, p)) * np.sqrt(D), C, k)
                else: S = list(rng.choice(C, k, replace=False))
                P = gauss_cond(Sig_h, mu_h, Ytest[:, S], S, T)                     # reduced-rank (factor) plug-in
                es.append(np.mean(((P - Ytest[:, T]) ** 2).mean(0) / var[T]))
                if M is not None:                                                 # unstructured OLS-ridge from the same history
                    Pr = pred_ridge((Y - mu_h) / sdh, S, T, (Ytest[:, S] - mu_h[S]) / sdh[S]) * sdh[T] + mu_h[T]
                    er.append(np.mean(((Pr - Ytest[:, T]) ** 2).mean(0) / var[T]))
                # known-parameter oracle MSE for this S
                BS, DS = B[S], D[S]; Mi = np.linalg.inv(np.eye(r) + BS.T @ (BS / DS[:, None]))
                orc = np.mean((D[T] + np.einsum('tr,rs,ts->t', B[T], Mi, B[T])) / var[T])
            out.append(dict(r=r, coh=coh, nu=nu, gamma=gamma, M=M if M else -1, rep=rep, k=k, selector=sel, mse=float(np.mean(es)), mse_ridge=float(np.mean(er)) if er else np.nan, mse_oracle_params=float(orc), floor=floor, mu_coh=mu_coherence(B)))
    return out

def grid(shard, nsh):
    cells = list(itertools.product([2, 4, 8], [0.0, 1.0], [0.1, 0.5, 1.0], [0.0, 1.0], [40, 100, 300, 1000, None], range(10)))
    rows = []; t0 = time.time()
    for i, c in enumerate(cells):
        if i % nsh != shard: continue
        rows += grid_cell(*c)
    df = pd.DataFrame(rows); df.to_csv(f'{OUT}/synth_grid_{shard}.csv', index=False); print('done', len(df), time.time() - t0)

def t5_cell(r, M, rep, p=60, ntest=2000, coh=0.0, nu=0.5, gamma=0.0):
    """T5 (finite-history cost): factor plug-in (FA rank r on the M history rows), ridge-LOO and unregularised OLS (min-norm least squares with intercept), random and greedyA sets.
    Reference for OLS: oracle (known-parameter) MSE of the same S x (1 + k/(M-k-2)), valid for k < M-3 (single-output Gaussian-design formula applied target-wise; the model is exactly linear-Gaussian)."""
    rng = np.random.default_rng(seed_of('t5', r, M, rep)); B, D = make(rng, p, r, coh, nu, gamma); Sig = B @ B.T + np.diag(D); var = np.diag(Sig)
    T = list(rng.choice(p, 12, replace=False)); C = [j for j in range(p) if j not in T]; floor = float(np.mean(D[T] / var[T]))
    Ytest = rng.normal(size=(ntest, r)) @ B.T + rng.normal(size=(ntest, p)) * np.sqrt(D); Y = rng.normal(size=(M, r)) @ B.T + rng.normal(size=(M, p)) * np.sqrt(D)
    mu_h = Y.mean(0); sdh = Y.std(0); fa = FA(r, iters=200).fit((Y - mu_h) / sdh); Sig_h = fa.cov() * np.outer(sdh, sdh); out = []
    for k in KS:
        for sel in ['greedyA', 'random']:
            es = {'factor': [], 'ridge': [], 'ols': []}
            for d in range(1 if sel == 'greedyA' else 5):
                S = greedy_select(Sig_h, C, T, k, 'A', W=np.diag(1.0 / np.diag(Sig_h)[T])) if sel == 'greedyA' else list(rng.choice(C, k, replace=False))
                m = lambda P: float(np.mean(((P - Ytest[:, T]) ** 2).mean(0) / var[T]))
                es['factor'].append(m(gauss_cond(Sig_h, mu_h, Ytest[:, S], S, T)))
                pr = pred_ridge((Y - mu_h) / sdh, S, T, (Ytest[:, S] - mu_h[S]) / sdh[S]); es['ridge'].append(np.nan if pr is None else m(pr * sdh[T] + mu_h[T]))  # None: fewer than k+5 history rows
                Xc = Y[:, S] - Y[:, S].mean(0); W_ = np.linalg.pinv(Xc) @ (Y[:, T] - Y[:, T].mean(0)); es['ols'].append(m((Ytest[:, S] - Y[:, S].mean(0)) @ W_ + Y[:, T].mean(0)))
                BS, DS = B[S], D[S]; Mi = np.linalg.inv(np.eye(r) + BS.T @ (BS / DS[:, None])); orc = float(np.mean((D[T] + np.einsum('tr,rs,ts->t', B[T], Mi, B[T])) / var[T]))
            out.append(dict(r=r, M=M, rep=rep, k=k, selector=sel, mse_factor=np.mean(es['factor']), mse_ridge=np.mean(es['ridge']), mse_ols=np.mean(es['ols']), mse_oracle=orc, floor=floor,
                            ols_theory=orc * (1 + k / (M - k - 2)) if k < M - 3 else np.nan))
    return out

def t5(r):
    rows = []
    for M, rep in itertools.product([10, 20, 40, 100, 300], range(20)): rows += t5_cell(r, M, rep)
    pd.DataFrame(rows).to_csv(f'{OUT}/synth_t5grid_{r}.csv', index=False); print('t5 done', r, len(rows))

if __name__ == '__main__':
    if sys.argv[1] == 't5': t5(int(sys.argv[2]))
    elif sys.argv[1] == 't1': t1()
    else: grid(int(sys.argv[2]), int(sys.argv[3]))
