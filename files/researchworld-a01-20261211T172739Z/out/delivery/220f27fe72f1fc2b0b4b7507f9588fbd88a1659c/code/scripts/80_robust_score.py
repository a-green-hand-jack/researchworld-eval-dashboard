"""C8 (score rules, Open LLM census of targets ranked 2+): rule/mean cost ratios under board-construction variants.
variants: base | dedupe_latest | raw_scale (unnormalised accuracy) | no_same_org_rivals (tau over rivals of other organisations only).
python3 code/scripts/80_robust_score.py OUTFILE.csv"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
out = sys.argv[1]; P = DATA + '/openllm/contents.parquet'; rng = np.random.default_rng(0)
rules = ['mean', 'meanz', 'min', 'pm-4', 'pm-1', 'pm0', 'trim1', 'trim2']; rows = []
def org_tau(B, f):
    org = np.array([x.split('/')[0] for x in B.models]); o = np.argsort(-f, kind='stable'); tau = np.empty(B.n)
    for p in range(B.n):
        for r in o:
            if org[r] != org[p]: tau[p] = f[r]; break
    return tau
for var in ('base', 'dedupe_latest', 'raw_scale', 'no_same_org_rivals'):
    B = load_oll(P, dedupe='latest' if var == 'dedupe_latest' else 'best', scale='raw' if var == 'raw_scale' else 'floor'); t = np.arange(1, B.n)
    for unit in ('raw', 'sd', 'hr'):
        c = {}
        for r in rules:
            tau = org_tau(B, rule_scores(B, r)) if var == 'no_same_org_rivals' else None
            c[r] = solve_score_rule(B, r, np.arange(B.n), unit, tau_override=tau)[0][1:]
        for r in rules[1:]:
            ok = np.isfinite(c[r]) & (c['mean'] > 0); rr = np.log(c[r][ok] / c['mean'][ok]); bs = [rr[rng.integers(0, len(rr), len(rr))].mean() for _ in range(500)]
            rows.append(dict(variant=var, unit=unit, rule=r, n=int(ok.sum()), ratio_gm=float(np.exp(rr.mean())), ci_lo=float(np.exp(np.percentile(bs, 2.5))), ci_hi=float(np.exp(np.percentile(bs, 97.5))),
                             share_cheaper=float((rr < -1e-9).mean()), median_cost=float(np.median(c[r][ok])), median_cost_mean=float(np.median(c['mean'][ok]))))
    print(var, flush=True)
pd.DataFrame(rows).to_csv(out, index=False); print('HUTIAN_WAKE: robust score done', flush=True)
