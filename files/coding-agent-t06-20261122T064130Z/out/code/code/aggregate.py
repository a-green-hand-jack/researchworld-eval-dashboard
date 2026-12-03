"""Load all per-board result directories, run assertions, and write tidy aggregate CSVs to results/agg/.
Everything downstream (tables, figures, in-text numbers) reads results/agg/*.csv only."""
import os, sys, json, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RES = os.environ.get('BT_RESULTS', '/work/results/boards')
AGG = os.environ.get('BT_AGG', '/work/results/agg')
OPS = ['drop', 'relabel', 'insert']
TOP1_EVENTS = ['adj1', 'top1v3', 'top1v4', 'top1v5']
MAIN = ['arena55k', 'arena140k', 'webdev', 'arena6', 'mtb_human', 'mtb_gpt4', 'arena50k_human', 'arena50k_Qwen2-72B-Instruct',
        'arena50k_Meta-Llama-3-70B-Instruct', 'arena50k_Athene-70B', 'arena50k_Mistral-7B-Instruct-v0.2', 'nba_all']
DESIGN = {'arena55k': 'crowd', 'arena140k': 'crowd', 'webdev': 'crowd', 'arena6': 'crowd', 'mtb_human': 'expert', 'mtb_gpt4': 'model judge',
          'arena50k_human': 'crowd', 'nba_all': 'sports'}


def design_of(bid):
    base = bid.split('@')[0]
    if base in DESIGN: return DESIGN[base]
    if base.startswith('arena50k_'): return 'model judge'
    if base.startswith('nba_'): return 'sports'
    if base.startswith('arena55k'): return 'crowd'
    if base.startswith('mtb_human'): return 'expert'
    if base.startswith('mtb_gpt4'): return 'model judge'
    return 'unknown'


def read(bid, name):
    p = os.path.join(RES, bid, name)
    return pd.read_csv(p, keep_default_na=False, na_values=['']) if os.path.exists(p) else None


def board_ids():
    return sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(f'{RES}/*/meta.json'))


def load_meta(bid):
    return json.load(open(os.path.join(RES, bid, 'meta.json')))


def z_boot_table(bid):
    """bootstrap SD of the gap between the original-ranking positions r1, r2 (fixed names), from boot_theta."""
    th_p = os.path.join(RES, bid, 'boot_theta.npy')
    o = read(bid, 'orig.csv')
    if not os.path.exists(th_p):
        return None
    th = np.load(th_p)
    d = o[o.op == 'drop'][['event', 'i', 'j', 'gap', 'se_hess']].copy()
    d['sd_boot'] = [np.std(th[:, int(i)] - th[:, int(j)], ddof=1) for i, j in zip(d.i, d.j)]
    d['z_boot'] = d.gap / d.sd_boot
    d['deff'] = d.sd_boot / d.se_hess
    return d[['event', 'sd_boot', 'z_boot', 'deff']]


def main():
    os.makedirs(AGG, exist_ok=True)
    ids = board_ids()
    print(len(ids), 'boards with meta.json')
    metas = pd.DataFrame([{k: v for k, v in load_meta(b).items() if k != 'names'} for b in ids])
    revs = metas.code_rev.unique()
    assert len(revs) == 1, f'mixed code revisions: {revs}'
    metas['design'] = [design_of(b) for b in metas.id]
    metas.to_csv(f'{AGG}/meta_all.csv', index=False)
    orig, rows_boot, swaps, taus, splits, rnd, zt = [], [], [], [], [], [], []
    for b in ids:
        o = read(b, 'orig.csv'); o['board'] = b
        assert not o[['event', 'op']].isna().any().any(), b
        assert len(o) == o.groupby(['event', 'op']).ngroups, f'duplicate cells in {b}'
        assert np.isfinite(o.k_ub).all(), f'unverified attacks in {b}: {(~np.isfinite(o.k_ub)).sum()}'
        assert (o.k_ub >= 1).all() and (o.eps > 0).all() and (o.eps <= 1).all(), b
        z = z_boot_table(b)
        if z is not None:
            o = o.merge(z, on='event', how='left'); zt.append(z.assign(board=b))
        orig.append(o)
        for nm, store in [('boot_attacks.csv', rows_boot), ('boot_swaps.csv', swaps), ('boot_tau.csv', taus), ('split_half.csv', splits), ('random_baseline.csv', rnd)]:
            x = read(b, nm)
            if x is not None:
                x['board'] = b; store.append(x)
        m = load_meta(b)
        if m['B'] > 0:
            ba = read(b, 'boot_attacks.csv')
            assert ba.rep.nunique() == m['B'], f'{b}: {ba.rep.nunique()} reps vs B={m["B"]}'
            assert ba.groupby(['rep', 'event', 'op']).size().max() == 1
            assert np.isfinite(ba.k_ub).all(), f'{b}: infinite k in bootstrap: {(~np.isfinite(ba.k_ub)).sum()}'
    orig = pd.concat(orig, ignore_index=True)
    orig['design'] = [design_of(b) for b in orig.board]
    orig.to_csv(f'{AGG}/orig_all.csv', index=False)
    for nm, store in [('boot_attacks_all', rows_boot), ('boot_swaps_all', swaps), ('boot_tau_all', taus), ('split_half_all', splits), ('random_all', rnd)]:
        if store:
            pd.concat(store, ignore_index=True).to_csv(f'{AGG}/{nm}.csv', index=False)
    print('orig rows', len(orig), 'code_rev', revs[0])
    print('all assertions passed')


if __name__ == '__main__':
    main()
