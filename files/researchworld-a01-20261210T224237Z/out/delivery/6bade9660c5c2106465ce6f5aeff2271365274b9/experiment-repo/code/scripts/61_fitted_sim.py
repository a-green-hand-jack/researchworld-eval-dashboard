"""C5: board-fitted one-factor simulation.  For each board fit mu_t, sd_t and the loading l_t of each task on the first factor of the standardised scores
(first principal component of the correlation matrix), simulate n models  s_it = clip(mu_t + sd_t (l_t z_i + sqrt(1-l_t^2) e_it), 0, U_t)  for SEEDS seeds, and compare cost ratios rule/mean
(median over target ranks 2..41, units raw/sd/hr) with the real board on the same ranks.  Tolerance: same verdict and |log ratio diff| <= log 1.25.
python3 code/scripts/61_fitted_sim.py BOARD OUTFILE.csv [SEEDS] [MODEL=factor|copula] [TARGETS=top40|strat]
TARGETS strat (Open LLM only): the stratified 540-target set of the verdicts (weighted median); top40: initial ranks 2..41.
MODEL copula: Gaussian copula with the board's full correlation matrix (Spearman-free: Pearson of the scores) and the board's empirical marginals (quantile mapping), i.e. every pairwise dependence and every marginal shape of the board is kept."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1:3]; SEEDS = int(sys.argv[3]) if len(sys.argv) > 3 else 20; MODEL = sys.argv[4] if len(sys.argv) > 4 else 'factor'; TSET = sys.argv[5] if len(sys.argv) > 5 else 'top40'
B0 = load_helm_board(DATA + '/helm/v1.13.0') if board == 'helm' else load_oll(DATA + '/openllm/contents.parquet')
n, m = B0.S.shape; mu = B0.S.mean(0); sd = B0.S.std(0); Z = (B0.S - mu) / sd; C = np.corrcoef(Z.T)
w, V = np.linalg.eigh(C); v = V[:, -1] * np.sqrt(w[-1]); v = v * np.sign(v.sum()); load = np.clip(v, 0, 0.995)
print(board, n, m, 'first-factor share', round(w[-1] / m, 3), 'mean loading', round(load.mean(), 3), 'implied corr', round(float(np.mean(np.outer(load, load)[np.triu_indices(m, 1)])), 3), 'observed corr', round(float(C[np.triu_indices(m, 1)].mean()), 3), flush=True)
L = np.linalg.cholesky(C + 1e-9 * np.eye(m))
med = f'trim{(m - 1) // 2}'; rules = ['mean', 'min', 'pm0', med]; t = np.arange(1, 41); rows = []; wt = np.ones(len(t))
if TSET == 'strat':
    from targets import oll_targets, OLL_STRATA
    t = oll_targets(n); t = t[t >= 1]; wt = np.ones(len(t))
    for lo, hi, k in OLL_STRATA:
        sel = (t >= lo - 1) & (t <= min(hi, n) - 1)
        if sel.any(): wt[sel] = (min(hi, n) - lo + 1) / sel.sum()
def wmed(x, w):
    o = np.argsort(x); cs = np.cumsum(w[o]); return float(x[o][np.searchsorted(cs, 0.5 * cs[-1])])
def run(B, tag, seed):
    for unit in ('raw', 'sd', 'hr'):
        c = {r: solve_score_rule(B, r, t, unit)[0] for r in rules}
        for r in rules[1:]:
            ok = np.isfinite(c[r]) & (c['mean'] > 0); rr = c[r][ok] / c['mean'][ok]
            rows.append(dict(targets=TSET, board=board, model=MODEL if tag == 'sim' else 'board', source=tag, seed=seed, unit=unit, rule='median' if r == med else r, median_ratio=wmed(rr, wt[ok]), share_cheaper=float((rr < 1 - 1e-9).mean()), n_targets=int(ok.sum())))
run(B0, 'board', -1)
for seed in range(SEEDS):
    rng = np.random.default_rng(100 + seed); z = rng.standard_normal((n, 1)); e = rng.standard_normal((n, m))
    if MODEL == 'factor': S = np.clip(mu + sd * (load * z + np.sqrt(1 - load ** 2) * e), 0, B0.U)
    else:
        from scipy.stats import norm
        Z = rng.standard_normal((n, m)) @ L.T; Uq = norm.cdf(Z); S = np.stack([np.quantile(B0.S[:, t], Uq[:, t]) for t in range(m)], 1)
    o = np.argsort(-S.mean(1), kind='stable')
    run(Board('sim', S[o], B0.U, list(range(m)), list(range(n)), None, None), 'sim', seed); print('seed', seed, flush=True)
pd.DataFrame(rows).to_csv(out, index=False); print('HUTIAN_WAKE: fitted sim done', board)
