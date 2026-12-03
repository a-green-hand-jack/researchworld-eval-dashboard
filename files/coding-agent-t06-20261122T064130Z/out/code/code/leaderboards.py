"""Registry of leaderboards (board ids) -> Board objects."""
import functools, re, numpy as np, pandas as pd
import bt, data

JUDGES = ['Qwen2-72B-Instruct', 'Meta-Llama-3-70B-Instruct', 'Athene-70B', 'Mistral-7B-Instruct-v0.2']
SIX = {'gpt-4-0314': 'gpt-4', 'claude-1': 'claude-v1', 'gpt-3.5-turbo-0314': 'gpt-3.5-turbo', 'vicuna-13b': 'vicuna-13b',
       'alpaca-13b': 'alpaca-13b', 'llama-13b': 'llama-13b', 'vicuna-13b-v1.2': 'vicuna-13b'}


@functools.lru_cache(maxsize=None)
def _load(name):
    if name == 'arena55k': return data.arena55k()
    if name == 'arena140k': return data.arena140k()
    if name == 'webdev': return data.webdev()
    if name == 'judges': return data.arena55k_judges()
    if name == 'mtb_human': return data.mtbench('human')
    if name == 'mtb_gpt4': return data.mtbench('gpt4')
    if name == 'nba': return data.nba()
    raise KeyError(name)


def _mk(df, lam=1e-3, **kw):
    b = bt.board_from_comparisons(df, **kw)
    return b


def get_board(bid):
    """Returns (board, lam, cluster_bootstrap_flag, meta). Variants: '@noties', '@lam0.1', '@home' (NBA)."""
    base, *variants = bid.split('@')
    lam = 1e-3; drop_ties = False; gamma = False
    for v in variants:
        if v == 'noties': drop_ties = True
        elif v.startswith('lam'): lam = float(v[3:])
        elif v == 'home': gamma = True
        else: raise KeyError(v)
    meta = dict(id=bid, design=None)
    m = re.match(r'^(arena55k|mtb_human|mtb_gpt4|arena6)_n(\d+)_s(\d+)$', base)
    if m:   # random subsample (without replacement) of a base board's comparisons
        src, n, s = m.group(1), int(m.group(2)), int(m.group(3))
        df = _raw_df(src)
        rng = np.random.default_rng(np.random.SeedSequence([sum(map(ord, src)), n, s]))
        df = df.iloc[np.sort(rng.choice(len(df), size=min(n, len(df)), replace=False))]
        names = sorted(set(df.a) | set(df.b)) if src != 'arena55k' else sorted(set(_load('arena55k').a) | set(_load('arena55k').b))
        return _mk(df, drop_ties=drop_ties, names=names), lam, False, dict(id=bid, design=src)
    cl = False
    if base == 'nba_all' or base.startswith('nba_'):
        df = _load('nba')
        if base != 'nba_all':
            df = df[df.season == int(base[4:])]
        names = sorted(set(df.a) | set(df.b))
        b = _mk(df, h_col='home', use_gamma=gamma, drop_ties=drop_ties, names=names)
        return b, lam, False, dict(id=bid, design='sports')
    df = _raw_df(base)
    if base.startswith('mtb_'):   # question-level dependence (80 questions x 2 turns, repeated judgments)
        cl = True
    names = sorted(set(df.a) | set(df.b))
    b = _mk(df, drop_ties=drop_ties, names=names, cluster_col='cluster' if cl else None)
    design = {'arena55k': 'crowd', 'arena140k': 'crowd', 'webdev': 'crowd', 'arena6': 'crowd', 'mtb_human': 'expert', 'mtb_gpt4': 'model judge', 'arena50k_human': 'crowd'}.get(base, 'model judge' if base.startswith('arena50k_') else None)
    return b, lam, cl, dict(id=bid, design=design)


def _raw_df(base):
    if base in ('arena55k', 'arena140k', 'webdev', 'mtb_human', 'mtb_gpt4'):
        return _load(base)
    if base == 'arena6':
        d = _load('arena55k')
        s = d[d.a.isin(SIX) & d.b.isin(SIX)].copy()
        s['a'] = s.a.map(SIX); s['b'] = s.b.map(SIX)
        return s[s.a != s.b]
    if base.startswith('mtb6_'):
        d = _load(base[5:] if base[5:] in ('mtb_human', 'mtb_gpt4') else 'mtb_' + base[5:]).copy()
        d['a'] = d.a.replace(SIX); d['b'] = d.b.replace(SIX)
        return d
    if base.startswith('arena50k_'):
        j = _load('judges')
        col = 'y_human' if base == 'arena50k_human' else 'y_' + base[len('arena50k_'):]
        return pd.DataFrame(dict(a=j.a, b=j.b, y=j[col]))
    raise KeyError(base)
