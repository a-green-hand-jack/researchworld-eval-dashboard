"""E1 (claim C0): protocol validity on a game with known truth and known estimator noise.

Game: v(S) = additive + pairwise + three-way interaction terms (d=6; antithetic permutation pairs are exact for
degree<=2 games, so the cubic term is needed for that arm to have noise); Shapley values phi_j = a_j + 0.5 sum_l B_jl + sum T_jlm/6. For permutation sampling the per-sample marginal-contribution vector has an exactly computable
covariance (enumeration of all d! orderings; for the antithetic arm, of all (pi, reversed pi) pairs), so the run-to-run
distribution of an n-sample estimate is known: mean phi, covariance Sigma/n. The predicted reproducibility
(P[top-1 equal], top-k Jaccard) of two independent runs is computed from N(phi, Sigma/n) by Monte Carlo, and compared with the
reproducibility measured by running the real estimators of src/explain.py.
Also reports, for an additive game (= a linear model), that every estimator has zero variance (nothing to reproduce).
"""
import itertools, sys
import numpy as np, pandas as pd
from explain import mc_sampling_plain, permutation_antithetic, kernel_shap_paired
from measures import run_vs_run

D = 6


class QuadGame:
    def __init__(self, a, B, T=None):
        self.a, self.B, self.d = a, B, len(a)
        self.T = np.zeros((len(a),) * 3) if T is None else T
        self.v0 = 0.0; self.fx = float(self.value(np.ones(self.d)))
        self.n_evals = 0

    def value(self, m):
        m = np.asarray(m, float)
        return m @ self.a + 0.5 * (m @ self.B @ m) + np.einsum('ijk,i,j,k->', self.T, m, m, m) / 6.0

    def v(self, M):
        M = np.asarray(M, float); self.n_evals += len(M)
        return M @ self.a + 0.5 * np.einsum("si,ij,sj->s", M, self.B, M) + np.einsum("ijk,si,sj,sk->s", self.T, M, M, M) / 6.0

    def shapley(self):
        return self.a + 0.5 * self.B.sum(1) + self.T.sum((1, 2)) / 6.0


def marginal_cov(game, antithetic):
    d = game.d
    vecs = []
    for pm in itertools.permutations(range(d)):
        def contrib(order):
            c = np.zeros(d); m = np.zeros(d); prev = 0.0
            for j in order:
                m[j] = 1; cur = game.value(m); c[j] = cur - prev; prev = cur
            return c
        c = contrib(pm)
        if antithetic: c = 0.5 * (c + contrib(pm[::-1]))
        vecs.append(c)
    V = np.array(vecs)
    return V.mean(0), np.cov(V.T, bias=True)


def predicted(phi, Sigma, n, ks, rng, nsim=40000):
    L = np.linalg.cholesky(Sigma / n + 1e-14 * np.eye(len(phi)))
    X1 = phi + rng.standard_normal((nsim, len(phi))) @ L.T
    X2 = phi + rng.standard_normal((nsim, len(phi))) @ L.T
    o1, o2 = np.argsort(-np.abs(X1), 1), np.argsort(-np.abs(X2), 1)
    out = {"top1": float((o1[:, 0] == o2[:, 0]).mean())}
    for k in ks:
        s1 = np.zeros((nsim, len(phi)), bool); s2 = s1.copy()
        np.put_along_axis(s1, o1[:, :k], True, 1); np.put_along_axis(s2, o2[:, :k], True, 1)
        I = (s1 & s2).sum(1); out[f"jac{k}"] = float((I / (2 * k - I)).mean())
    return out


def main(out="results/main/linear_validation.parquet", n_games=30, R=200, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_games):
        # controlled gap: top-2 magnitudes differ by delta (x total mass) ; interactions give the noise
        a = rng.normal(0, 1, D); B = rng.normal(0, 1.0, (D, D)); B = np.triu(B, 1); B = B + B.T
        T = rng.normal(0, 0.7, (D, D, D))
        T = sum(T.transpose(p) for p in itertools.permutations(range(3))) / 6.0   # symmetrise
        for i in range(D): T[i, i, :] = 0; T[i, :, i] = 0; T[:, i, i] = 0
        game = QuadGame(a, B, T); phi = game.shapley()
        for arm, fn, anti in (("E_mc_plain", mc_sampling_plain, False), ("D_permutation_antithetic", permutation_antithetic, True)):
            mu, Sig = marginal_cov(game, anti)
            assert np.allclose(mu, phi, atol=1e-9)
            s_abs = np.sort(np.abs(phi))[::-1]; S = s_abs.sum()
            per_sample = D - 1 if arm == "E_mc_plain" else 2 * (D - 1)
            for n in (1, 2, 4, 8, 16, 32):
                s = n * per_sample
                runs = np.array([fn(game, s, np.random.default_rng(rng.integers(1 << 31))) for _ in range(R)])
                rr = run_vs_run(runs, ref=phi)
                pr = predicted(phi, Sig, n, (3,), rng)
                rows.append(dict(game=g, arm=arm, n_samples=n, n_coalitions=s, gap1_over_S=(s_abs[0] - s_abs[1]) / S,
                                 gap3_over_S=(s_abs[2] - s_abs[3]) / S, sd_rel=float(np.sqrt(np.trace(Sig) / n) / np.linalg.norm(phi)),
                                 top1_sim=rr["top1"], top1_pred=pr["top1"], jac3_sim=rr["jac3"], jac3_pred=pr["jac3"],
                                 maxerr_mean=float(np.abs(runs.mean(0) - phi).max())))
        # additive game (linear model): zero variance for every estimator
        game0 = QuadGame(a, np.zeros((D, D)))
        for arm, fn in (("E_mc_plain", mc_sampling_plain), ("D_permutation_antithetic", permutation_antithetic)):
            r0 = np.array([fn(game0, 40, np.random.default_rng(i)) for i in range(10)])
            rows.append(dict(game=g, arm=arm + "__additive", n_samples=-1, n_coalitions=40, sd_rel=float(r0.std(0).max())))
        rk = np.array([kernel_shap_paired(game0, 40, np.random.default_rng(i)) for i in range(10)])
        rows.append(dict(game=g, arm="B_paired_l1off__additive", n_samples=-1, n_coalitions=40, sd_rel=float(rk.std(0).max())))
    df = pd.DataFrame(rows); df.to_parquet(out, index=False)
    q = df[df.n_samples > 0]
    print("top-1: mean |pred - sim| =", (q.top1_pred - q.top1_sim).abs().mean().round(4), " corr", np.corrcoef(q.top1_pred, q.top1_sim)[0, 1].round(4))
    print("jac3 : mean |pred - sim| =", (q.jac3_pred - q.jac3_sim).abs().mean().round(4), " corr", np.corrcoef(q.jac3_pred, q.jac3_sim)[0, 1].round(4))
    print(q.groupby(["arm", "n_samples"])[["top1_sim", "top1_pred", "jac3_sim", "jac3_pred"]].mean().round(3))
    print("additive-game max SD over runs:", df[df.n_samples < 0].groupby("arm").sd_rel.max().to_dict())


if __name__ == "__main__":
    main(*sys.argv[1:2]) if len(sys.argv) > 1 else main()
