"""Worst-case perturbations of comparison data and their budgets.

A perturbation touches individual comparisons: 'delete' removes them (P1),
'relabel' changes their outcome to another admissible level (P2), 'inject' adds new comparisons (P3; flip objective only, each added comparison counts once).  Because the
MLE depends on the data only through (n_c, S_c) per class, comparisons of the
same class and level are interchangeable, so the search is over *counts* of
(class, from-level -> to-level) transitions; each touched comparison is counted
once (k = number of comparisons touched).

Objective phi(state): 'flip' -> gap = v.beta (conclusion "i above j" is
overturned when phi <= 0);  'unsig' -> z = gap / SE(gap) with the sandwich (robust)
SE of the fitted model (conclusion "i significantly above j" is
overturned when z <= 1.96).

Search = greedy with exact refits (the reported k* is an upper bound on the
true minimum):
  1. rank candidate transitions by first-order effect on phi (influence);
  2. refit the L best exactly with a chunk of m units (warm-started Newton) and
     keep the one with the largest exact reduction per unit;
  3. when phi crosses the threshold, binary-search the size of the last chunk;
  4. prune: shrink each used transition as far as the flip survives.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .bt import Design, fit, fisher_pinv, sigmoid, contrast, covariances

Z_CRIT = 1.96
FLIP_EPS = 1e-6  # gap <= eps counts as overturned (an exact tie is not "i above j")


@dataclass
class State:
    des: Design
    cnt0: np.ndarray         # original counts (C x L)

    def __post_init__(self):
        self.L = self.cnt0.shape[1]


def transitions(L: int, family: str):
    """List of (from_level, to_level); to_level = -1 means delete."""
    if family == "delete":
        return [(l, -1) for l in range(L)]
    if family == "inject":                 # P3: add a new comparison at level `to` (from_level = -1)
        return [(-1, m) for m in range(L)]
    return [(l, m) for l in range(L) for m in range(L) if m != l]


def apply(cnt, rem, c, fr, to, m):
    if fr >= 0:
        cnt[c, fr] -= m
        rem[c, fr] -= m
    if to >= 0:
        cnt[c, to] += m


def _ns(des, cnt):
    return cnt.sum(1), cnt @ des.levels


def phi_of(des, cnt, beta0, v, objective):
    """Refit and return (phi, beta, ok)."""
    n, S = _ns(des, cnt)
    beta, ok = fit(des, n, S, beta0)
    if not ok:
        return np.inf, beta, False
    gap = float(v @ beta)
    if objective == "flip":
        return gap, beta, True
    _, V, _ = covariances(des, beta, cnt)
    if V is None:
        return np.inf, beta, False
    se = float(np.sqrt(v @ V @ v))
    return gap / se, beta, True


@dataclass
class Result:
    status: str                  # 'flipped' | 'censored' | 'trivial' (already not holding) | 'illposed'
    k: int | None                # budget found (upper bound on the minimum) if flipped
    k_greedy: int | None         # before pruning
    phi0: float
    phi_final: float
    kcap: int
    n_illposed: int = 0          # candidate refits rejected as ill-posed
    plan: list = field(default_factory=list)   # [(class, from, to, m)]
    n_refits: int = 0


def attack(des: Design, cnt0: np.ndarray, i: int, j: int, family: str = "relabel", objective: str = "flip",
           kcap: int = 10 ** 9, L_short: int = 4, frac: float = 0.5, prune: bool = True, beta0=None) -> Result:
    """Smallest found number of touched comparisons that overturns the conclusion
    'i above j' (objective 'flip') or 'i significantly above j' (objective 'unsig')."""
    assert family != "inject" or objective == "flip", "injection is implemented for the flip objective only"
    v = contrast(des, i, j)
    thr = FLIP_EPS if objective == "flip" else Z_CRIT
    n0, S0 = _ns(des, cnt0)
    beta, ok = fit(des, n0, S0, beta0)
    if not ok:
        return Result("illposed", None, None, np.nan, np.nan, kcap)
    phi0, beta, ok = phi_of(des, cnt0, beta, v, objective)
    if phi0 <= thr:
        return Result("trivial", 0, 0, phi0, phi0, kcap)
    trans = transitions(cnt0.shape[1], family)
    lev = des.levels
    cnt = cnt0.copy()
    rem = cnt0.copy()
    plan: dict[tuple, int] = {}
    used = 0
    phi = phi0
    n_ill = 0
    nref = 0
    X = des.X
    Cn = len(cnt0)
    while True:
        n, S = _ns(des, cnt)
        Hp, p = fisher_pinv(des, beta, n)
        if Hp is None:
            break
        g = X @ (Hp @ v)                      # g_c = x_c' H^+ v : effect on gap of a unit score kick in class c
        if objective == "unsig":
            _, V, _ = covariances(des, beta, cnt)
            se2 = float(v @ V @ v)
            gap = float(v @ beta)
            m = (cnt * (lev[None, :] - p[:, None]) ** 2).sum(1)
            M = X.T @ (X * m[:, None])
            g2 = X @ (Hp @ (M @ (Hp @ v)))
        # first-order reduction of phi per touched comparison, for every (class, transition)
        cand = []
        for (fr, to) in trans:
            if fr < 0:
                dS = lev[to]; dn = 1.0
            elif to >= 0:
                dS = lev[to] - lev[fr]; dn = 0.0
            else:
                dS = -lev[fr]; dn = -1.0
            dgap = (dS - dn * p) * g           # vector over classes
            if objective == "flip":
                red = -dgap
            else:
                if to >= 0:
                    dvar = ((lev[to] - p) ** 2 - (lev[fr] - p) ** 2) * g * g
                else:
                    dvar = 2 * p * (1 - p) * g * g2 - (lev[fr] - p) ** 2 * g * g
                red = -(dgap / np.sqrt(se2) - gap * dvar / (2 * se2 ** 1.5))
            if fr >= 0:
                red = np.where(rem[:, fr] > 0, red, -np.inf)
            cand.append(red)
        cand = np.stack(cand)                 # T x C
        order = np.argsort(-cand, axis=None)[:L_short]
        best = None
        for flat in order:
            t, c = divmod(int(flat), Cn)
            r = cand[t, c]
            if not np.isfinite(r) or r <= 0:
                continue
            fr, to = trans[t]
            cap = int(rem[c, fr]) if fr >= 0 else kcap
            m = int(max(1, min(cap, np.floor(frac * (phi - thr) / r))))
            m = min(m, max(1, kcap - used))
            cnt2 = cnt.copy(); rem2 = rem.copy()
            apply(cnt2, rem2, c, fr, to, m)
            phi2, beta2, ok2 = phi_of(des, cnt2, beta, v, objective); nref += 1
            if not ok2:
                n_ill += 1
                # retry with a single unit
                if m > 1:
                    cnt2 = cnt.copy(); rem2 = rem.copy(); m = 1
                    apply(cnt2, rem2, c, fr, to, 1)
                    phi2, beta2, ok2 = phi_of(des, cnt2, beta, v, objective); nref += 1
                if not ok2:
                    continue
            per = (phi - phi2) / m
            if best is None or per > best[0]:
                best = (per, c, fr, to, m, phi2, beta2)
        if best is None or best[0] <= 0:
            break
        per, c, fr, to, m, phi2, beta2 = best
        if phi2 <= thr:
            # binary search the smallest chunk that crosses
            lo, hi = 0, m
            while hi - lo > 1:
                mid = (lo + hi) // 2
                cnt2 = cnt.copy(); rem2 = rem.copy(); apply(cnt2, rem2, c, fr, to, mid)
                ph, _, ok2 = phi_of(des, cnt2, beta, v, objective); nref += 1
                if ok2 and ph <= thr:
                    hi = mid
                else:
                    lo = mid
            m = hi
            apply(cnt, rem, c, fr, to, m)
            plan[(c, fr, to)] = plan.get((c, fr, to), 0) + m
            used += m
            phi, beta, _ = phi_of(des, cnt, beta, v, objective); nref += 1
            break
        apply(cnt, rem, c, fr, to, m)
        plan[(c, fr, to)] = plan.get((c, fr, to), 0) + m
        used += m
        phi, beta = phi2, beta2
        if used >= kcap:
            break
    if phi > thr:
        return Result("censored", None, None, phi0, phi, kcap, n_ill, [], nref)
    k_greedy = used
    if prune:
        used, plan, nref2 = _prune(des, cnt0, plan, v, objective, thr, beta)
        nref += nref2
    return Result("flipped", used, k_greedy, phi0, phi, kcap, n_ill, [(c, f, t, m) for (c, f, t), m in plan.items() if m > 0], nref)


def _eval_plan(des, cnt0, plan, v, objective, beta0):
    cnt = cnt0.copy()
    for (c, fr, to), m in plan.items():
        if m > 0:
            if fr >= 0:
                cnt[c, fr] -= m
            if to >= 0:
                cnt[c, to] += m
    ph, _, ok = phi_of(des, cnt, beta0, v, objective)
    return ph, ok


def _prune(des, cnt0, plan, v, objective, thr, beta0, passes: int = 2):
    plan = dict(plan)
    nref = 0
    for _ in range(passes):
        changed = False
        for key in sorted(plan, key=lambda k: plan[k]):
            m = plan[key]
            if m == 0:
                continue
            lo, hi = 0, m          # smallest m' in [0, m] keeping the flip
            while lo < hi:
                mid = (lo + hi) // 2
                trial = dict(plan); trial[key] = mid
                ph, ok = _eval_plan(des, cnt0, trial, v, objective, beta0); nref += 1
                if ok and ph <= thr:
                    hi = mid
                else:
                    lo = mid + 1
            if lo < m:
                plan[key] = lo
                changed = True
        if not changed:
            break
    return sum(plan.values()), plan, nref


# ---------------------------------------------------------------------------
# First-order (AMIP-style) prediction
# ---------------------------------------------------------------------------
def amip(des: Design, cnt0: np.ndarray, i: int, j: int, family: str = "relabel", beta0=None):
    """First-order prediction of the flip budget at the original fit.
    Every comparison gets its linearised effect on gap = beta_i - beta_j for
    its best admissible transition; the k most effective are summed until the
    gap is covered.  Returns dict(k_pred, k_se, gap, se, set_flips) where
    set_flips says whether refitting after applying exactly that set flips the
    conclusion (so k_pred is a valid attack) and k_se = SE / best unit effect."""
    v = contrast(des, i, j)
    n0, S0 = _ns(des, cnt0)
    beta, ok = fit(des, n0, S0, beta0)
    if not ok:
        return None
    Hp, p = fisher_pinv(des, beta, n0)
    _, V, _ = covariances(des, beta, cnt0)
    gap = float(v @ beta); se = float(np.sqrt(v @ V @ v))
    g = des.X @ (Hp @ v)
    lev = des.levels
    L = cnt0.shape[1]
    # best transition per (class, level): largest reduction
    best_red = np.full((len(cnt0), L), -np.inf); best_to = np.zeros((len(cnt0), L), int)
    for fr, to in transitions(L, family):
        if to >= 0:
            dgap = (lev[to] - lev[fr]) * g
        else:
            dgap = (-lev[fr] + p) * g
        red = -dgap
        better = red > best_red[:, fr]
        best_red[:, fr] = np.where(better, red, best_red[:, fr])
        best_to[:, fr] = np.where(better, to, best_to[:, fr])
    cells = [(best_red[c, l], c, l) for c in range(len(cnt0)) for l in range(L) if cnt0[c, l] > 0 and best_red[c, l] > 0]
    cells.sort(reverse=True)
    if not cells:
        return dict(k_pred=None, k_se=None, gap=gap, se=se, set_flips=False)
    k_se = se / cells[0][0]
    acc = 0.0; k = 0; plan = {}
    for red, c, l in cells:
        cap = int(cnt0[c, l])
        need = int(np.ceil((gap - acc) / red))
        take = min(cap, need)
        plan[(c, l, int(best_to[c, l]))] = take
        acc += take * red; k += take
        if acc >= gap:
            break
    if acc < gap:
        return dict(k_pred=None, k_se=k_se, gap=gap, se=se, set_flips=False)
    ph, ok = _eval_plan(des, cnt0, plan, v, "flip", beta)
    return dict(k_pred=k, k_se=k_se, gap=gap, se=se, set_flips=bool(ok and ph <= FLIP_EPS))
