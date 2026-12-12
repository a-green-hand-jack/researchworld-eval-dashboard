"""Independent check of selected PR #6 paper claims from delivered per-case archives.

Run: python reviews/audit_release6.py /path/to/paper-repo/analysis/results
Requires numpy, pandas, pyarrow and scipy (the study pins their versions).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom


results = Path(sys.argv[1])
trials, outcomes, literature = (
    pd.read_parquet(results / f"{name}.parquet")
    for name in ("trials", "outcomes", "literature_outcomes")
)
keys = ["graph_id", "design", "rep"]
for frame, n, by_case in ((trials, 76000, False), (outcomes, 912000, True),
                          (literature, 480000, True)):
    assert len(frame) == n
    assert not frame.duplicated(keys + (["mechanism", "rho"] if by_case else [])).any()
    assert frame.groupby(["graph_id", "design"]).size().eq(4800 if by_case else 400).all()


def query(frame, graph_ids, design, mechanism=None, rho=0.):
    frame = frame[frame.graph_id.isin(graph_ids) & (frame.design == design)]
    if mechanism is not None:
        frame = frame[(frame.mechanism == mechanism) & (frame.rho == rho)]
    return frame.set_index(["graph_id", "rep"]).sort_index()


def error(frame, method):
    return frame[f"estimate_{method}"].astype(float) - frame.truth


def show_delta(label, x1, x0):
    assert x1.index.equals(x0.index)
    ok = x1.notna() & x0.notna()
    x1, x0 = x1[ok], x0[ok]
    loss1, loss0 = x1**2, x0**2
    r1, r0 = np.sqrt([loss1.mean(), loss0.mean()])
    v = loss1 / (2*r1) - loss0 / (2*r0)
    # All of the focal pair comparisons below are complete, with graphs fixed.
    assert ok.all()
    by_graph = v.groupby(level="graph_id")
    se = np.sqrt((by_graph.var() * by_graph.size()).sum()) / len(v)
    diff = r1 - r0
    print(f"{label}: {len(v)} paired; RMSE {r1:.4f} vs {r0:.4f}; "
          f"delta={diff:.4f} [{diff-1.96*se:.4f},{diff+1.96*se:.4f}]")
    return diff


dense = [15, 16, 17]
linear, tail = [query(outcomes, dense, "individual", m) for m in ("linear", "tail")]
assert query(trials, dense, "individual").blind.sum() == len(linear) == 1200
assert np.all(tail.truth - linear.truth == 1.)
cols = [c for c in linear if c.startswith(("estimate_", "cv_")) and c != "estimate_oracle"]
pd.testing.assert_frame_equal(linear[cols], tail[cols])
assert round(error(linear, "linear").mean(), 3) == -.002
assert round(error(tail, "linear").mean(), 3) == -1.002
lb = 1 - 2*4096*binom.cdf(31, 128, .5)
assert lb > .99998
print(f"Twins: {len(linear)} blind paired draws; analytic probability lower bound {lb:.12f}")

for ids in ([9, 10, 11], dense):
    t = query(trials, ids, "individual")
    d = query(outcomes, ids, "individual", "cubic")
    print(f"Regular graph ids {ids}: mean kappa {t.kappa_linear.mean():.5f}; "
          f"median dose endpoints {t.s_min.median():.4f}, {t.s_max.median():.4f}")
    show_delta("correct-form cubic vs linear", error(d, "cubic"), error(d, "linear"))
    d = query(outcomes, ids, "individual", "two_hop")
    assert np.max(np.abs(d.conditional_bias_two_hop)) < 1e-6
    show_delta("correct two-step vs one-hop", error(d, "two_hop"), error(d, "linear"))

for ids in ([30, 31, 32], [12, 13, 14], [36], [37]):
    for rho in (0., .5):
        a, b = [query(outcomes, ids, name, "cubic", rho)
                for name in ("aligned20", "shuffled20")]
        show_delta(f"aligned minus shuffled: graphs {ids}, rho={rho}",
                   error(a, "linear"), error(b, "linear"))

for ids, mechanism, method in ((dense, "linear", "chin_fraction"),
                               ([36], "two_hop", "post_refex"),
                               ([37], "two_hop", "post_refex")):
    a = query(literature, ids, "individual", mechanism)
    b = query(outcomes, ids, "individual", mechanism)
    show_delta(f"literature {method} vs pooled OLS on {ids}", error(a, method), error(b, "linear"))

stanford = query(trials, [37], "individual")
assert ((stanford.exact_on_n > 0) & (stanford.exact_off_n > 0)).sum() == 400
print("Stanford3 cubic individual empirical HT RMSE:",
      np.sqrt(np.mean(error(query(outcomes, [37], "individual", "cubic"), "ht_exact")**2)))
