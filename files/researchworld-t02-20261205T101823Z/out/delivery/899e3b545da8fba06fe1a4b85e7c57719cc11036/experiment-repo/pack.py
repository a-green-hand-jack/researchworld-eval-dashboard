#!/usr/bin/env python3
"""Archive auditable checkpoint/status files, but not local optimizer caches."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import tarfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',required=True)
    p.add_argument('--config',required=True)
    p.add_argument('--archive',required=True)
    p.add_argument('--manifest',required=True)
    args=p.parse_args()
    root=Path(args.raw)
    cfg=Path(args.config)
    plan=json.loads(cfg.read_text())
    expected={(g['regime'],a['id'],b) for g in plan['regimes'] for a in g['arms'] for b in g['blocks']}
    paths=[]
    cases=[]
    for regime,arm,b in sorted(expected):
        path=root/f'{regime}__{arm}__{b:06d}'
        status=path/'status.json'
        s=json.loads(status.read_text()) if status.exists() else {}
        cases.append(dict(regime=regime,arm=arm,block=b,status=s.get('status','missing'),
                          error=s.get('error'),last_checkpoint=s.get('last_checkpoint'),seconds=s.get('seconds')))
        paths.extend(f for f in (status,path/'trace.npz',path/'error.txt') if f.exists())
    info={f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    with open(args.archive,'wb') as raw, gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=3) as g, \
            tarfile.open(fileobj=g,mode='w|',format=tarfile.USTAR_FORMAT) as t:
        for path in sorted(paths):
            item=t.gettarinfo(str(path),arcname=path.relative_to(root).as_posix())
            item.uid=item.gid=item.mtime=0
            item.uname=item.gname=''
            item.mode=0o644
            with path.open('rb') as f:
                t.addfile(item,f)
    with open(args.archive,'rb') as f:
        archive_digest = hashlib.file_digest(f,'sha256').hexdigest()
    result=dict(config_sha256=hashlib.sha256(cfg.read_bytes()).hexdigest(),files=info,cases=cases,
                archive_sha256=archive_digest)
    Path(args.manifest).write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main()
