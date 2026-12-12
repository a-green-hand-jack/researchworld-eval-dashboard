"""C5: latent-factor simulation.  s_it = mu_t + sd_t*(sqrt(r) z_i + sqrt(1-r) e_it) clipped to [0,100]; n models, m tasks, common correlation r,
sd_t log-normal with spread `het`.  Cost ratios rule/mean (units sd and raw), median over targets ranked 2..K, averaged over replicates.
python3 code/scripts/60_latent_sim.py OUTFILE.csv [REPS]"""
import sys, os, itertools, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from boards import Board; from pipeline import *
out = sys.argv[1]; REPS = int(sys.argv[2]) if len(sys.argv) > 2 else 20
rng = np.random.default_rng(0); rows = []; n = 300
for m, r, het in itertools.product((3, 5, 7, 11, 21), (0.0, 0.25, 0.5, 0.75, 0.9), (0.0, 0.5)):
    for rep in range(REPS):
        sd = 10 * np.exp(het * rng.standard_normal(m)); mu = np.full(m, 45.0)
        z = rng.standard_normal((n, 1)); e = rng.standard_normal((n, m))
        S = np.clip(mu + sd * (np.sqrt(r) * z + np.sqrt(1 - r) * e), 0, 100)
        o = np.argsort(-S.mean(1), kind='stable'); S = S[o]; B = Board('sim', S, np.full(m, 100.0), list(range(m)), list(range(n)))
        t = np.arange(1, 41)
        rules = ['mean', 'min', 'pm-1', 'pm0', f'trim{(m - 1) // 2}'] + ([f'trim{max(1, m // 4)}'] if 5 <= m <= 11 and rep < 5 and m // 4 != (m - 1) // 2 else [])      # MILP trims on 5 replicates only
        for unit in ('sd', 'raw', 'hr'):
            c = {q: solve_score_rule(B, q, t, unit)[0] for q in rules}
            for q in rules[1:]:
                ok = np.isfinite(c[q]) & (c['mean'] > 0); rr = c[q][ok] / c['mean'][ok]
                rows.append(dict(m=m, r=r, het=het, rep=rep, unit=unit, rule=q, median_ratio=float(np.median(rr)), share_cheaper=float((rr < 1 - 1e-9).mean())))
    print(m, r, het, flush=True)
pd.DataFrame(rows).to_csv(out, index=False); print('HUTIAN_WAKE: latent sim done', flush=True)
