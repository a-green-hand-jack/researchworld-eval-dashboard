"""Validate raw inference, retaining measured logits and all logical costs."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from prompt import LETTERS, panel, read_split


def read_scores(path):
    f = pd.read_csv(path, dtype={'prediction': str})
    if f.duplicated(['question_id', 'template_id']).any():
        raise ValueError(f'duplicate answer in {path}')
    if not f.n_options.between(2, 10).all():
        raise ValueError(f'option count out of range in {path}')
    logits = f[list(LETTERS)].to_numpy()
    available = np.arange(len(LETTERS))[None, :] < f.n_options.to_numpy()[:, None]
    if not np.isfinite(logits[available]).all() or not np.isnan(logits[~available]).all():
        raise ValueError(f'missing/malformed logits in {path}')
    expected = np.asarray(list(LETTERS))[np.argmax(np.where(available, logits, -np.inf), axis=1)]
    if not np.array_equal(expected, f.prediction):
        raise ValueError(f'argmax mismatch in {path}')
    return f


def check_grid(f, ids, templates, option_count):
    grid = pd.MultiIndex.from_product([ids, range(templates)], names=['question_id', 'template_id'])
    f = f.set_index(list(grid.names)).sort_index()
    if not f.index.is_unique or len(f) != len(grid) or not f.index.equals(grid.sort_values()):
        raise ValueError('not exactly the declared question×template grid')
    f = f.loc[grid]
    if not np.array_equal(f.n_options, np.repeat(option_count, templates)):
        raise ValueError('option count or ordering mismatch')
    return f


def telemetry(directory):
    good, failed = [], []
    for path in sorted(directory.glob('*.try*.log')):
        text = path.read_text()
        measurement = [line for line in text.splitlines() if line.startswith('MEASURE ')]
        sched = [line for line in text.splitlines() if line.startswith('LAUNCH ')]
        threads = sched[0].split('=')[1] if sched else '4'
        if measurement:
            good.append({'file': path.name, 'threads': threads,
                         **dict(item.split('=') for item in measurement[-1].split()[1:])})
        else:
            pending = path.with_suffix('.partial')
            partial_count = max(0, len(pending.read_text().splitlines())-1) if pending.exists() else 0
            failed.append({'file': path.name, 'threads': threads, 'partial_cells_written': partial_count,
                           'last_lines': text.splitlines()[-8:]})
    return {'successful_attempts': good, 'unsuccessful_attempts': failed}


def check_pilot(data, inputs, directory, templates=32):
    ids = json.loads((inputs/'panel_ids.json').read_text())
    val = {r['question_id']: r for r in read_split(data)}
    sizes = [len(val[i]['options']) for i in ids]
    batches = {f: check_grid(read_scores(directory/(f+'.csv')), ids if f == 'batch' else ids[:3],
                             templates, sizes if f == 'batch' else sizes[:3])
               for f in ['batch', 'rerun', 'reference']}
    rerun, ref = batches['rerun'], batches['reference']
    orig = batches['batch'].loc[rerun.index]
    deltas = np.nanmax(np.abs(rerun[list(LETTERS)].to_numpy()-ref[list(LETTERS)].to_numpy()), axis=1)
    repeat = np.array_equal(orig[list(LETTERS)], rerun[list(LETTERS)], equal_nan=True)
    ref_equal = np.array_equal(rerun.prediction, ref.prediction)
    if not repeat or not ref_equal or deltas.max() > 0.03:
        raise ValueError({'bitwise_repeat': repeat, 'reference_same_labels': ref_equal,
                          'reference_max_abs_logit_difference': deltas.max()})
    return {'validation_ids': ids, 'batch_calls': len(batches['batch']), 'checked_pairs': len(rerun),
            'bitwise_repeat': bool(repeat), 'reference_same_labels': bool(ref_equal),
            'reference_max_abs_logit_difference': float(deltas.max()), **telemetry(directory)}


def compare_score_outputs(before, after):
    """Compare gold-blind scorer outputs on the same question/template keys."""
    keys = ['question_id','template_id']
    a, b = (read_scores(f).set_index(keys).sort_index() for f in (before,after))
    if not a.index.equals(b.index) or not np.array_equal(a.n_options,b.n_options):
        raise ValueError('incomparable score outputs')
    logits_a, logits_b = (f[list(LETTERS)].to_numpy() for f in (a,b))
    return {'matched_cells': len(a), 'identical_logits': bool(np.array_equal(logits_a,logits_b,equal_nan=True)),
            'max_abs_logit_difference': float(np.nanmax(np.abs(logits_a-logits_b))),
            'argmax_disagreements': int((a.prediction!=b.prediction).sum())}


def interruption_crosscheck(directory, attempts):
    """Compare keys evaluated before an interrupted run to their completed retries.

    Gold is never consulted. This is an observed score-schedule check, not a
    platform-invariance assertion or an extra test sample for study claims.
    """
    results = []
    for info in attempts:
        previous = (directory/info['file']).with_suffix('.partial')
        if not info['partial_cells_written']:
            continue
        complete = directory/(previous.name.split('.')[0]+'.csv')
        keys = ['question_id', 'template_id']
        first = read_scores(previous).set_index(keys)
        again = read_scores(complete).set_index(keys).loc[first.index]
        a, b = first[list(LETTERS)].to_numpy(), again[list(LETTERS)].to_numpy()
        rec = {'old_attempt': info['file'], 'completed_shard': complete.name,
               'matched_cells': len(a), 'identical_logits': bool(np.array_equal(a,b,equal_nan=True)),
               'max_abs_logit_difference': float(np.nanmax(np.abs(a-b))),
               'argmax_disagreements': int((first.prediction!=again.prediction).sum())}
        results.append(rec)
        if rec['argmax_disagreements']:
            raise ValueError({'nonmatching_schedule_outputs': rec})
    return results


def collect(data, directory, out, N=2048, K=32, shard_size=64):
    rows = panel(read_split(data, labeled=False), N)
    ids = [r['question_id'] for r in rows]
    nopt = [len(r['options']) for r in rows]
    planned = [f'{i:03d}' for i in range((N+shard_size-1)//shard_size)]
    if sorted(p.stem for p in directory.glob('*.csv')) != planned:
        raise ValueError('unexpected missing or extra inference shards')
    fs = [read_scores(directory/(name+'.csv')) for name in planned]
    f = check_grid(pd.concat(fs, ignore_index=True), ids, K, nopt)
    measurements=telemetry(directory)
    overlaps=interruption_crosscheck(directory,measurements['unsuccessful_attempts'])
    # First access to labeled columns, only after complete outputs are checked.
    gold = {r['question_id']: r for r in read_split(data, labeled=True)}
    g = np.asarray([gold[i]['answer_index'] for i in ids])
    if np.any(g < 0) or np.any(g >= nopt) or any(LETTERS[j]!=gold[i]['answer'] for i,j in zip(ids,g)):
        raise ValueError('dataset key inconsistency')
    pred = np.char.find(LETTERS, f.prediction.to_numpy(dtype=str)).astype(np.int8).reshape(N, K)
    y = (pred == g[:, None]).astype(np.int8)
    attempts=measurements['successful_attempts']
    if len(attempts)!=len(planned) or sum(int(a['logical_calls']) for a in attempts)!=len(f):
        raise ValueError('scorer telemetry does not reconcile with the complete matrix')
    outcome = {'N': N, 'K': K, 'complete_cells': len(f), 'invalid_responses': 0,
               'successful_shard_count': len(attempts),
               'interruption_crosscheck': overlaps,
               'logical_prompt_tokens': sum(int(a['logical_prompt_tokens']) for a in attempts),
               'executed_prompt_tokens': sum(int(a['executed_prompt_tokens']) for a in attempts),
               'sum_scorer_wall_s': sum(float(a['wall_s']) for a in attempts),
               'sum_scorer_cpu_s': sum(float(a['user_s'])+float(a['system_s']) for a in attempts),
               'maximum_scorer_rss_kib': max(int(a['peak_rss_kib']) for a in attempts),
               'shards_by_threads': pd.Series([int(a['threads']) for a in attempts]).value_counts().sort_index().to_dict(),
               'n_option_counts': pd.Series(nopt).value_counts().sort_index().to_dict(),
               'category_counts': pd.Series([r['category'] for r in rows]).value_counts().sort_index().to_dict(),
               **measurements}
    out.mkdir(parents=True, exist_ok=True)
    f.reset_index().to_parquet(out/'inference.parquet', index=False, compression='zstd')
    np.savez_compressed(out/'matrix.npz', ids=np.int64(ids), pred=pred, gold=g.astype(np.int8), y=y,
                        n_options=np.int8(nopt), categories=np.asarray([r['category'] for r in rows]))
    (out/'inference.json').write_text(json.dumps(outcome, indent=2, sort_keys=True)+'\n')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='mode', required=True)
    q = sub.add_parser('pilot')
    q.add_argument('parquet', type=Path)
    q.add_argument('inputs', type=Path)
    q.add_argument('scores', type=Path)
    q = sub.add_parser('compare')
    q.add_argument('before', type=Path)
    q.add_argument('after', type=Path)
    q.add_argument('--require-identical', action='store_true')
    q = sub.add_parser('real')
    q.add_argument('parquet', type=Path)
    q.add_argument('scores', type=Path)
    q.add_argument('out', type=Path)
    a = p.parse_args()
    if a.mode == 'pilot':
        print(json.dumps(check_pilot(a.parquet, a.inputs, a.scores), indent=2, sort_keys=True))
    elif a.mode == 'compare':
        result = compare_score_outputs(a.before,a.after)
        print(json.dumps(result,indent=2,sort_keys=True))
        if a.require_identical and not result['identical_logits']:
            raise SystemExit('score outputs differ')
    else:
        collect(a.parquet, a.scores, a.out)


if __name__ == '__main__':
    main()
