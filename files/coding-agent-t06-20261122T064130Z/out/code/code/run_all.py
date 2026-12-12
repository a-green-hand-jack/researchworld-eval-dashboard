"""Launch the full grid with a fixed number of worker processes. usage: python run_all.py [--workers 4] [--only GROUP]"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import argparse, json, sys, time, multiprocessing as mp, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_board, analysis as an

JUDGES = ['Qwen2-72B-Instruct', 'Meta-Llama-3-70B-Instruct', 'Athene-70B', 'Mistral-7B-Instruct-v0.2']
SEASONS = list(range(1947, 2016))


def grid():
    jobs = []   # (group, board_id, B, Rr, S)
    for b in ['arena140k', 'arena55k', 'arena50k_human'] + ['arena50k_' + j for j in JUDGES]:
        jobs.append(('main_crowd_judge', b, 100, 100, 200))
    for b in ['nba_all', 'webdev', 'arena6', 'mtb_human', 'mtb_gpt4']:
        jobs.append(('main_other', b, 100, 100, 200))
    for s in SEASONS:
        jobs.append(('main_nba_seasons', f'nba_{s}', 100, 100, 200))
    # robustness variants
    for b in ['arena55k@noties', 'arena55k@lam0.1', 'arena6@noties', 'arena6@lam0.1', 'mtb_human@noties', 'mtb_human@lam0.1', 'mtb_gpt4@noties',
              'mtb_gpt4@lam0.1', 'nba_all@home', 'nba_2015@home', 'webdev@noties', 'arena50k_human@noties']:
        jobs.append(('variants', b, 50, 20, 50))
    for s in SEASONS:
        if s != 2015:   # nba_2015@home is already in the variants group above (with bootstrap)
            jobs.append(('variants_nba_home', f'nba_{s}@home', 0, 0, 0))
    # size-matched subsamples (replicates play the role of the bootstrap)
    for n in (1000, 3355, 10000):
        for r in range(20):
            jobs.append(('subsample', f'arena55k_n{n}_s{r}', 0, 0, 20))
    for src in ('mtb_human', 'mtb_gpt4'):
        for r in range(20):
            jobs.append(('subsample', f'{src}_n1367_s{r}', 0, 0, 20))
    return jobs


def work(job):
    grp, bid, B, Rr, S = job
    d = os.path.join(run_board.OUT, bid)
    mp_ = os.path.join(d, 'meta.json')
    if os.path.exists(mp_) and json.load(open(mp_)).get('code_rev') == an.code_rev() and json.load(open(mp_)).get('B') == B:
        return bid, 'skipped', 0
    try:
        m = run_board.run(bid, B, Rr, S)
        return bid, 'ok', m['wall_s']
    except Exception:
        return bid, 'FAILED\n' + traceback.format_exc(), 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--workers', type=int, default=4); ap.add_argument('--only', default=None)
    a = ap.parse_args()
    jobs = [j for j in grid() if a.only is None or j[0] == a.only]
    print(len(jobs), 'jobs; code_rev', an.code_rev(), flush=True)
    t0 = time.time()
    with mp.Pool(a.workers) as p:
        for bid, st, w in p.imap_unordered(work, jobs, chunksize=1):
            print('%7.0fs  %-40s %s %s' % (time.time() - t0, bid, st, w), flush=True)
