import unittest
import numpy as np
from summarize import own_contrast

class SummaryChecks(unittest.TestCase):
    def test_zero_success_keeps_success_difference(self):
        a=np.full(4,np.nan); b=np.array([1.,2.,3.,4.]); x=np.ones(4)
        d=own_contrast(a,b,x,x,x,x,np.arange(4))
        self.assertEqual(d[0],-1.); self.assertTrue(np.isnan(d[1:]).all())
    def test_both_valid_compares_separate_denominators(self):
        a=np.array([1.,np.nan,3.,4.]); b=np.array([2.,2.,np.nan,4.]); x=np.ones(4)
        d=own_contrast(a,b,x,x,x,x,np.arange(4))
        self.assertEqual(d[0],0.); self.assertAlmostEqual(d[1],(1+9+16)/3-(4+4+16)/3)

if __name__=='__main__': unittest.main()
