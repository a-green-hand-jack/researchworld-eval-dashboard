#!/usr/bin/env python3
"""Generate exactly one answer letter per item/prompt with CPU llama.cpp b6500."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import platform
import resource
import time

from fetch import GGUF
from llama_api import Engine
from panel import GRID, prompt, rows

SLOT_CONTEXT = 4096


def iso():
    return datetime.now(timezone.utc).isoformat()


def candidates_for(k):
    out = [j for j, (_,s,i,c) in enumerate(GRID) if k == 32 or
           (k == 16 and i in (0,2)) or (k == 8 and i in (0,2) and c == s)]
    assert len(out) == k
    return out


def execute(a):
    assert 0 <= a.shard < a.shards and 0 <= a.piece < a.pieces
    panel, frame = rows(a.assets, a.split, a.per_subject)
    candidates = candidates_for(a.candidates)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    shard_rows = [r for i,r in enumerate(panel) if i % a.shards == a.shard]
    # Split by complete original sequence batches, not by prompt or truncated frame.
    batches0 = [shard_rows[start:start+a.slots] for start in range(0,len(shard_rows),a.slots)]
    batch_ids = list(range(a.piece,len(batches0),a.pieces))
    if a.batch_ids:
        wanted=tuple(map(int,a.batch_ids.split(',')))
        if tuple(sorted(set(wanted))) != wanted or not set(wanted)<=set(batch_ids):
            raise ValueError('batch IDs must be a sorted unique subset of the original shard partition')
        batch_ids=list(wanted)
    batches = [batches0[i] for i in batch_ids]
    selected = [r for batch in batches for r in batch]
    expected = {r['panel_i']:r['question_id'] for r in selected}
    complete = set()
    if a.out.exists():
        if not a.resume:
            raise FileExistsError(a.out)
        with a.out.open() as f:
            for line in f:
                r = json.loads(line)
                i = r['panel_i']
                if i in complete or expected[i] != r['question_id'] or candidates != r['candidate_ids']:
                    raise ValueError('inconsistent checkpoint')
                complete.add(i)
    work = []
    for batch in batches:
        done=sum(r['panel_i'] in complete for r in batch)
        if done == 0:
            work.append(batch)
        elif done != len(batch):
            raise ValueError('partial sequence batch at checkpoint; quarantine its rows before resuming')
    remaining=sum(map(len,work))
    print(f'{a.split} shard {a.shard}/{a.shards}: {remaining} of {len(selected)} items remaining', flush=True)
    if not work:
        return
    started, t0 = iso(), time.monotonic()
    ru0 = resource.getrusage(resource.RUSAGE_SELF)
    stats = dict(rows=0,predictions=0,malformed=0,input_tokens=0,prefill_tokens=0,cached_tokens=0,
                 output_tokens=0,max_prompt_tokens=0,canaries=0,canary_mismatch=0,canary_prefill_tokens=0)
    engine = Engine(a.assets / 'build/bin', a.assets / GGUF, a.threads, a.slots, SLOT_CONTEXT)
    startup = time.monotonic()-t0
    try:
        with a.out.open('a', buffering=1) as f:
            for i,batch in enumerate(work):
                choices = [len(r['options']) for r in batch]
                outputs = [[] for _ in batch]
                for j in candidates:
                    texts = [prompt(r,j) for r in batch]
                    tokens = [engine.tokenize(s) for s in texts]
                    preds = engine.predict(tokens, choices)
                    for dest, text, t, (pred, tid, n) in zip(outputs,texts,tokens,preds):
                        dest.append(dict(pred=pred, token_id=tid, output_n=1, prefill_n=n,
                                         input_n=len(t), cache_n=len(t)-n, malformed=False,
                                         prompt_sha256=hashlib.sha256(text.encode()).hexdigest()))
                    stats['input_tokens'] += sum(map(len,tokens))
                    stats['prefill_tokens'] += sum(o[2] for o in preds)
                    stats['max_prompt_tokens'] = max(stats['max_prompt_tokens'],max(map(len,tokens)))
                    if a.check_cache and i == 0 and j in (candidates[0],candidates[len(candidates)//2],candidates[-1]):
                        cold = engine.predict(tokens, choices, cache=False)
                        stats['canaries'] += len(cold)
                        stats['canary_prefill_tokens'] += sum(o[2] for o in cold)
                        stats['canary_mismatch'] += sum(o[0] != c[0] for o,c in zip(preds,cold))
                for row, pred in zip(batch,outputs):
                    out = {k:row[k] for k in ('panel_i','question_id','category','src','answer')}
                    out.update(candidate_ids=candidates, completions=pred)
                    f.write(json.dumps(out,separators=(',',':'),ensure_ascii=False)+'\n')
                stats['rows'] += len(batch)
                stats['predictions'] += len(batch)*len(candidates)
                if (i+1)%4 == 0:
                    print(f"{stats['rows']}/{remaining} rows; {time.monotonic()-t0:.1f}s",flush=True)
    finally:
        engine.close()
    stats['output_tokens'] = stats['predictions']
    stats['cached_tokens'] = stats['input_tokens']-stats['prefill_tokens']
    ru1 = resource.getrusage(resource.RUSAGE_SELF)
    usage = {attr:getattr(ru1,attr)-getattr(ru0,attr) for attr in ('ru_utime','ru_stime')}
    usage['ru_maxrss_kib'] = ru1.ru_maxrss
    meta = dict(stats=stats, started=started, finished=iso(), startup_seconds=startup,
                total_wall_seconds=time.monotonic()-t0, cpu_affinity=sorted(os.sched_getaffinity(0)),
                platform=platform.platform(), args=vars(a), frame=frame, resource=usage,
                omp_environment={k:os.environ[k] for k in ('OMP_NUM_THREADS','OMP_WAIT_POLICY',
                                 'OMP_PROC_BIND','OMP_PLACES','GOMP_SPINCOUNT') if k in os.environ})
    with a.out.with_suffix('.run.jsonl').open('a') as f:
        print(json.dumps(meta,default=str),file=f)
    print(json.dumps(meta,default=str),flush=True)
    if stats['canary_mismatch']:
        raise ValueError('cache canary changed predicted answer')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path)
    p.add_argument('out',type=Path,help='checkpointed JSONL item output')
    p.add_argument('--split',choices=('test','validation'),default='test')
    p.add_argument('--per-subject',type=int,default=250)
    p.add_argument('--candidates',type=int,default=32,choices=(8,16,32))
    p.add_argument('--threads',type=int,default=4)
    p.add_argument('--slots',type=int,default=8)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--shard',type=int,default=0)
    p.add_argument('--pieces',type=int,default=1,help='split this shard by whole batch index mod pieces')
    p.add_argument('--piece',type=int,default=0)
    p.add_argument('--batch-ids',help='comma-separated original batch indices to run, preserving group membership')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--check-cache',action='store_true')
    execute(p.parse_args())


if __name__ == '__main__':
    main()
