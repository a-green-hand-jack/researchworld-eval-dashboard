"""Named datasets / subsets used by the experiments."""
import numpy as np
from . import data

_cache = {}


def _base(name):
    import os, pickle
    if name not in _cache:
        pk = os.path.join(os.environ.get("FLIP_CACHE", "votes_cache"), name + ".pkl")
        if os.path.exists(pk):
            with open(pk, "rb") as f:
                _cache[name] = pickle.load(f)
            return _cache[name]
        _cache[name] = dict(arena55k=data.load_arena55k, arena140k=data.load_arena140k,
                            mt_human=data.load_mt_human, mt_gpt4=data.load_mt_gpt4,
                            nba=data.load_nba)[name]()
    return _cache[name]


MIN_VOTES = {"arena140k": 100}  # eligibility rule: a model is listed only with >= 100 votes (Arena-55k already satisfies it)


def get(name):
    """A dataset name may end in '+notie' (E8: tie votes dropped before everything else)."""
    name, _, flag = name.partition("+")
    v = _get(name)
    if flag == "notie":
        v = v.subset(v.code != 2, name + "+notie")
    m = MIN_VOTES.get(name.partition(":")[0])
    return v.min_votes(m) if m else v


def get_unfiltered(name):
    return _get(name)


def _get(name):
    """name examples: arena55k, arena140k, arena140k:en, mt_human, mt_human:t1, mt_human:cat=math,
    mt_gpt4:t2, nba:1990-1990 (season year_id range, inclusive; year_id is the season's end year)."""
    base, _, sub = name.partition(":")
    v = _base({"mt_human": "mt_human", "mt_gpt4": "mt_gpt4"}.get(base, base))
    if not sub:
        return v
    if base.startswith("mt"):
        if sub in ("t1", "t2"):
            return v.subset((v.meta.turn == int(sub[1])).values, name)
        if sub.startswith("cat="):
            return v.subset((v.meta.category == sub[4:]).values, name)
    if base == "arena140k" and sub in ("en", "nonen"):
        m = (v.meta.language == "en").values
        return v.subset(m if sub == "en" else ~m, name)
    if base == "nba":
        a, b = sub.split("-")
        y = v.meta.year.values
        return v.subset((y >= int(a)) & (y <= int(b)), name)
    raise KeyError(name)
