"""E9 (post-hoc, request idea-review #8 item 2): synthetic FAMILY-SHIFT worlds for the stopping rules.
usage: python3 -I exp/e9_shift_synth.py KIND REPS OUT [SEED] [REP0]    -> OUT/e9_<KIND>_s<SEED>_r<REP0>.parquet
World: N=48 benchmarks, F=20 families of nf models each (nf = 4, 8, 32 -> history M = 16 nf = 64, 128, 512).  Family f has its own loading matrix
L_f = L + s * (||L||_F / ||G_f||_F) G_f,  G_f iid N(0,1) (N x r), rows clipped to norm^2 <= 0.97 and psi_f = 1 - ||l_j^f||^2 (unit variance kept);
s = 0 is the no-shift control, s in {0, 0.25, 0.5, 1.0}.  L = the E1 spectra of exp/e1_d3.py (kind: power, block, pow0.8, power_t4 [Student-t(4) draws]), mean latent
variance h in {0.6, 0.85}.  Protocol (dense, the 'family' protocol of E6/H6): 5 outer folds, each leaves out 4 families (the test models); history = the other 16
families; FA with the rank chosen by held-out likelihood on the history; S = greedy A_comp of the fit; measured pooled test MSE on the complement of S, naive and d3 forecasts
(a=5.3 b=3.2 e=-1.7 fixed).  H6 as in exp/h6_shift.py: 10 inner leave-family-group-out folds of the history (the outer rank, the inner A_comp order, M = inner size),
rho_j(k) = sqrt(measured/d3) on the inner test models; rho_hat = mean (declared for gaps) and 0.9-quantile (declared for stopping) over (j, k).  Conformal (E6-style, same
fold): 25% of the history models at random as calibration set, fit on the rest, calibration RMSE per k.  Rows: (cell, rep, fold, k)."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import fa as FA, bselect as SEL, theory as TH
from e1_d3 import truth, sample
A, B, EE = 5.3, 3.2, -1.7
KS = [1, 2, 3, 5, 8, 12, 20, 30]; RANKS = [0, 1, 2, 3, 4, 6, 8, 12]
N, F, NFOLD, NIN = 48, 20, 5, 10


def d3_of(pr, M, S):
    r = pr['Lam'].shape[1]
    naive = TH.bayes_error(pr['Lam'], pr['psi'], S) if r else float(pr['psi'][np.setdiff1d(np.arange(len(pr['psi'])), S)].mean())
    qk = float(r - np.trace(FA.gain_matrix(pr['Lam'], pr['psi'], S)[1])) if r else 0.0
    return naive, qk, naive * np.exp((A + B * qk) / (M - EE))


def curve(pr, Xtr_mu_sd, Xte, M, ks=KS):
    """measured pooled MSE on the complement of S, naive, q_k, d3 for the A_comp order of the fit pr (Xte unstandardised)."""
    mu, sd = Xtr_mu_sd; Z = (Xte - mu) / sd
    order = SEL.greedy_design(pr, range(N), max(ks), 'A_comp') if pr['Lam'].shape[1] else np.arange(max(ks))
    out = {}
    for k in ks:
        S = order[:k]; T = np.setdiff1d(np.arange(N), S)
        pred = FA.predict_fa(pr, S, Z[:, S]); meas = float(((pred[:, T] - Z[:, T]) ** 2).mean())
        nv, qk, d3 = d3_of(pr, M, S)
        out[k] = dict(measured=meas, naive=nv, qk=qk, d3=d3, mean_pred=float((Z[:, T] ** 2).mean()), floor_hat=float(pr['psi'][T].mean()), T=T)
    return out


def fit(X, r, seed):
    mu, sd = X.mean(0), X.std(0, ddof=1); Z = (X - mu) / sd
    return FA.fit_fa(Z, np.ones(Z.shape, bool), r, seed=seed), (mu, sd)


def run_world(kind, h, nf, s, rep, seed):
    rng = np.random.default_rng([seed, rep, nf, int(h * 100), int(s * 100), sum(map(ord, kind))])
    L0, _ = truth(kind, h, N, rng); heavy = kind.endswith('_t4')
    Ls, ps, Xs, fam = [], [], [], []
    for f in range(F):
        G = rng.standard_normal(L0.shape); Lf = L0 + s * np.linalg.norm(L0) / np.linalg.norm(G) * G
        nrm = (Lf ** 2).sum(1); Lf = Lf * np.sqrt(np.minimum(nrm, 0.97) / nrm)[:, None]; pf = 1 - (Lf ** 2).sum(1)
        Ls.append(Lf); ps.append(pf); Xs.append(sample(Lf, pf, nf, rng, heavy)); fam += [f] * nf
    X = np.vstack(Xs); fam = np.array(fam)
    perm = rng.permutation(F); fold_of = {f: i % NFOLD for i, f in enumerate(perm)}; fo = np.array([fold_of[f] for f in fam])
    rows = []
    for fold in range(NFOLD):
        te = np.where(fo == fold)[0]; hist = np.where(fo != fold)[0]; Mh = len(hist)
        Xh, Xt = X[hist], X[te]
        mu, sd = Xh.mean(0), Xh.std(0, ddof=1); Z = (Xh - mu) / sd
        r, _ = FA.cv_select_rank(Z, np.ones(Z.shape, bool), RANKS, seed=rep)
        pr = FA.fit_fa(Z, np.ones(Z.shape, bool), r, seed=rep)
        out = curve(pr, (mu, sd), Xt, Mh)
        te_f = np.unique(fam[te]); psi_te = np.mean([ps[f] for f in te_f], 0)     # true noise variance of the test families (raw units ~ standardised)
        # inner leave-family-group-out folds of the history
        hf = np.unique(fam[hist]); rr = np.random.default_rng([seed, rep, fold, 606]); uf = rr.permutation(hf)
        fio = {f: i % NIN for i, f in enumerate(uf)}; fi_in = np.array([fio[f] for f in fam[hist]])
        rho = {k: [] for k in KS}
        for j in range(NIN):
            tr_in, te_in = hist[fi_in != j], hist[fi_in == j]
            if len(te_in) == 0: continue
            p2, ms2 = fit(X[tr_in], r, seed=rep * 100 + fold)
            c2 = curve(p2, ms2, X[te_in], len(tr_in))
            for k in KS: rho[k].append(np.sqrt(c2[k]['measured'] / c2[k]['d3']))
        allr = np.concatenate([rho[k] for k in KS]); rho_mean, rho_q90 = float(allr.mean()), float(np.quantile(allr, 0.9))
        # same-fold split-conformal: random 25% of the history as calibration models
        hp = rr.permutation(hist); nc = max(len(hp) // 4, 8); cal, pt = hp[:nc], hp[nc:]
        p3, ms3 = fit(X[pt], r, seed=rep * 100 + fold); c3 = curve(p3, ms3, X[cal], len(pt))
        for k in KS:
            T = out[k]['T']
            rows.append(dict(kind=kind, h=h, nf=nf, M=Mh, s=s, rep=rep, fold=fold, k=k, r_fit=r, qk=out[k]['qk'], measured=out[k]['measured'], naive=out[k]['naive'], d3=out[k]['d3'],
                             mean_pred=out[k]['mean_pred'], floor_hat=out[k]['floor_hat'], floor_mse=float(psi_te[T].mean()), rho_mean=rho_mean, rho_q90=rho_q90, rho_k_mean=float(np.mean(rho[k])),
                             rho_k_q90=float(np.quantile(rho[k], 0.9)), cal_mse=c3[k]['measured'], cal_pred_d3=c3[k]['d3']))
    return rows


if __name__ == '__main__':
    kind, reps, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 9090; rep0 = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    os.makedirs(outdir, exist_ok=True); rows = []; t0 = time.time()
    for h in (0.6, 0.85):
        for s in (0.0, 0.25, 0.5, 1.0):
            for nf in (4, 8, 32):
                for rep in range(rep0, rep0 + reps):
                    rows += run_world(kind, h, nf, s, rep, seed)
                print(kind, h, s, nf, round(time.time() - t0), flush=True)
    pd.DataFrame(rows).to_parquet(f"{outdir}/e9_{kind}_s{seed}_r{rep0}.parquet"); print('done', round(time.time() - t0))
