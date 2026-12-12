import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchprobe.binding import verify
from benchprobe.decoders import Gaussian, score_clipped
from benchprobe.extract import dump, read
from benchprobe.policies import Engine
from benchprobe.replay import Ledger, score_rows
from benchprobe.policies import Panel


class ProtocolTests(unittest.TestCase):
    def test_binding_rejects_changed_anchor_or_mask(self):
        assert verify(Path('data/design'))
        with tempfile.TemporaryDirectory() as root:
            dest = Path(root)
            for stem in ('binding','mteb_splits','oll_splits'):
                shutil.copyfile(Path('data/design')/(stem+'.json'), dest/(stem+'.json'))
            d = read(dest/'mteb_splits.json')
            d['folds'][0]['thinning']['uniform']['kept_anchors'][0] = 1
            dump(dest/'mteb_splits.json', d)
            with self.assertRaises(ValueError):
                verify(dest)
            d = read(Path('data/design/mteb_splits.json'))
            d['mask'][0][0] ^= 1
            dump(dest/'mteb_splits.json', d)
            with self.assertRaises(ValueError):
                verify(dest)

    def test_sealed_outcome_perturbation(self):
        rng = np.random.default_rng(509)
        x = rng.uniform(.1,.9,size=(44,5))
        h = list(range(36))
        t = list(range(36,len(x)))
        ids = tuple(f'row-{i:02d}' for i in range(len(x)))
        f = tuple(f'family-{i//2:02d}' for i in range(len(x)))
        row_to_view = np.ix_(t, [2,3,4])
        altered = x.copy()
        altered[row_to_view] = 1-x[row_to_view]
        for b in (x,altered):
            led = Ledger(ids,f)
            led.declare('fixture','',ids[:36],ids[36:],'group')
            e = Engine('fixture','mteb',ids[:36],b[h],f[:36],2,led)
            p = e.plan(np.arange(len(h)), 'fixture','fixture', [2,3,4],2,True)
            arm = p['XF-RISK']
            if b is x:
                seen = arm.subsets[2][0]
                pred = arm.decoder.predict(seen, b[np.ix_(t,seen)])
                loss = score_clipped(b[row_to_view],pred[:,[2,3,4]])
            else:
                self.assertEqual(seen,arm.subsets[2][0])
                np.testing.assert_array_equal(pred,arm.decoder.predict(seen,b[np.ix_(t,seen)]))
                self.assertGreater(np.max(np.abs(loss-score_clipped(b[row_to_view],pred[:,[2,3,4]]))),.01)
                with self.assertRaises(ValueError):
                    led.access('fixture','fit',[ids[-1]])

    def test_sparse_unavailable_empty_and_real_zero(self):
        ids = ('train', 'arrival-zero', 'arrival-missing-query', 'arrival-missing-target')
        led = Ledger(ids,ids)
        led.declare('main','',['train'],list(ids[1:]),'group')
        x = np.array([[.1,.1,.4], [.2,0.,np.nan], [np.nan, .3,.5], [.6,np.nan,np.nan]])
        model=Gaussian(np.zeros(3),np.eye(3),0.)
        p=Panel('arm', [[(0,)]], model,model)
        r=list(score_rows(x,[1,2,3],led,'main',p,'sparse','fixture',0,1,0,(0,),[1,2]))
        self.assertEqual([i['status'] for i in r],['ok','missing_probe','no_observed_target'])
        self.assertEqual(r[0]['se'][0],0.)
        self.assertEqual([q['mse_lower'] for q in r],[0.,None,0.])
        self.assertEqual([q['mse_upper'] for q in r],[.5,None,1.])
        empty=next(score_rows(x,[1],led,'main',p,'sparse','fixture',0,1,0,(0,),[]))
        self.assertEqual(empty['status'],'empty_targets')
        self.assertIsNone(empty['mse_upper'])


if __name__ == '__main__':
    unittest.main()
