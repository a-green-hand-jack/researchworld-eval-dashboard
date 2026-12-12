"""Pack, verify and extract validated immutable raw shards without raw datasets."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile

from . import audit


def hash_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def pack(runs, out, inventories):
    cells=defaultdict(list)
    for path in inventories:
        with path.open() as f:
            for r in csv.DictReader(f):
                file=Path(r['relative_path'])
                if not file.is_relative_to(r['phase']) or '..' in file.parts:
                    raise ValueError('invalid inventory root')
                if hash_file(runs/file)!=r['file_sha256']:
                    raise ValueError(f'missing/changed shard {file}')
                k='development' if r['phase']=='pilot' else r['cell']
                cells[k].extend([file,file.with_suffix('.time.json')])
    out.mkdir(parents=True,exist_ok=True)
    manifests=[]
    for part, files in sorted(cells.items()):
        if len(files)!=len(set(files)):
            raise ValueError('duplicate archive row identity')
        members=sorted(files)
        archive=out/(part+'.tar.gz')
        def stable(info):
            info.uid=info.gid=0
            info.uname=info.gname=''
            info.mode=0o644
            info.mtime=0
            if not info.isfile():
                raise ValueError('regular shard files only')
            return info
        with tarfile.open(archive,'w:gz', compresslevel=1) as tar:
            for file in members:
                tar.add(runs/file,arcname=str(file),recursive=False,filter=stable)
        manifests.append(dict(file=archive.name,sha256=hash_file(archive),size=archive.stat().st_size,
                              regular_members=len(members),extracted_bytes=sum((runs/f).stat().st_size for f in members)))
        print(f'{archive.name}: {archive.stat().st_size} bytes, {len(members)} members',flush=True)
    audit.write_json(out/'manifest.json',dict(archives=manifests,format='simplex-run-shards-v1'))


def verify_extract(bundle, dest=None, phase=None):
    manifest=json.loads((bundle/'manifest.json').read_text())
    if manifest['format']!='simplex-run-shards-v1':
        raise ValueError('invalid bundle format')
    if dest:
        dest.mkdir(parents=True,exist_ok=True)
        if (phase and (dest/phase).exists()) or (not phase and list(dest.iterdir())):
            raise FileExistsError('extract into an empty destination or new phase')
    for r in manifest['archives']:
        archive_name=PurePosixPath(r['file'])
        if len(archive_name.parts)!=1:
            raise ValueError('invalid archive name')
        if phase and (archive_name.stem.startswith('development')) != (phase=='pilot'):
            continue
        f=bundle/archive_name
        if f.stat().st_size!=r['size'] or hash_file(f)!=r['sha256']:
            raise ValueError(f'failed archive verification: {f.name}')
        if dest is None:
            continue
        count=size=0
        with tarfile.open(f,'r:gz') as tar:
            for member in tar:
                p=PurePosixPath(member.name)
                if (not member.isfile() or p.is_absolute() or '..' in p.parts or len(p.parts)!=3 or
                    p.parts[0] not in ('pilot','confirm') or
                    not (p.suffix=='.npz' or str(p).endswith('.time.json'))):
                    raise ValueError(f'invalid archive member: {member.name}')
                path=dest/p
                if not path.resolve().is_relative_to(dest.resolve()):
                    raise ValueError('extraction escaped destination')
                path.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(member) as src,path.open('xb') as out:
                    shutil.copyfileobj(src,out)
                count+=1; size+=member.size
        if (count,size)!=(r['regular_members'],r['extracted_bytes']):
            raise ValueError(f'archive members or bytes mismatch: {f.name}')
        print(f'verified/extracted {f.name}: {count} members',flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('operation',choices=('pack','verify','extract'))
    ap.add_argument('--bundle',required=True,type=Path)
    ap.add_argument('--runs',type=Path)
    ap.add_argument('--inventory',type=Path,action='append')
    ap.add_argument('--phase',choices=('pilot','confirm'))
    a=ap.parse_args()
    if a.operation=='pack':
        if not (a.runs and a.inventory):
            ap.error('pack needs --runs and one or more --inventory paths')
        pack(a.runs,a.bundle,a.inventory)
    else:
        if a.operation=='extract' and not a.runs:
            ap.error('extract needs --runs destination')
        verify_extract(a.bundle,a.runs,a.phase)


if __name__=='__main__':
    main()
