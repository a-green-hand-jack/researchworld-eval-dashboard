"""Create a validated portable receipt/score archive using the declared grid."""
from __future__ import annotations

import argparse
import gzip
import io
import json
from pathlib import Path
import tarfile

from .disposition import KIND, open_slot
from .lock import verify_source
from .worker import read_plan,ids_for,sha


def pack(plan_path, raw_root, out, panels, partial=False):
    p=read_plan(plan_path)
    amended=verify_source(plan_path,p)
    if p['phase']=='confirmation' and partial:
        raise ValueError('No partial confirmation archive')
    out.parent.mkdir(parents=True,exist_ok=True)
    tmp=out.with_suffix(out.suffix+'.staging')
    rows=[]; missing=[]
    with tmp.open('wb') as fp,gzip.GzipFile(filename='',fileobj=fp,mode='wb',mtime=0,compresslevel=3) as zipped:
        with tarfile.open(fileobj=zipped,mode='w|') as tar:
            def add(name,raw):
                meta=tarfile.TarInfo(name); meta.size=len(raw); meta.mtime=0
                tar.addfile(meta,io.BytesIO(raw))
            lanes=set()
            for panel in panels:
                assert panel not in lanes
                lanes.add(panel)
                for k in ids_for(p,panel):
                    resolved=open_slot(raw_root/panel/str(k),plan_path,p,panel,k)
                    if resolved is None:
                        if partial:
                            missing.append([panel,k]);continue
                        raise ValueError(f'{panel}/{k}: unresolved assignment, no valid receipt or terminal disposition')
                    r,raw,paths=resolved
                    if raw is None:
                        key=dict(disposition=KIND,evidence_sha256=r['evidence_sha256'])
                    else:
                        key=dict(disposition='committed_worker_receipt',source_sha256=r['source_sha256'],raw_sha256=r['raw_sha256'])
                    rows.append(dict(panel=panel,block=k)|key)
                    for f in paths:
                        add(str(f.relative_to(raw_root)),f.read_bytes())
            add('bundle-index.json',(json.dumps(dict(phase=p['phase'],plan_sha256=sha(plan_path),
                analysis_amendment_sha256=amended,keys=rows,missing_keys=missing),sort_keys=True,indent=2)+'\n').encode())
    tmp.replace(out)
    print(f'{out}: {len(rows)} validated keys with {len(missing)} omitted scheduled keys (partial development only)')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for field in ('plan','raw','out'):
        ap.add_argument('--'+field,required=True,type=Path)
    ap.add_argument('--panels',nargs='+',required=True)
    ap.add_argument('--allow-partial-development',action='store_true')
    a=ap.parse_args()
    pack(a.plan,a.raw,a.out,a.panels,a.allow_partial_development)


if __name__=='__main__':
    main()
