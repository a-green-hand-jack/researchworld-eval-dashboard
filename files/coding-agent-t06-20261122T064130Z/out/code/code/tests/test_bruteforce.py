"""Certified bound (min of static AMIP + adaptive greedy) vs exhaustive minimum on tiny 3-model leaderboards."""
import sys, itertools, numpy as np
sys.path.insert(0, '/work/code')
import bt

def compositions(k, caps):
    """all vectors d with 0<=d_c<=caps_c, sum d = k"""
    def rec(i, left):
        if i == len(caps) - 1:
            if left <= caps[i]: yield (left,)
            return
        for x in range(min(left, caps[i]) + 1):
            for rest in rec(i + 1, left - x): yield (x,) + rest
    return rec(0, k)

def brute(board, i, j, op, lam, kmax=14):
    T = board.T
    cells = [(t, y) for t in range(T) for y in range(3)]
    for k in range(1, kmax + 1):
        if op == 'drop':
            caps = [int(board.C[t, y]) for t, y in cells]
            for d in compositions(k, caps):
                C2 = board.C.copy()
                for (t, y), c in zip(cells, d): C2[t, y] -= c
                if bt.event_reached(board, C2, i, j, lam, None)[0]: return k
        elif op == 'insert':
            caps = [k] * len(cells)
            for d in compositions(k, caps):
                C2 = board.C.copy()
                for (t, y), c in zip(cells, d): C2[t, y] += c
                if bt.event_reached(board, C2, i, j, lam, None)[0]: return k
        elif op == 'relabel':
            # moves (t, y->y2): 6 per type
            mv = [(t, y, y2) for t in range(T) for y in range(3) for y2 in range(3) if y != y2]
            caps = [int(board.C[t, y]) for t, y, y2 in mv]
            for d in compositions(k, caps):
                C2 = board.C.copy(); ok = True
                for (t, y, y2), c in zip(mv, d): C2[t, y] -= c; C2[t, y2] += c
                if (C2 < 0).any(): continue
                if bt.event_reached(board, C2, i, j, lam, None)[0]: return k
    return None

rng = np.random.default_rng(1)
A, B = np.triu_indices(3, 1)
rows = []
for inst in range(12):
    C = rng.integers(1, 6, size=(3, 3)).astype(float)
    C[:, 0] += rng.integers(0, 4, 3)
    board = bt.Board(['a', 'b', 'c'], A, B, np.zeros(3), C)
    w = bt.fit(board, lam=1e-3)
    order = bt.ranking(w, 3)
    i, j = order[0], order[1]
    for op in ['drop', 'relabel', 'insert']:
        r = bt.attack_pair(board, i, j, op, lam=1e-3)
        kb = brute(board, i, j, op, 1e-3, kmax=int(min(r['k_ub'], 12)))
        rows.append((inst, op, r['k_ub'], kb, r['k_static'], r['k_adaptive']))
        print(inst, op, 'n=%d' % board.n, 'ub', r['k_ub'], 'static', r['k_static'], 'adaptive', r['k_adaptive'], 'brute-force min', kb, flush=True)
tight = [r for r in rows if r[2] == r[3]]
print('tight (k_ub == brute-force min): %d / %d' % (len(tight), len(rows)))
bad = [r for r in rows if r[3] is not None and r[2] < r[3]]
print('violations (k_ub < true min, impossible):', len(bad))
