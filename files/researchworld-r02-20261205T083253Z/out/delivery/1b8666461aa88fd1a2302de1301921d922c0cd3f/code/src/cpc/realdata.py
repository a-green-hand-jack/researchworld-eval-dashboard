"""Real-data protocol: repeated random fit/cal/test splits of a finite item set with a FIXED predictor.
Per item and method we keep how often it was covered when in the test part (split-averaged coverage chat_i)."""
import numpy as np
from .methods import default_methods, SplitScore
from .evalm import slice_labels, _qbins
from .simplex import entropy

def run_splits(Yh, Y, n_fit, n_cal, R, alpha, eps=1e-3, seed=0, extra_methods=None, scores=("L2", "TV", "Hel", "KL", "Ait")):
    n = len(Y); lab = slice_labels(Yh)                      # slice ids from yhat of ALL items (terciles / deciles / argmax)
    ms0 = [m for m in default_methods(eps, scores) if m.conformal]
    names = [m.name for m in ms0] + ["split-L2+fit"] + [m.name for m in (extra_methods or [])]
    cover = {k: np.zeros(n) for k in names}; times = np.zeros(n); split_rows = []
    for r in range(R):
        rng = np.random.default_rng(np.random.SeedSequence([seed, r]))
        perm = rng.permutation(n); ifit, ical, ite = perm[:n_fit], perm[n_fit:n_fit + n_cal], perm[n_fit + n_cal:]
        times[ite] += 1
        ms = [m for m in default_methods(eps, scores) if m.conformal]
        ex = SplitScore("L2", eps, name="split-L2+fit")
        allm = ms + [ex] + (extra_methods or [])
        for m in allm:
            m.fit(Yh[ifit], Y[ifit])
            if m is ex: m.calibrate(Yh[np.r_[ical, ifit]], Y[np.r_[ical, ifit]], alpha)
            else: m.calibrate(Yh[ical], Y[ical], alpha)
            c = (m.score(Y[ite], Yh[ite]) <= m.thr(Yh[ite]))
            cover[m.name][ite] += c
            split_rows.append(dict(split=r, method=m.name, cov=float(c.mean()), n_test=len(ite)))
    chat = {k: v / np.maximum(times, 1) for k, v in cover.items()}
    return dict(chat=chat, times=times, labels=lab, split_rows=split_rows)
