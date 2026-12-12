"""Acquire a deterministic, mean-rank stratified HF results-archive audit sample."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

import numpy as np
import pandas as pd

from inputs import parse_hf,check_sources
from census import targets

RESULTS_SHA='aa81ecc38fdc5708254b833923368970efdf5ef5'
API=f'https://huggingface.co/api/datasets/open-llm-leaderboard/results/tree/{RESULTS_SHA}'
BASE=f'https://huggingface.co/datasets/open-llm-leaderboard/results/resolve/{RESULTS_SHA}/'
AUDIT_SEED=7009123
PER_DECILE=48


def get_index(root):
    dst=root/'archive_index.json'
    if not dst.exists():
        ds=[]; pages=[]; u=API+'?recursive=true&limit=1000'
        while u:
            with urlopen(u,timeout=70) as r:
                body=r.read(); link=r.headers.get('Link','')
            pages.append(dict(url=u,sha256=sha256(body).hexdigest(),bytes=len(body)))
            ds.extend(json.loads(body))
            nxt=re.search(r'<([^>]+)>;\s*rel="next"',link)
            u=nxt.group(1) if nxt else None
        assert len({v['path'] for v in ds})==len(ds)
        dst.write_text(json.dumps(dict(pages=pages,items=ds))+'\n')
    return json.loads(dst.read_bytes())


def sample(root):
    p=pd.read_parquet(root/'hf.parquet'); b=parse_hf(root); raw=parse_hf(root,raw=True)
    _,_,l,r=targets(b.x); _,_,lr,_=targets(raw.x)
    wanted=p.loc[b.roster.included,['eval_name','fullname','Model sha','Precision','Chat Template']].copy()
    wanted['rank']=r
    wanted['decile']=((r-1)*10//len(b.x))+1
    wanted['leader']=l.any(axis=1)|lr.any(axis=1)
    wanted['order']=wanted.eval_name.map(lambda v:sha256(f'{AUDIT_SEED}/{v}'.encode()).hexdigest())
    wanted['sampled']=wanted.sort_values('order').groupby('decile').cumcount().le(PER_DECILE-1)|wanted.leader
    return wanted


def file_url(item):
    return BASE+quote(item['path'],safe='/')


def verified_download(root,item):
    p=root/'hf_archive'/f"{item['oid']}.json"
    try:
        if p.exists():
            body=p.read_bytes()
        else:
            with urlopen(file_url(item),timeout=70) as r:
                body=r.read()
        if len(body)!=item['size'] or sha1(f'blob {len(body)}\0'.encode()+body).hexdigest()!=item['oid']:
            return item['path'],dict(status='git_blob_mismatch')
        if not p.exists():
            p.write_bytes(body)
        return item['path'],dict(status='downloaded',sha256=sha256(body).hexdigest(),bytes=len(body))
    except (HTTPError,URLError,TimeoutError,ConnectionError) as e:
        return item['path'],dict(status='request_failed',reason=type(e).__name__,code=getattr(e,'code',None))


def candidates(index):
    by={}
    for q in index['items']:
        if q['type']=='file' and q['path'].split('/')[-1].startswith('results_') and q['path'].endswith('.json'):
            by.setdefault(q['path'].rsplit('/',1)[0],[]).append(q)
    return by


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True)
    p.add_argument('--workers',type=int,default=24); p.add_argument('--index-only',action='store_true')
    a=p.parse_args(); check_sources(a.data)
    ix=get_index(a.data); by=candidates(ix)
    roster=sample(a.data); names=sorted(set(roster[roster.sampled].fullname))
    files=[v for n in names for v in by.get(n,[])]
    print('HF sample:',int(roster.sampled.sum()),'submissions,',len(names),'model paths,',len(files),'archive candidates,',sum(f['size'] for f in files),'bytes.',flush=True)
    if a.index_only:
        return
    (a.data/'hf_archive').mkdir(exist_ok=True,parents=True)
    log={}
    with ThreadPoolExecutor(a.workers) as pool:
        for i,(path,res) in enumerate(pool.map(lambda item:verified_download(a.data,item),files)):
            log[path]=res
            if (i+1)%200==0: print(i+1,'candidate records fetched or checked',flush=True)
    (a.data/'archive_downloads.json').write_text(json.dumps(log)+'\n')
    failed=[f for f in files if log[f['path']]['status']!='downloaded']
    print('Failed downloads:',len(failed),flush=True)


if __name__=='__main__': main()
