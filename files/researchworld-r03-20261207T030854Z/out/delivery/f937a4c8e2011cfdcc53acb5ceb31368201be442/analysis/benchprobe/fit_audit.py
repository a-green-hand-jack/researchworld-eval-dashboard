"""Summarize recorded optimizer diagnostics; no refitting or access to source scores."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from .extract import dump, read
from .fetch import sha256


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    producer = read(a.input / 'producer.json')['fingerprint']
    counts = defaultdict(lambda: defaultdict(int))
    fits = []
    for suite in ('mteb', 'oll'):
        for fold in range(5):
            shard = a.input / f'{suite}-{fold}'
            companion = shard / 'fits.json.gz'
            done = read(shard / 'done.json')
            if done['fingerprint'] != producer or done['files'][companion.name] != sha256(companion):
                raise ValueError(f'Invalid fits log: {companion}')
            with gzip.open(companion, 'rt') as f:
                fit_log = json.load(f)
            outer = f'{suite}/outer{fold}'
            for regime, group in sorted(fit_log.items()):
                for scope, state in sorted(group['decoders'].items()):
                    c = counts[(suite, regime)]
                    c['gaussian_decoder_fits'] += 1
                    c['gaussian_selected_positive_definite_floor_fits'] += int(state['floor_count'] > 0)
                    c['gaussian_default_shrinkage_fits'] += int(not state['tuning_supported'])
                    if 'softimpute' not in state:
                        continue
                    diag = state['softimpute']
                    cap = state['lr_tune_cap_hits']
                    # One low-rank completion per (cap rank, shrinkage fraction, tuning fold).
                    # Different ridge penalty trials then reuse its basis; don't count those again.
                    trials = sum(len(v) for rank in state['lr_tune_completed_ranks'] for v in rank)
                    if not 0 <= cap <= trials:
                        raise ValueError(f'Invalid tuning cap-hit count in {scope}')
                    fits.append(dict(suite=suite, fold=fold, regime=regime, scope=scope,
                                     tuning_completions=trials, tuning_cap_hits=cap,
                                     selected_completion=diag))
                    c['low_rank_tuning_completions'] += trials
                    c['low_rank_tuning_cap_hits'] += cap
                    c['low_rank_selected_completions'] += 1
                    c['low_rank_selected_cap_hits'] += int(not diag['converged'])
                    if scope == outer and regime == 'deploy':
                        c['low_rank_final_deployment_completions'] += 1
                        c['low_rank_final_deployment_cap_hits'] += int(not diag['converged'])
    by_regime = [dict(suite=s, regime=r, **c) for (s, r), c in sorted(counts.items())]
    dump(a.out, dict(producer=producer, by_regime=by_regime, low_rank_fits=fits))


if __name__ == '__main__':
    main()
