"""Independent synthetic checks; no public-data cases. Run with analysis checkout on PYTHONPATH."""
import argparse

import numpy as np
from scipy.stats import norm
from sklearn.ensemble import RandomForestClassifier

from game import exhaustive, tree_arrays, tree_exact
from policies import FLOOR, membership_verifier


def direct_membership(pairs, alpha):
    p, d = pairs.shape
    mean = pairs.mean(axis=0)
    order = np.lexsort((np.arange(d), -np.abs(mean)))
    x = np.abs(mean[order])
    var = np.maximum(pairs.var(axis=0, ddof=1)[order] / p, FLOOR**2)
    for i in range(3):
        for j in range(3, d):
            location = (x[i] * var[j] + x[j] * var[i]) / (var[i] + var[j])
            scale = var[i] / np.sqrt(var[i] + var[j])
            cut = max([location] + [x[k] for k in range(3, d) if k != j])
            logp = norm.logsf((x[i] - location) / scale) - norm.logsf((cut - location) / scale)
            if not np.isfinite(logp) or logp >= np.log(alpha):
                return False
    return True


def check_membership():
    rng = np.random.default_rng(12)
    counts = {False: 0, True: 0}
    for p in (2, 8, 24):
        for d in (4, 10, 20):
            for _ in range(100):
                pair = rng.normal(size=(p, d)) * 10**rng.uniform(-15, 2, d)
                pair += rng.normal(size=d) * rng.uniform(0, 3)
                pair -= pair.mean(axis=1, keepdims=True)
                got = membership_verifier(pair, .1)
                assert got == direct_membership(pair, .1)
                counts[got] += 1
    print('Synthetic Procedure 2 adaptation checks, agreement for rejects / accepts:', counts)


def check_float32_split(expect_fixed=False):
    clf = RandomForestClassifier(n_estimators=1, bootstrap=False, max_depth=1, random_state=0)
    clf.fit([[0.], [2.]], [0, 1])
    assert clf.estimators_[0].tree_.threshold[0] == 1.
    x, bg = np.array([np.nextafter(1., 2.)]), np.array([[0.]])
    reference, _ = exhaustive(clf, 'rf', x, bg)
    got = tree_exact(tree_arrays(clf, 'rf'), x, bg)
    assert reference[0] == 0.
    print('Synthetic float32 split-boundary case, grouped / exhaustive:', got, reference)
    if expect_fixed:
        np.testing.assert_array_equal(got, reference)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect-fixed', action='store_true', help='Assert grouped agreement after input-coercion fix.')
    args = parser.parse_args()
    check_membership()
    check_float32_split(expect_fixed=args.expect_fixed)
