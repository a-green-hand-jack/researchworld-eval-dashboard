#!/usr/bin/env python3
"""Read-only cross-repository roster, split and comparator fixture audit.

Pass an experiment-repo checkout. Uses FIXTURE RNG keys only; does not inspect
or create pilot/production shards and does not certify timing or precision.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('producer_checkout', type=Path)
    args = parser.parse_args()
    producer = args.producer_checkout.resolve()
    for var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[var] = '1'
    sys.path.insert(0, str(producer))
    import numpy as np
    from simplexbench import design as d, methods, run

    matrix = json.loads(Path(__file__).with_name('baseline_matrix.json').read_text())
    assert {r['cell'] for r in matrix['runs']} == set(d.SYNTHETIC) | set(d.CIFAR)
    assert all(r['method'] in d.methods(r['cell']) for r in matrix['runs'])
    assert {(r['claim'], r['cell']) for r in matrix['runs'] if r['method'] == 'HX-F2'} == {
        ('C-SHRINK', cell) for cell in d.CHOICE
    }
    real = np.concatenate([a for phase in d.real_splits().values() for a in phase.values()])
    assert np.array_equal(np.sort(real), np.arange(10_000))
    phases = ('pilot', 'confirm', 'fixture')
    stage_seeds = {d.seed(p, c, 0, key) for p in phases for c in d.SYNTHETIC for key in ('cal', 'score-fit')}
    assert len(stage_seeds) == 2 * len(phases) * len(d.SYNTHETIC)
    print('producer', subprocess.check_output(['git', '-C', producer, 'rev-parse', 'HEAD'], text=True).strip())
    print('roster parity', len(matrix['runs']), 'expected rows and', len(d.SYNTHETIC) + len(d.CIFAR), 'cells')
    print('split fixtures', len(real), 'unique real IDs; sampled stage seeds disjoint')

    z, den = methods.transform(30, (6, 24), np.array([5, 20]), np.array([25, 25]), np.array([0, 1]), 20)
    assert z[0] == z[1] and z[0] * 6 == den * 5
    print('right-CDF cross-group exact score tie: passed')
    for cell in (*d.CHOICE, 'D10-P00-N399-INT'):
        md, ar = run.block('fixture', cell, 0)
        assert 'FIXTURE' in md['block']
        for k in range(1, md['d'] + 1):
            full = run.unpack(ar[f'probe_x1_b1_k{k}'], md['methods'], d.probe_n(k, md['d']))
            assert full.shape == (d.N_X, d.probe_n(k, md['d']))
        assert np.array_equal(d.bit(ar['test-i_mask'], 'HX-B'), d.bit(ar['test-i_mask'], 'HX-P'))
        if cell in d.CHOICE:
            for name in ('test-i_mask', 'test-b_mask'):
                for method in ('HX-S', 'HX-P', 'HX-F', 'HX-F2'):
                    assert d.bit(ar[name], method).shape == (d.N_TEST_GROUP,)
            assert md['cutoffs']['HX-F'][0]['q_den'] > 0 and md['cutoffs']['HX-F2'][0]['q_den'] > 0
        print(cell, 'fixture passed;', len(md['methods']), 'methods')


if __name__ == '__main__':
    main()
