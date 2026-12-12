"""Shared helpers for the secondary experiments (task-count scaling, score noise, independence null)."""
import numpy as np
from core import *

def rule_set(S, neval=None, with_weighted=False):
    """label -> (core rule, weights) for a leaderboard S (weights depend on S through the per-task std)."""
    r = {"mean": ("mean", None), "geo": ("geo", None), "min": ("min", None), "median": ("median", None),
         "borda": ("borda", None), "wins": ("wins", None), "condorcet": ("condorcet", None)}
    if with_weighted:
        r["zmean"] = ("mean", 1 / np.maximum(S.std(0), 1e-9))
        if neval is not None: r["pooled"] = ("mean", np.asarray(neval, float))
    return r

def costs_for_positions(S, rules, positions=range(1, 10), cap=100.0, time_limit=30, labels=None):
    """for each rule, the targets at 0-based positions `positions` of that rule's ranking (position 0 = winner).
    returns list of dict(rule, pos, target, cost, min_breadth, feasible)."""
    out = []
    PF = borda_points(S)
    for label, (rule, w) in rules.items():
        if labels is not None and label not in labels: continue
        sc = ranking_scores(S, rule, w)
        order = np.argsort(-sc, kind="stable")
        for pos in positions:
            t = int(order[pos])
            kw = {"time_limit": time_limit} if rule in ("borda", "wins", "condorcet") else {}
            p = solve(S, t, rule, cap=cap, w=w, **kw)
            if p.feasible: assert verify(S, t, p, rule, w, cap, PF), (label, t)
            kb = min_breadth(S, t, rule, cap, w) if p.feasible else INF
            out.append(dict(rule=label, pos=pos, target=t, cost=p.cost, min_breadth=kb, feasible=p.feasible,
                            unsolved=("UNSOLVED" in p.note)))
    return out
