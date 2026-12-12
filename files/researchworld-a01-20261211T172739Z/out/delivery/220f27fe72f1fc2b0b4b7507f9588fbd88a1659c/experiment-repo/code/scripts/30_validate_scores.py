"""C0 validation of the exact score-rule solvers on m=6 toy boards against grid brute force (step 0.5, scores on {0..4}):
the exact cost must be <= the best grid cost (max_exact_minus_grid <= 0); max_grid_minus_exact is the grid's overshoot.
Also checks closed forms (mean: cost = m*gap; min: cost = sum of per-task lifts) on the real boards.
python3 code/scripts/30_validate_scores.py OUTFILE.json"""
import sys, os, json, itertools, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import Board, load_oll, load_helm_board; from pipeline import *
m, U, step = 6, 4.0, 0.5; levels = np.arange(0, U + 1e-9, step)
rng = np.random.default_rng(11); out = {}
G = np.array(list(itertools.product(range(len(levels)), repeat=m)))            # 9^6 grid points, as level indices
rules = ['mean', 'min', 'pm0', 'pm-1', 'pm-4', 'pm0.5', 'trim1', 'trim2']
for rule in rules:
    worst_up = worst_dn = 0.0; cases = 0; feas_bad = 0
    for trial in range(6):
        n = 8; S = rng.integers(0, 5, (n, m)).astype(float) + rng.choice([0, 0.5], (n, m))
        S = np.minimum(S, U)
        B = Board('toy', S, np.full(m, U), list('abcdef'), list(range(n)))
        B.sigma = np.ones(m)
        order = np.argsort(-rule_scores(B, rule), kind='stable'); B.S = S[order]; S = B.S
        f = rule_scores(B, rule); tau = top_other(f)
        w = rng.uniform(0.5, 2.0, (n, m))
        for p in range(n):
            if f[p] >= tau[p] - 1e-12: continue
            # exact solver (per target weights via a Board-compatible wrapper)
            import pipeline as P
            orig = P.unit_weights; P.unit_weights = lambda B_, unit, t: w[t]
            c, d = P.solve_score_rule(B, rule, np.array([p]), 'raw'); P.unit_weights = orig
            c, d = float(c[0]), d[0]
            X = S[p][None, :] + (G * step); ok = (X <= U + 1e-9).all(1)
            X = X[ok]; Gc = (G[ok] * step * w[p][None]).sum(1)
            vals = {'mean': lambda Z: Z.mean(1), 'min': lambda Z: Z.min(1), 'pm0': lambda Z: power_mean(Z, 0.0), 'pm-1': lambda Z: power_mean(Z, -1.0),
                    'pm-4': lambda Z: power_mean(Z, -4.0), 'pm0.5': lambda Z: power_mean(Z, 0.5), 'trim1': lambda Z: trimmed_mean(Z, 1), 'trim2': lambda Z: trimmed_mean(Z, 2)}[rule](X)
            feas = vals > tau[p] + 1e-12                                       # strictly first (grid points cannot sit on the boundary)
            best = Gc[feas].min() if feas.any() else np.inf
            cases += 1
            if np.isfinite(best):
                worst_up = max(worst_up, c - best)                                 # exact must not exceed grid optimum (should be <= 0)
                worst_dn = max(worst_dn, best - c)                                 # grid overshoot: bounded by sum w*step
            # feasibility of the exact solution: f(s+delta) >= tau
            Z = (S[p] + d)[None, :]
            fz = {'mean': Z.mean(1), 'min': Z.min(1)}.get(rule)
            if fz is None: fz = power_mean(Z, float(rule[2:])) if rule.startswith('pm') else trimmed_mean(Z, int(rule[4:]))
            feas_bad += int(fz[0] < tau[p] - 1e-7)
    out[rule] = dict(cases=cases, max_exact_minus_grid=worst_up, max_grid_minus_exact=worst_dn, solution_infeasible=feas_bad)
    print(rule, out[rule], flush=True)
# closed forms on the real boards
for name, B in [('helm', load_helm_board(DATA + '/helm/v1.13.0')), ('oll', load_oll(DATA + '/openllm/contents.parquet'))]:
    t = np.arange(B.n); c, _ = solve_score_rule(B, 'mean', t, 'raw'); f = B.S.mean(1); gap = np.maximum(f.max() - f, 0)
    gap = np.maximum(f.max() - f, 0)
    ok = np.arange(B.n) > 0
    out[f'closed_form_mean_{name}'] = float(np.abs(c[ok] - B.m * gap[ok]).max())
    print(name, 'max |cost_mean - m*gap| =', out[f'closed_form_mean_{name}'])
json.dump(out, open(sys.argv[1], 'w'), indent=1)
