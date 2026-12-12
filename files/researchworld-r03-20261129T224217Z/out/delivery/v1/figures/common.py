"""Readers for experiment-repo result files (tidy CSV with '#' header lines). Plot only; never recompute."""
import os
import pandas as pd

_here = os.path.dirname(os.path.abspath(__file__))
# paper-repo layout: results/ next to figures/; in figtab-repo's own clone: a sibling experiment-repo clone
RESULTS = os.environ.get("RESULTS_DIR") or next(
    p for p in [os.path.join(_here, "..", "results"), os.path.join(_here, "..", "..", "experiment-repo", "results")] if os.path.isdir(p))


def read(name):
    d = pd.read_csv(os.path.join(RESULTS, name), comment="#")
    # MTEB B k-curves: the all-available-at-k rows of curves.csv / cost_curves.csv have a test set that shrinks with k
    # (a model needs k observed benchmarks); every figure uses the common-test-set rows (223 models, same at every k).
    common_file = name.replace(".csv", "_B_common.csv")
    if name in ("curves.csv", "cost_curves.csv") and os.path.exists(os.path.join(RESULTS, common_file)):
        b = pd.read_csv(os.path.join(RESULTS, common_file), comment="#")
        d = pd.concat([d[~((d.matrix == "mteb") & (d.setting == "B"))], b], ignore_index=True)
    return d


def provenance(name):
    """The '#' header of a result file, for the generator's log line."""
    with open(os.path.join(RESULTS, name)) as f:
        return [l[2:].rstrip() for l in f if l.startswith("#")]


def last_full_k(matrix, setting, split_type="random"):
    """Largest k at which at least 95% of the test models are still scored (curves.csv n_test_models); None if all k qualify.
    On the sparse matrix B a model needs k observed benchmarks, so the test set shrinks for large k and the curve is not like for like."""
    c = read("curves.csv")
    c = c[(c.matrix == matrix) & (c.setting == setting) & (c.split_type == split_type) & (c.metric == "rmse") & (c.k > 0) & (c.selector != "all")]
    n = c.groupby("k").n_test_models.max()
    bad = n[n < 0.95 * n.max()]
    return None if bad.empty else int(n[n.index < bad.index.min()].index.max())
