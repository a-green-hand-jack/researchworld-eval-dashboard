"""Run the full analysis for one leaderboard id and write results/boards/<id>/ (CSV + meta.json).
usage: python run_board.py <board_id> [--B 100] [--R 100] [--S 200]
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"   # one BLAS thread per process; parallelism is across leaderboards
import argparse, json, sys, time, platform
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt, analysis as an, leaderboards as L

OUT = os.environ.get('BT_RESULTS', '/work/results/boards')


def run(bid, B=100, Rr=100, S=200, out=OUT, R=10):
    t0 = time.time()
    board, lam, cl, meta = L.get_board(bid)
    d = os.path.join(out, bid.replace('/', '_'))
    os.makedirs(d, exist_ok=True)
    w = bt.fit(board, lam=lam)
    o = bt.ranking(w, board.M)
    Hinv = np.linalg.inv(bt.hessian(board, w, lam=lam))
    orig = an.analyze_board(board, lam=lam, w=w, R=R)
    orig['board'] = bid
    orig['name_i'] = [board.names[i] for i in orig.i]; orig['name_j'] = [board.names[j] for j in orig.j]
    orig.to_csv(f'{d}/orig.csv', index=False)
    # leaderboard table
    Cc = np.eye(board.M) - 1.0 / board.M   # se of theta_i - mean(theta): the ridge-unidentified common level cancels
    se = np.sqrt(np.einsum('ik,kl,il->i', np.pad(Cc, ((0, 0), (0, board.P - board.M))), Hinv, np.pad(Cc, ((0, 0), (0, board.P - board.M)))))
    pd.DataFrame(dict(rank=np.arange(1, board.M + 1), model=[board.names[i] for i in o], theta=w[o], se=se[o],
                      n_cmp=[board.C[(board.A == i) | (board.B == i)].sum() for i in o])).to_csv(f'{d}/leaderboard.csv', index=False)
    if Rr > 0:
        rb = an.random_baseline(board, orig, lam, np.random.default_rng(an.seed_seq(bid, 'random')), R=Rr)
        rb['board'] = bid; rb.to_csv(f'{d}/random_baseline.csv', index=False)
    if B > 0:
        att, sw, tau, theta = an.bootstrap(board, lam, B, bid, R=R, cluster=cl)
        att['board'] = bid; att.to_csv(f'{d}/boot_attacks.csv', index=False)
        sw['board'] = bid; sw.to_csv(f'{d}/boot_swaps.csv', index=False)
        tau['board'] = bid; tau.to_csv(f'{d}/boot_tau.csv', index=False)
        # bootstrap SD of the adjacent-pair gaps (fixed-name) for z calibration
        np.save(f'{d}/boot_theta.npy', theta)
    if S > 0:
        sp = an.split_half(board, lam, bid, S=S)
        sp['board'] = bid; sp.to_csv(f'{d}/split_half.csv', index=False)
    mm = dict(id=bid, design=meta['design'], n=board.n, M=board.M, T=int(board.T), lam=lam, cluster_bootstrap=cl, B=B, random_reps=Rr, split_reps=S,
              R=R, code_rev=an.code_rev(), board_hash=an.board_hash(board), seed_scheme='SeedSequence([crc32(board_id), crc32(purpose), rep])',
              wall_s=round(time.time() - t0, 1), python=platform.python_version(), numpy=np.__version__, names=board.names, n_unique_names=len(board.names))
    json.dump(mm, open(f'{d}/meta.json', 'w'), indent=1)
    return mm


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bid'); ap.add_argument('--B', type=int, default=100); ap.add_argument('--R', type=int, default=100); ap.add_argument('--S', type=int, default=200)
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()
    m = run(a.bid, a.B, a.R, a.S, a.out)
    print(a.bid, 'done in', m['wall_s'], 's')
