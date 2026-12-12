"""Synthetic check of the factor-model theory.
x = W z + eps (unit-variance columns, z~N(0,I_r), eps~N(0,psi0)).  For a design J, the Bayes-optimal predictor has error
 MSE(J) = mean_{c not in J} [ psi_c + w_c' P_J w_c ],  P_J = (I + sum_{j in J} w_j w_j'/psi_j)^-1.
We compare (a) this formula with the true parameters, (b) measured error of the fitted pipeline (FA-EM fit on M train
models, then greedy / random / ... selection from the fit), on fresh models.
usage: python synth.py OUTDIR [--seeds 20]"""
import warnings, sys, os, itertools, argparse, time
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from hbp.fa import fa_em, fa_cov
from hbp.core import Gaussian, greedy_A, order_hub, order_pivqr, emp_cov


def make_W(N, r, psi0, structure, rng):
    if structure == "dense":
        W = rng.standard_normal((N, r)) * (1.0 / np.sqrt(np.arange(1, r + 1))) [None, :]   # decaying factor strengths
    elif structure == "block":      # each benchmark loads mainly on one factor (task categories); factor 1 is general
        W = np.zeros((N, r)); W[:, 0] = rng.uniform(0.5, 1.0, N) * rng.choice([1, 1], N)
        if r > 1:
            cat = rng.integers(1, r, N)
            for c in range(N): W[c, cat[c]] = rng.uniform(0.5, 1.2) * rng.choice([-1, 1])
    elif structure == "hetero":      # a few benchmarks carry most of the signal, others near-pure noise
        W = rng.standard_normal((N, r)) * rng.exponential(1.0, (N, 1)) ** 1.5
    else:
        raise ValueError(structure)
    n = np.linalg.norm(W, axis=1, keepdims=True) + 1e-9
    W = W / n * np.sqrt(1 - psi0)
    return W, np.full(N, psi0)


def theory_mse(W, psi, J, targets=None):
    N, r = W.shape
    I = np.eye(r)
    if len(J):
        A = I + (W[J] / psi[J][:, None]).T @ W[J]
        P = np.linalg.inv(A)
    else:
        P = I
    U = np.setdiff1d(np.arange(N), J) if targets is None else np.setdiff1d(targets, J)
    return float(np.mean(psi[U] + np.einsum("cr,rs,cs->c", W[U], P, W[U])))


def exhaustive_best(W, psi, k):
    N = len(W); best = (np.inf, None)
    for J in itertools.combinations(range(N), k):
        m = theory_mse(W, psi, list(J))
        if m < best[0]: best = (m, J)
    return best


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--seeds", type=int, default=20)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    ks = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25]
    rows = []
    t0 = time.time()
    N, n_test = 40, 1000
    for structure, r, psi0, M in itertools.product(["dense", "block", "hetero"], [1, 2, 4, 8], [0.1, 0.3], [60, 300]):
        for seed in range(a.seeds):
            rng = np.random.default_rng([seed, r, int(psi0 * 10), M, {"dense": 1, "block": 2, "hetero": 3}[structure]])
            W, psi = make_W(N, r, psi0, structure, rng)
            Ztr = rng.standard_normal((M, r)); Xtr = Ztr @ W.T + rng.standard_normal((M, N)) * np.sqrt(psi)
            Zte = rng.standard_normal((n_test, r)); Xte = Zte @ W.T + rng.standard_normal((n_test, N)) * np.sqrt(psi)
            mu = Xtr.mean(0); sd = Xtr.std(0)
            Ztr_s = (Xtr - mu) / sd; Xte_s = (Xte - mu) / sd
            fit = fa_em(Ztr_s, r, iters=200, seed=seed)
            Sig_hat = fa_cov(fit)
            Sig_emp = emp_cov(Ztr_s) + 1e-3 * np.eye(N)
            # true-parameter greedy design (in the standardised scale the true model is W/sd)
            Wt = W / sd[:, None]; pt = psi / sd ** 2
            orders = {
                "random": None,
                "greedyA_true": greedy_A(Wt @ Wt.T + np.diag(pt), max(ks)),
                "greedyA_fit": greedy_A(Sig_hat, max(ks)),
                "greedyA_emp": greedy_A(Sig_emp, max(ks)),
                "pivqr": order_pivqr(Ztr_s)[: max(ks)],
                "hub": order_hub(Ztr_s)[: max(ks)],
            }
            pred_fa = Gaussian(fit["mu"], Sig_hat)
            pred_emp = Gaussian(Ztr_s.mean(0), Sig_emp, tau=0.05)
            for k in ks:
                if k >= N - 1: continue
                for sel, order in orders.items():
                    draws = [rng.permutation(N)[:k] for _ in range(10)] if sel == "random" else [np.array(order[:k])]
                    for J in draws:
                        U = np.setdiff1d(np.arange(N), J)
                        th_true = theory_mse(Wt, pt, J)          # Bayes-optimal error, true parameters
                        th_fit = theory_mse(fit["W"], fit["psi"], J)   # same formula with fitted parameters
                        e_fa = e_emp = 0.0
                        Y = Xte_s[:, J] if len(J) else None
                        for pred, nm in ((pred_fa, "fa"), (pred_emp, "emp")):
                            S = pred.Sigma; K = S[np.ix_(J, J)] + pred.tau * np.eye(len(J))
                            B = np.linalg.solve(K, S[J][:, U])
                            P = pred.mu[U][None, :] + (Y - pred.mu[J][None, :]) @ B
                            e = float(np.mean((P - Xte_s[:, U]) ** 2))
                            if nm == "fa": e_fa = e
                            else: e_emp = e
                        # exact optimum on the true model only for small k
                        rows.append((structure, r, psi0, M, seed, k, sel, th_true, th_fit, e_fa, e_emp))
        print(structure, r, psi0, M, f"{time.time()-t0:.0f}s", flush=True)
    # greedy vs exhaustive optimum on small instances (N=14), true parameters
    rows_g = []
    for structure, r, psi0 in itertools.product(["dense", "block", "hetero"], [1, 2, 4, 8], [0.1, 0.3]):
        for seed in range(a.seeds):
            rng = np.random.default_rng([seed, r, int(psi0 * 10), 14, {"dense": 1, "block": 2, "hetero": 3}[structure]])
            W, psi = make_W(14, r, psi0, structure, rng)
            Sg = W @ W.T + np.diag(psi)
            order = greedy_A(Sg, 5)
            for k in (1, 2, 3, 4, 5):
                best, J = exhaustive_best(W, psi, k)
                rnd = np.mean([theory_mse(W, psi, rng.permutation(14)[:k]) for _ in range(200)])
                rows_g.append((structure, r, psi0, seed, k, best, theory_mse(W, psi, order[:k]), rnd))
    pd.DataFrame(rows_g, columns=["structure", "r", "psi0", "seed", "k", "mse_opt", "mse_greedy", "mse_random"]).to_parquet(os.path.join(a.out, "synth_greedy_vs_opt.parquet"))
    df = pd.DataFrame(rows, columns=["structure", "r", "psi0", "M", "seed", "k", "sel", "mse_theory_true", "mse_theory_fit", "mse_fa", "mse_emp"])
    df.to_parquet(os.path.join(a.out, "synth_cases.parquet"))
    print(df.shape)


if __name__ == "__main__":
    main()
