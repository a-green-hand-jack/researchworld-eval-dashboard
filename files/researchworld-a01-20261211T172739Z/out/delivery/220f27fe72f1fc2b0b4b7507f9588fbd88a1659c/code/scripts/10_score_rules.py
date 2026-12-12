"""Cost-to-first for score-based rules, all targets, calibration-free units.  python3 code/scripts/10_score_rules.py BOARD OUTDIR [UNITS(comma) RULES(comma) TAG]   (optional args split the work into parts: score_<board>_<TAG>.npz)"""
import sys, os, time, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
rules = ['mean', 'meanz', 'min', 'pm-8', 'pm-4', 'pm-2', 'pm-1', 'pm0', 'pm0.5']
rules += (['trim1', 'trim2'] if board == 'oll' else ['trim3', 'trim5', 'trim8', 'trim11', 'trim14', 'trim17', 'trim20', 'trim23', 'trim26', 'trim28'])
units = sys.argv[3].split(',') if len(sys.argv) > 3 else ['raw', 'sd', 'hr']
if len(sys.argv) > 4: rules = sys.argv[4].split(',')
tag = '_' + sys.argv[5] if len(sys.argv) > 5 else ''
t = np.arange(B.n); res = {}
for unit in units:
    for rule in rules:
        t0 = time.time(); c, d = solve_score_rule(B, rule, t, unit)
        res[f'{rule}|{unit}|cost'] = c; res[f'{rule}|{unit}|delta'] = d.astype(np.float32)
        print(board, unit, rule, 'finite', int(np.isfinite(c).sum()), 'median', float(np.nanmedian(c[np.isfinite(c)])), round(time.time() - t0, 1), 's', flush=True)
for rule in rules: res[f'{rule}|score'] = rule_scores(B, rule)
np.savez_compressed(os.path.join(out, f'score_{board}{tag}.npz'), **res)
print('HUTIAN_WAKE: score rules done', board, flush=True)
