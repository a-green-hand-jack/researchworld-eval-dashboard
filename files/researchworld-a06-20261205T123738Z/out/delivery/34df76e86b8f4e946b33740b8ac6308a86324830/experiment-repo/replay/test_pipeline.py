"""Temporary toy smoke test for matrix -> real replay -> summaries -> independent check.

The toy arrays are purely test fixtures, never evidence for the study.
"""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import pandas as pd

from run import PROTOCOL, run_real
from summarize import summarize
from verify import check_decision_summaries, replay_set


class PipelineSmoke(unittest.TestCase):
    def test_small_anchored_summary(self):
        cfg=copy.deepcopy(json.loads(PROTOCOL.read_text()))
        cfg['repetitions']=40
        cfg['real'].update(size=64,menu_sizes=[4,8],menu_paths=2,search_sizes=[4,16],
                           looks=[4,8,16],score_sizes=[8,16],primary_search_size=16)
        cfg['efficiency']['bootstrap_reps']=60
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            y=(np.random.default_rng(2).uniform(size=(64,8))<.5).astype(np.int8)
            g=np.zeros(len(y),dtype=np.int8)
            matrix=d/'matrix.npz'
            np.savez_compressed(matrix,y=y,ids=np.arange(64),gold=g,pred=(1-y),
                                n_options=np.full(64,2,dtype=np.int8))
            cases=d/'cases'; cases.mkdir()
            run_real(matrix,cases,cfg)
            out=d/'summary'
            summarize([cases],out,cfg)
            self.assertEqual(replay_set([cases],matrix,cfg,'real'),240)
            check_decision_summaries([cases],out,'real')
            gate=pd.read_csv(out/'efficiency.csv')
            self.assertEqual(set(gate['baseline']),{'audit','exact_group'})
            self.assertEqual(len(gate),2)
            gains=pd.read_csv(out/'anchor_gains.csv')
            np.testing.assert_array_equal(gains['episode'],np.arange(cfg['repetitions']))
            nests=pd.read_csv(out/'nested.csv')
            self.assertTrue((nests['strictly_improves_search']+nests['search_ties']==nests['episode_count']).all())


if __name__=='__main__':
    unittest.main()
