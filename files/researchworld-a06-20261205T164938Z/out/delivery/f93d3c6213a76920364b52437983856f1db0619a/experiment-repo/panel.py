#!/usr/bin/env python3
"""Freeze the test cohort without evaluating it; reconcile complete CPU-score shards."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import resource
import time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from fetch import ASSETS, MODEL, digest
from inference import CANDIDATES, cohort_ids, load_rows, render


def freeze(test, out, size, seed):
    if digest(test) != ASSETS['test.parquet'][1]:
        raise ValueError('freeze requires exact pinned test shard')
    # Selection only uses IDs, with no score/label stratification.
    rows = sorted(pq.read_table(test, columns=['question_id','category']).to_pylist(), key=lambda r:r['question_id'])
    ids = cohort_ids(rows, size, seed)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x') as f:
        json.dump(ids, f)
        f.write('\n')
    keep = set(ids)
    print(json.dumps({'N':size, 'seed':seed, 'test_size':len(rows), 'cohort_sha256':digest(out),
                      'subjects':dict(sorted(Counter(r['category'] for r in rows if r['question_id'] in keep).items()))}, indent=2))


def load_cohort(test,cohort):
    ids = json.loads(cohort.read_text())
    if ids != sorted(set(ids)):
        raise ValueError('cohort is not unique and in canonically sorted ID order')
    keep = set(ids)
    source = {r['question_id']:r for r in load_rows(test) if r['question_id'] in keep}
    if len(source) != len(ids) or digest(test) != ASSETS['test.parquet'][1]:
        raise ValueError('pin or cohort mismatch')
    return ids,source


def read_shard(ids,source,shard_dir,shards,shard):
    if not 0<=shard<shards:
        raise ValueError('shard outside locked dispatch')
    part = shard_dir / f'shard-{shard:02d}.parquet'
    table = pq.read_table(part).to_pylist()
    md = json.loads(part.with_suffix('.json').read_text())
    items = ids[shard::shards]
    expected = [(qid,cid) for qid in items for cid in CANDIDATES]
    if (md['shard'] != shard or md['shards'] != shards or md['items'] != len(items) or
        md['calls'] != len(table) or md['workers'] != 1 or md['threads'] != 1 or
        md['model'] != MODEL or md['llama_cpp'] != '0.3.38' or md['standalone_predictions_checked'] != 0):
        raise ValueError(f'malformed shard metadata or unexpected run settings: {part}')
    if [(r['item_id'],r['prompt_id']) for r in table] != expected:
        raise ValueError(f'missing, reordered or duplicate case: {part}')
    if (sum(r['prompt_tokens'] for r in table) != md['prompt_tokens'] or
        sum(r['prefill_tokens'] for r in table) != md['physical_prefill_tokens'] or
        md['choice_tokens_committed'] != len(table) or md['additional_decoding_steps'] != 0):
        raise ValueError(f'token ledger mismatch: {part}')
    for r in table:
        gold = source[r['item_id']]
        text = render(r['prompt_id'],gold['question'],gold['options']).encode('utf-8')
        if (r['answer'] != gold['answer'] or r['subject'] != gold['category'] or
            len(gold['options']) != r['n_choices'] or not 0 <= ord(r['choice']) - 65 < r['n_choices'] or
            r['correct'] != (r['answer']==r['choice']) or r['prompt_sha256'] != sha256(text).hexdigest() or
            not (0 < r['prefill_tokens'] <= r['prompt_tokens'] < 4096) or
            any(not isfinite(r[c]) or r[c] < 0 for c in ('eval_seconds','logit_margin'))):
            raise ValueError(f'scoring/data/encoding mismatch at {r["item_id"]}, {r["prompt_id"]}')
    return table,{**md,'sha256':digest(part)}


def check_shard(test,cohort,shard_dir,shards,shard):
    ids,source = load_cohort(test,cohort)
    _,md = read_shard(ids,source,shard_dir,shards,shard)
    print(json.dumps({k:md[k] for k in ('shard','items','calls','prompt_tokens','physical_prefill_tokens','sha256')},indent=2))


def combine(test, cohort, shard_dir, shards, out):
    start,cpu_start = time.perf_counter(),time.process_time()
    ids,source = load_cohort(test,cohort)
    rows, meta = [], []
    for shard in range(shards):
        table,md = read_shard(ids,source,shard_dir,shards,shard)
        if meta and any(md[k] != meta[0][k] for k in ('llama_cpp','python','system','choice_token_ids')):
            raise ValueError(f'inconsistent tokenizer/backend across shards at shard {shard}')
        rows.extend(table)
        meta.append(md)
    rows.sort(key=lambda r:(r['item_id'],CANDIDATES.index(r['prompt_id'])))
    out.parent.mkdir(parents=True,exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows),out,compression='zstd')
    ledger = dict(N=len(ids), test_sha256=digest(test), cohort_sha256=digest(cohort), panel_sha256=digest(out),
                  prompt_ids=CANDIDATES, calls=len(rows), prompt_tokens=sum(m['prompt_tokens'] for m in meta),
                  physical_prefill_tokens=sum(m['physical_prefill_tokens'] for m in meta),
                  choice_tokens_committed=sum(m['choice_tokens_committed'] for m in meta),
                  additional_decoding_steps=0, sum_job_seconds=sum(m['load_and_score_seconds'] for m in meta),
                  sum_process_cpu_seconds=sum(m['process_cpu_seconds'] for m in meta),
                  slowest_job_seconds=max(m['load_and_score_seconds'] for m in meta),
                  max_job_rss_kib=max(m['max_rss_kib'] for m in meta),
                  panel_bytes=out.stat().st_size, max_prompt_tokens=max(r['prompt_tokens'] for r in rows),
                  combine_wall_seconds=time.perf_counter()-start,combine_process_cpu_seconds=time.process_time()-cpu_start,
                  combine_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  subjects=dict(Counter(r['category'] for r in source.values())), shards=meta)
    out.with_suffix('.json').write_text(json.dumps(ledger, indent=2)+'\n')
    print('complete panel', out, 'n items', len(ids), 'calls', len(rows), 'prompt tokens', ledger['prompt_tokens'])


def matrix(path, candidates=CANDIDATES):
    df = pq.read_table(path, columns=['item_id','prompt_id','correct']).to_pandas()
    if set(df.prompt_id) != set(candidates):
        raise ValueError('panel candidate set does not match lock')
    wide = df.pivot(index='item_id', columns='prompt_id',values='correct').sort_index()[candidates]
    if wide.isna().any().any():
        raise ValueError('incomplete score matrix')
    return wide.index.to_numpy(), wide.to_numpy(dtype=np.int8)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest='cmd', required=True)
    f = s.add_parser('freeze')
    f.add_argument('--test',type=Path,required=True)
    f.add_argument('--out',type=Path,required=True)
    f.add_argument('--size',type=int,required=True)
    f.add_argument('--seed',type=int,required=True)
    c = s.add_parser('combine')
    ck = s.add_parser('check-shard')
    for sub in (c,ck):
        sub.add_argument('--test',type=Path,required=True)
        sub.add_argument('--cohort',type=Path,required=True)
        sub.add_argument('--shard-dir',type=Path,required=True)
        sub.add_argument('--shards',type=int,required=True)
    c.add_argument('--out',type=Path,required=True)
    ck.add_argument('--shard',type=int,required=True)
    a = vars(p.parse_args())
    cmd = a.pop('cmd')
    {'freeze':freeze,'combine':combine,'check-shard':check_shard}[cmd](**a)


if __name__ == '__main__':
    main()
