#!/usr/bin/env python3
"""Validate every generated answer/ID/prompt hash, then canonicalize and account."""
import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from infer import candidates_for
from panel import LETTERS, norm, prompt, rows
import pyarrow.parquet as pq


def get_start(s):
    return datetime.fromisoformat(s['started']).timestamp()


def get_end(s):
    return datetime.fromisoformat(s['finished']).timestamp()


def cpu_model():
    info=Path('/proc/cpuinfo').read_text()
    m=re.search(r'^model name\s*:\s*(.*)$',info,re.M)
    return m.group(1) if m else None


def validate(assets,parts,out,per_subject=250,k=32,checkpoint_manifest=None):
    frame,meta=rows(assets,'test',per_subject)
    truth={r['panel_i']:r for r in frame}
    keep={}
    ids=candidates_for(k)
    shardlogs=[]
    checked_partial=[]
    stopped={r['checkpoint_file']:r for r in checkpoint_manifest['interrupted']} if checkpoint_manifest else {}
    for part in parts:
        partial=stopped.get(part.name)
        if partial:
            assert sha256(part.read_bytes()).hexdigest()==partial['checkpoint_sha256']
            accepted=[]
        with part.open() as f:
            for line in f:
                r=json.loads(line)
                i=r['panel_i']
                assert i not in keep and i in truth
                orig=truth[i]
                for col in ('panel_i','question_id','answer','category','src'):
                    assert r[col]==orig[col],(i,col)
                assert r['candidate_ids']==ids and len(r['completions'])==len(ids)
                for c,j in zip(r['completions'],ids):
                    assert c['prompt_sha256']==sha256(prompt(orig,j).encode()).hexdigest(),(i,j)
                    malformed=c['pred'] not in tuple(LETTERS[:len(orig['options'])])
                    assert malformed==c['malformed'] and c['output_n']==1
                    assert 0<c['prefill_n']<=c['input_n']<4096 and c['input_n']==c['cache_n']+c['prefill_n']
                keep[i]=r
                if partial:
                    accepted.extend(r['completions'])
        if partial:
            assert len(accepted)==len(ids)*partial['retained_rows']
            checked_partial.append(dict(**partial,accepted_stats=dict(rows=partial['retained_rows'],
                predictions=len(accepted),input_tokens=sum(c['input_n'] for c in accepted),
                prefill_tokens=sum(c['prefill_n'] for c in accepted),cached_tokens=sum(c['cache_n'] for c in accepted),
                output_tokens=sum(c['output_n'] for c in accepted),malformed=sum(c['malformed'] for c in accepted))))
        else:
            logfile=part.with_suffix('.run.jsonl')
            with logfile.open() as f:
                shardlogs.extend(json.loads(line) for line in f)
    assert keep.keys()==truth.keys()
    assert {x['checkpoint_file'] for x in checked_partial}==set(stopped)
    ledgers=[d['stats'] for d in shardlogs]+[p['accepted_stats'] for p in checked_partial]
    assert sum(d['rows'] for d in ledgers)==len(frame), 'incomplete inference logs'
    assert all(d['frame']==meta for d in shardlogs)
    real=out/'predictions.jsonl.gz'
    out.mkdir(exist_ok=True,parents=True)
    with real.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as f:
        for i,r in sorted(keep.items()):
            f.write((json.dumps(r,separators=(',',':'),ensure_ascii=False)+'\n').encode('utf-8'))
    (out/'inference_runs.json').write_text(json.dumps(sorted(shardlogs,key=get_start),indent=2)+'\n')
    if checked_partial:
        (out/'inference_checkpoint_runs.json').write_text(json.dumps(checked_partial,indent=2)+'\n')
    gen=[c for r in keep.values() for c in r['completions']]
    stats=dict(engines=len(shardlogs)+len(checked_partial),completed_engines=len(shardlogs),
               interrupted_engines_with_checkpoints=len(checked_partial),hardware_cpu=cpu_model(),gpu_count=0,
               retained_checkpoint_rows=sum(d['accepted_stats']['rows'] for d in checked_partial),
               unique_main_rows=len(frame),prompt_candidates=len(ids),candidate_ids=ids,
               predictions=len(gen),malformed=sum(c['malformed'] for c in gen),
               sum_input_tokens=sum(c['input_n'] for c in gen),
               sum_newly_evaluated_input_tokens=sum(c['prefill_n'] for c in gen),
               sum_cached_input_tokens=sum(c['cache_n'] for c in gen),
               sum_generated_tokens=sum(c['output_n'] for c in gen),
               largest_input_tokens=max(c['input_n'] for c in gen),
               summed_shard_wall_seconds=sum(d['total_wall_seconds'] for d in shardlogs),
               generation_wall_span_seconds=max(map(get_end,shardlogs))-min(map(get_start,shardlogs)),
               summed_process_cpu_seconds=sum(d['resource']['ru_stime']+d['resource']['ru_utime'] for d in shardlogs),
               interrupted_checkpoint_job_cpu_seconds=sum(d['measured_job_cpu_seconds'] for d in checked_partial),
               interrupted_checkpoint_job_wall_seconds=sum(d['elapsed_job_seconds'] for d in checked_partial),
               max_process_rss_kib=max(d['resource']['ru_maxrss_kib'] for d in shardlogs),
               frame=meta,
               predictions_sha256=sha256(real.read_bytes()).hexdigest())
    for metric,direct in [('input_tokens','sum_input_tokens'),('prefill_tokens','sum_newly_evaluated_input_tokens'),
                          ('cached_tokens','sum_cached_input_tokens'),('output_tokens','sum_generated_tokens'),
                          ('malformed','malformed'),('predictions','predictions')]:
        assert sum(d[metric] for d in ledgers)==stats[direct]
    test=pq.read_table(assets/'test.parquet',columns=['question']).to_pylist()
    valid=pq.read_table(assets/'validation.parquet',columns=['question']).to_pylist()
    validation={norm(r['question']) for r in valid}
    # All raw records in this version passed option, answer and question checks.
    stats['raw_test_normalized_stem_overlap_with_val']=sum(norm(r['question']) in validation for r in test)
    stats['within_test_stem_duplicates_after_validation_exclusion']=(meta['exclusions'].get('normalized_stem_duplicate',0)
                                                                     -stats['raw_test_normalized_stem_overlap_with_val'])
    n=14*8
    stats['replay_logical_tune_one_prompt_item_evaluations']=k*n
    stats['replay_logical_fresh_one_prompt_item_evaluations']={str(m):{'nondefault':2*m,'default':m}
                                                             for m in (224,896,1792) if m<=.60*(len(frame)-n)}
    (out/'inference_cost.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps(stats,indent=2),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('shards',type=Path,nargs='+')
    p.add_argument('--per-subject',type=int,default=250)
    p.add_argument('--candidates',type=int,default=32)
    p.add_argument('--checkpoint-manifest',type=Path)
    a=p.parse_args()
    checkpoint=json.loads(a.checkpoint_manifest.read_text()) if a.checkpoint_manifest else None
    validate(a.assets,a.shards,a.out,a.per_subject,a.candidates,checkpoint)


if __name__=='__main__':
    main()
