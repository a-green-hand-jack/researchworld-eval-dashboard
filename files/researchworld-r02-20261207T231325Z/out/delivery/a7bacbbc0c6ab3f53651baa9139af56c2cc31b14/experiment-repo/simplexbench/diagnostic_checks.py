"""Independent fixtures for the conditional count prediction and bounded sensitivity."""
import itertools
import math
import unittest

import numpy as np
from scipy.stats import binom

from .diagnostics import bounded_mean_lower, conditional_event_counts, poisson_binomial_pmf


class DiagnosticTests(unittest.TestCase):
    def test_explicit_heterogeneous_enumeration(self):
        ps = [.002, .04, .16, .5, 0., .93, 1.]
        expected = np.zeros(len(ps)+1)
        for bits in itertools.product((0,1), repeat=len(ps)):
            expected[sum(bits)] += math.prod(p if y else 1-p for y,p in zip(bits,ps))
        np.testing.assert_allclose(poisson_binomial_pmf(ps),expected,rtol=0,atol=1e-14)
        row = conditional_event_counts([1,0,0,0,0,0,1],ps)
        self.assertAlmostEqual(row['tail_below_inclusive'],expected[:3].sum())
        self.assertAlmostEqual(row['tail_above_inclusive'],expected[2:].sum())
        self.assertEqual(row['observed_count'],2)
        self.assertAlmostEqual(row['predicted_count'],sum(ps))

    def test_equal_probabilities_match_binomial(self):
        n,p = 256,.12
        np.testing.assert_allclose(poisson_binomial_pmf([p]*n),binom.pmf(np.arange(n+1),n,p),
                                   rtol=1e-11,atol=1e-15)

    def test_zero_observed_counts_with_tiny_and_heterogeneous_probabilities(self):
        ps = np.linspace(1e-5,1e-4,1280)
        row = conditional_event_counts(np.zeros(len(ps)),ps)
        self.assertAlmostEqual(row['tail_below_inclusive'],math.prod(1-p for p in ps),places=13)
        self.assertEqual((row['observed_count'],row['predictive_count_lower'],row['predictive_count_upper']), (0,0,1))
        self.assertEqual(row['equal_tail_p'],1.)

    def test_bounded_block_inverse(self):
        d = np.r_[np.ones(250),np.full(5,.996),.8]
        alpha = .0125
        lower = bounded_mean_lower(d,alpha)
        z, mu = (1+np.mean(d))/2, (1+lower)/2
        direct = z*math.log(z/mu)+(1-z)*math.log((1-z)/(1-mu))
        self.assertAlmostEqual(len(d)*direct,-math.log(alpha),places=10)
        self.assertLess(lower,np.mean(d))
        self.assertEqual(bounded_mean_lower([-1.,-1.],alpha),-1.)
        self.assertAlmostEqual(bounded_mean_lower([1.]*256,alpha),2*alpha**(1/256)-1)
        with self.assertRaises(ValueError):
            bounded_mean_lower([1.00001],alpha)


if __name__ == '__main__':
    unittest.main(verbosity=2)
