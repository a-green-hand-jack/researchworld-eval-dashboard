"""Theory checks of the Bayesian selector (idea-repo method_and_theory.md sec. 2 and 3(c); idea-repo#5 step 5).

1. Conditioning: P_S = (I + L_S' Psi_S^-1 L_S)^-1 and E[z | x_S] = P_S L_S' Psi_S^-1 x_S against the direct Gaussian
   conditioning on x_S (Sigma_SS = L_S L_S' + Psi_S), on random instances.
2. Gain: the closed-form gain of adding j equals the exact decrease of tr(W P_S) when j is added.
3. Ky Fan (sec. 3(c)): for any S with |S| = k, tr(W P_S) >= sum_{i > k} lambda_i(W), W = L'L over all tasks; random
   sets S, k = 1 to r - 1 (the bound is trivial for k >= r).
4. Greedy against brute force (sec. 2b check): N = 24, k = 4, 60 random instances: the greedy of section 2 (order_s1 of
   h2_family.py) against the optimum of tr(W (I - P_S)) over all 4-subsets; the ratio of the greedy reduction to the optimal
   reduction, per instance.

Instances: L ~ N(0, 1) of size N x r, psi ~ U(0.2, 2), prior N(0, I). Seed 2026 for the checks.
Writes /hutian/work/results/bayes_checks.txt.
Usage: python3 bayes_checks.py
"""

import itertools
import sys

import numpy as np

sys.path.insert(0, "/hutian/repo/src")
from h2_family import order_s1, post  # noqa: E402

RES = "/hutian/work/results"
RNG = np.random.default_rng(2026)


def instance(N, r):
    L = RNG.normal(size=(N, r))
    psi = RNG.uniform(0.2, 2.0, size=N)
    return L, psi


def check_conditioning(trials=50, N=24, r=5):
    worst_P, worst_mean = 0.0, 0.0
    for _ in range(trials):
        L, psi = instance(N, r)
        S = RNG.choice(N, size=int(RNG.integers(1, N)), replace=False)
        P = post(L, psi, S)
        LS, Psi = L[S], np.diag(psi[S])
        Sigma = LS @ LS.T + Psi
        P_direct = np.eye(r) - LS.T @ np.linalg.solve(Sigma, LS)
        x = RNG.normal(size=len(S))
        mean_direct = LS.T @ np.linalg.solve(Sigma, x)
        mean_formula = P @ LS.T @ np.linalg.solve(Psi, x)
        worst_P = max(worst_P, np.abs(P - P_direct).max())
        worst_mean = max(worst_mean, np.abs(mean_formula - mean_direct).max())
    return worst_P, worst_mean


def check_gain(trials=50, N=24, r=5):
    worst = 0.0
    for _ in range(trials):
        L, psi = instance(N, r)
        W = L.T @ L
        S = list(RNG.choice(N, size=int(RNG.integers(0, N - 1)), replace=False))
        j = int(RNG.choice([i for i in range(N) if i not in S]))
        P = post(L, psi, S) if S else np.eye(r)
        l = L[j]
        Pl = P @ l
        gain = (Pl @ W @ Pl) / (psi[j] + l @ Pl)
        before = np.trace(W @ P)
        after = np.trace(W @ post(L, psi, S + [j]))
        worst = max(worst, abs(gain - (before - after)))
    return worst


def check_kyfan(trials=200, N=24, r=5):
    violations, min_margin = 0, np.inf
    for _ in range(trials):
        L, psi = instance(N, r)
        W = L.T @ L
        lam = np.sort(np.linalg.eigvalsh(W))[::-1]
        for k in range(1, r):
            for _ in range(5):
                S = RNG.choice(N, size=k, replace=False)
                val = np.trace(W @ post(L, psi, S))
                bound = lam[k:].sum()
                margin = val - bound
                min_margin = min(min_margin, margin)
                violations += margin < -1e-9
    return violations, min_margin


def check_greedy(instances=60, N=24, r=5, k=4):
    ratios = []
    pool = np.arange(N)
    for _ in range(instances):
        L, psi = instance(N, r)
        W = L.T @ L
        base = np.trace(W)

        def reduction(S):
            return base - np.trace(W @ post(L, psi, list(S)))

        greedy = order_s1(L, psi, pool, K=k)
        g_red = reduction(greedy)
        best = max(reduction(S) for S in itertools.combinations(range(N), k))
        ratios.append(g_red / best)
    ratios = np.array(ratios)
    return ratios


def main():
    lines = ["Bayesian selector checks (bayes_checks.py, seed 2026)"]
    wP, wm = check_conditioning()
    lines.append(f"1. conditioning, 50 instances (N=24, r=5, random S): max |P_S - direct| = {wP:.2e}; "
                 f"max |E[z|x_S] formula - direct| = {wm:.2e}")
    g = check_gain()
    lines.append(f"2. gain formula vs exact decrease of tr(W P_S), 50 instances: max abs difference = {g:.2e}")
    v, mm = check_kyfan()
    lines.append(f"3. Ky Fan tr(W P_S) >= sum_(i>k) lambda_i(W), 200 instances x k in 1..4 x 5 random S: "
                 f"violations = {v}, min margin = {mm:.4f}")
    ratios = check_greedy()
    lines.append(f"4. greedy vs brute force, N=24, k=4, 60 instances (r=5): greedy/optimal reduction "
                 f"min {ratios.min():.4f}, median {np.median(ratios):.4f}, mean {ratios.mean():.4f}; "
                 f"instances with greedy = optimum: {int(np.sum(ratios >= 1 - 1e-12))} of {len(ratios)}")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    with open(f"{RES}/bayes_checks.txt", "w") as f:
        f.write(text)


if __name__ == "__main__":
    main()
