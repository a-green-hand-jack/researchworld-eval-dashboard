"""Inject staged failures without mutating completed results or their producer inputs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from auditstudy.data import verify,DATA
from auditstudy.run import validate_shard

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('results',type=Path);p.add_argument('config',type=Path)
    a=p.parse_args()
    cfg=json.loads(a.config.read_text()); f=a.results/'S-CANCEL-500'/'000000-000256.npz'
    params=('S-CANCEL-500',0,256,cfg['fingerprint'],5000,500)
    with validate_shard(f,*params) as z:
        original={k:z[k] for k in z.files}
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp);trials={}
        for bug in ('missing_companion','unexpected_draw_same_count','stale_fingerprint','truncated_npz'):
            mutant=original.copy(); path=tmp/f'{bug}.npz'
            if bug=='missing_companion':
                mutant.pop('cover')
            elif bug=='unexpected_draw_same_count':
                mutant['rep']=np.r_[original['rep'][:-1],4000]
            elif bug=='stale_fingerprint':
                mutant['fingerprint']=np.array('0'*64)
            if bug=='truncated_npz': path.write_bytes(f.read_bytes()[:1031])
            else: np.savez_compressed(path,**mutant)
            try:
                with validate_shard(path,*params):
                    raise RuntimeError(f'{bug}: malformed artifact accepted')
            except (AssertionError,ValueError,OSError,KeyError) as e:
                trials[bug]=type(e).__name__
            except Exception as e:
                if type(e).__name__!='BadZipFile': raise
                trials[bug]=type(e).__name__
        for bug in ['missing_input','altered_input']:
            path=tmp/f'{bug}.npz'
            if bug=='altered_input': path.write_bytes(b'not the forest asset')
            try:
                verify(path,DATA['forest'][2])
            except (FileNotFoundError,ValueError) as e:
                trials[bug]=type(e).__name__
            else:
                raise RuntimeError(f'{bug}: malformed input accepted')
        # Staged corruption cannot alter the original completed shard.
        with validate_shard(f,*params):
            pass
    print(json.dumps(trials,indent=2))
