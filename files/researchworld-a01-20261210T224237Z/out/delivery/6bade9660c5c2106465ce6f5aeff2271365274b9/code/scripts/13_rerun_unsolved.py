"""Re-solve every rank-rule MILP that stopped at its time limit (status timelimit | fail*) with a long limit.
Scans RESDIR/{rank,copeland}_BOARD_*.jsonl and RESDIR/rankcap/rankcap_BOARD_*.jsonl, takes the records whose status is not optimal/already/infeasible, chunk CI of NCHUNK, and writes RESDIR/rerun/rerun_BOARD_CIofNCHUNK.jsonl
(same fields as the original record + 'cap_fte', 'orig_status', 'orig_cost'); 90_build_cases.py lets a rerun record replace the original one.
python3 code/scripts/13_rerun_unsolved.py BOARD RESDIR CHUNK NCHUNK TIME_LIMIT"""
import sys, os, glob, time, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA
from boards import *; from pipeline import unit_weights; from rankrules import *; from calib import gains, positive_quantile
board, res, ci, nc, TL = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
gt = positive_quantile(gains(B)[0], 50) if board == 'oll' else None
todo = {}
for fn in sorted(glob.glob(os.path.join(res, f'rank_{board}_*.jsonl')) + glob.glob(os.path.join(res, f'copeland_{board}_*.jsonl')) + glob.glob(os.path.join(res, 'rankcap', f'rankcap_{board}_*.jsonl'))):
    for l in open(fn):
        r = json.loads(l)
        if r['status'] not in ('optimal', 'already', 'infeasible'): todo[(r['rule'], r['unit'], r.get('cap_fte', float('inf')), r['target'])] = r
keys = sorted(todo, key=lambda k: (k[0], k[1], k[2], k[3]))[ci::nc]
os.makedirs(os.path.join(res, 'rerun'), exist_ok=True); fn = os.path.join(res, 'rerun', f'rerun_{board}_{ci}of{nc}.jsonl')
done = {(r['rule'], r['unit'], r['cap_fte'] if r['cap_fte'] is not None else float('inf'), r['target']) for r in map(json.loads, open(fn))} if os.path.exists(fn) else set()
solver = dict(copeland=solve_copeland, borda=solve_borda, wincount=solve_wincount)
with open(fn, 'a') as fh:
    for k, key in enumerate(keys):
        rule, unit, cap, p = key
        if key in done: continue
        o = todo[key]; w = unit_weights(B, unit, np.array([p]))[0]; t0 = time.time()
        c, d, info = solver[rule](B.S, p, w, cap=(cap * gt if np.isfinite(cap) else None), U=B.U, time_limit=TL)
        fh.write(json.dumps(dict(target=p, unit=unit, rule=rule, cap_fte=None if not np.isfinite(cap) else cap, cost=None if not np.isfinite(c) else c, status=info['status'], orig_status=o['status'], orig_cost=o['cost'],
                                 delta=[None if not np.isfinite(x) else float(x) for x in d], secs=round(time.time() - t0, 1))) + '\n'); fh.flush()
        print(board, ci, k + 1, '/', len(keys), rule, unit, cap, p, o['status'], '->', info['status'], flush=True)
print('HUTIAN_WAKE: rerun done', board, ci, flush=True)
