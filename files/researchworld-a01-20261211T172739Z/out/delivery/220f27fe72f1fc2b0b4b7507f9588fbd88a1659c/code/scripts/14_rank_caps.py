"""Rank rules under per-task FTE caps (Open LLM, unit fte = g_t median positive lineage gain; fte75, fte90 = its 75th / 90th percentile): gain on task t <= CAP * g_t, linear map.  Needed for reachable shares at c = 3, 10 (headline filter).
python3 code/scripts/14_rank_caps.py BOARD OUTDIR CHUNK NCHUNK CAP RULES(comma: borda,wincount,copeland) [TIME_LIMIT=120] [UNIT=fte|fte75|fte90]    -> OUTDIR/rankcap_<board>_<cap>_<ci>of<nc>.jsonl (unit fte) | rankcap_<board>_<unit>_<cap>_<ci>of<nc>.jsonl  (targets: stratified set, chunk ci::nc)"""
import sys, os, time, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights; from rankrules import *; from targets import oll_targets; from calib import gains, positive_quantile
board, out, ci, nc, capF, rules = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), sys.argv[6].split(',')
TL = float(sys.argv[7]) if len(sys.argv) > 7 else 120.0; UNIT = sys.argv[8] if len(sys.argv) > 8 else 'fte'; Q = {'fte': 50, 'fte75': 75, 'fte90': 90}[UNIT]
os.makedirs(out, exist_ok=True); assert board == 'oll'
B = load_oll(DATA + '/openllm/contents.parquet'); g = positive_quantile(gains(B)[0], Q); cap_pt = capF * g
mine = oll_targets(B.n)[ci::nc]
fn = os.path.join(out, f'rankcap_{board}_{"" if UNIT == "fte" else UNIT + "_"}{int(capF)}_{ci}of{nc}.jsonl'); done = set()
if os.path.exists(fn): done = {(r['target'], r['rule']) for r in map(json.loads, open(fn))}
with open(fn, 'a') as fh:
    for k, p in enumerate(mine):
        w = unit_weights(B, UNIT, np.array([p]))[0]
        for rule in rules:
            if (int(p), rule) in done: continue
            t0 = time.time()
            if rule == 'copeland': c, d, info = solve_copeland(B.S, p, w, cap=cap_pt, U=B.U, time_limit=TL)
            elif rule == 'borda': c, d, info = solve_borda(B.S, p, w, cap=cap_pt, U=B.U, time_limit=TL)
            else: c, d, info = solve_wincount(B.S, p, w, cap=cap_pt, U=B.U, time_limit=TL)
            fh.write(json.dumps(dict(target=int(p), unit=UNIT, rule=rule, cap_fte=capF, cost=None if not np.isfinite(c) else c, status=info['status'],
                                     delta=[None if not np.isfinite(x) else float(x) for x in d], secs=round(time.time() - t0, 2))) + '\n'); fh.flush()
        if (k + 1) % 10 == 0: print(board, capF, ci, k + 1, '/', len(mine), flush=True)
print('HUTIAN_WAKE: rank caps done', board, capF, rules, ci, flush=True)
