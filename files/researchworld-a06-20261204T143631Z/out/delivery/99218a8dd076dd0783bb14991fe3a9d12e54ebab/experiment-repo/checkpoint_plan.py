#!/usr/bin/env python3
"""Preserve complete original-sequence batches from interrupted decoder jobs.

Plan the remaining inference by item and batch IDs only. Never inspect answers
or predictions to decide whether to retain a full checkpoint batch. The final
packer later validates every retained prompt hash and output against the panel.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path


def plan(meta, out, n=3500, shards=6, slots=8, splits=2):
    out.mkdir(parents=True,exist_ok=True)
    full=set(meta['completed_original_shards'])
    assert full<=set(range(shards))
    batches={s:[tuple(g[i:i+slots]) for i in range(0,len(g),slots)]
             for s in range(shards) for g in [list(range(s,n,shards))]}
    seen={s:set(range(len(batches[s]))) if s in full else set() for s in range(shards)}
    reached=[]
    for rec in meta['interrupted']:
        source=Path(rec['source'])
        raw=source.read_bytes()
        lines=raw.splitlines(keepends=True)
        # An abrupt stop can interrupt the single final line, never an earlier line.
        parsed=[(json.loads(x),x) for x in lines if x.endswith(b'\n')]
        assert len(lines)-len(parsed)<=1
        s=rec['original_shard']
        eligible=range(rec['piece'],len(batches[s]),rec['pieces'])
        bybatch=defaultdict(dict)
        for item,line in parsed:
            i=item['panel_i']
            assert i in range(s,n,shards)
            b=(i//shards)//slots
            assert b in eligible and i not in bybatch[b] and b not in seen[s]
            bybatch[b][i]=line
        safe=[b for b in sorted(bybatch) if tuple(sorted(bybatch[b]))==batches[s][b]]
        seen[s].update(safe)
        filename=source.name
        if any(r['checkpoint_file']==filename for r in reached):
            raise ValueError('ambiguous interrupted checkpoint filename')
        content=b''.join(bybatch[b][i] for b in safe for i in batches[s][b])
        (out/filename).write_bytes(content)
        reached.append({**rec,'source':source.name,'checkpoint_file':filename,'retained_batches':safe,
                        'retained_rows':sum(len(batches[s][b]) for b in safe),'complete_raw_rows':len(parsed),
                        'truncated_raw_lines':len(lines)-len(parsed),'raw_sha256':hashlib.sha256(raw).hexdigest(),
                        'checkpoint_sha256':hashlib.sha256(content).hexdigest()})
    finish=[]
    for s,groups in batches.items():
        todo=[b for b in range(len(groups)) if b not in seen[s]]
        for k in range(splits):
            b=todo[k::splits]
            if b:
                finish.append(dict(output=f'recovery_{s}_{k}.jsonl',shard=s,batch_ids=b,
                                   rows=sum(len(groups[i]) for i in b)))
    old=sum(x['retained_rows'] for x in reached)
    new=sum(x['rows'] for x in finish)
    full_rows=sum(sum(map(len,batches[s])) for s in full)
    assert old+new+full_rows==n
    return dict(n=n,shards=shards,slots=slots,full_original_shards=sorted(full),full_rows=full_rows,
                retained_checkpoint_rows=old,remaining_rows=new,interrupted=reached,remaining=finish)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('attempts',type=Path)
    p.add_argument('retained_out',type=Path)
    p.add_argument('--splits',type=int,default=2)
    a=p.parse_args()
    result=plan(json.loads(a.attempts.read_text()),a.retained_out,splits=a.splits)
    (a.retained_out/'recovery_plan.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('n','full_rows','retained_checkpoint_rows','remaining_rows','remaining')},indent=2))


if __name__=='__main__':
    main()
