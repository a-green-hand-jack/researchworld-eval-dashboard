"""Brute-force check of the Borda pass-count lower bound L >= max(gap_lead - n, gap_lead/2) (Brief C3; extends
idea-repo/checks/borda_bound_check.py). Continuous scores, M in 4..7, n in 2..4. L_min = least total passes over all plans
that make t weakly first; L_opt = passes of the cheapest plan. Writes ../results/borda_bound_check.json (seed 20261125)."""
import itertools, json, numpy as np
from cfp import borda_scores
rng = np.random.default_rng(20261125)
def brute(S, t):
    M, n = S.shape; B = borda_scores(S)
    lead = int(np.argmax(np.where(np.arange(M) == t, -1, B)))
    above = []
    for j in range(n):
        idx = [r for r in range(M) if S[r, j] > S[t, j]]
        above.append(sorted(idx, key=lambda r: S[r, j]))
    best = None; Lmin = None
    for ls in itertools.product(*[range(len(a) + 1) for a in above]):
        Bn = B.copy(); Bn[t] += sum(ls)
        for j in range(n):
            for r in above[j][:ls[j]]: Bn[r] -= 1
        if all(Bn[r] <= Bn[t] for r in range(M) if r != t):
            L = sum(ls); cost = sum(S[above[j][ls[j] - 1], j] - S[t, j] for j in range(n) if ls[j])
            Lmin = L if Lmin is None else min(Lmin, L)
            if best is None or cost < best[0] - 1e-12: best = (cost, L)
    return B[lead] - B[t], Lmin, best
stats = []; n_inst = 0
for trial in range(1000):
    M = int(rng.integers(4, 8)); n = int(rng.integers(2, 5)); S = rng.random((M, n)); B = borda_scores(S)
    t = int(np.argsort(B)[-int(rng.integers(2, min(M, 4) + 1))])
    if B[t] == B.max(): continue
    gap, Lmin, best = brute(S, t)
    if Lmin is None: continue
    stats.append((gap, n, Lmin, best[1], max(gap - n, gap / 2), gap / 2))
a = np.array(stats)
out = dict(seed=20261125, instances=len(a), violations_corrected_bound=int((a[:, 2] < a[:, 4] - 1e-9).sum()),
           violations_gap_over_2_form=int((a[:, 2] < a[:, 5] - 1e-9).sum()), instances_gap_gt_2n=int((a[:, 0] > 2 * a[:, 1]).sum()),
           mean_Lmin_minus_bound=float((a[:, 2] - a[:, 4]).mean()), mean_Lopt_minus_Lmin=float((a[:, 3] - a[:, 2]).mean()),
           Lopt_ge_Lmin_always=bool((a[:, 3] >= a[:, 2]).all()))
json.dump(out, open("../results/borda_bound_check.json", "w"), indent=1); print(out)
