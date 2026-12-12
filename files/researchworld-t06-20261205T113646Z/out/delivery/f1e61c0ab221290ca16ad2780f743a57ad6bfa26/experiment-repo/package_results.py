"""Package completed results or extract complete repeat documents for replay."""
import argparse
import gzip
import json
from pathlib import Path
import shutil

from common import write_json
from fetch_data import digest, INPUTS
from ingest import PRIMARY_SEED, REPEAT_SEEDS


def pack(raw,out):
    dirs=('audit','resample','summary','validation','verification')
    assert raw.resolve()!=out.resolve()
    if out.exists():
        raise FileExistsError(f'use a new output directory: {out}')
    for d in dirs:
        (out/d).mkdir(parents=True)
    repetitions=[]
    for d in dirs:
        for fn in sorted((raw/d).iterdir()):
            if not fn.is_file() or '.part' in fn.name: continue
            if d=='audit' and '_seed' in fn.name:
                repetitions.append(fn)
            else:
                shutil.copyfile(fn,out/d/fn.name)
    assert len(repetitions)==len(REPEAT_SEEDS)*6
    arc=out/'audit'/'mt_repeat_runs.jsonl.gz'
    with arc.open('wb') as h,gzip.GzipFile(fileobj=h,mode='wb',mtime=0,filename='') as f:
        for src in repetitions:
            s={'file':src.name,'result':json.loads(src.read_text())}
            f.write((json.dumps(s,separators=(',',':'),ensure_ascii=False)+'\n').encode())
    files=[dict(path=str(p.relative_to(out)),sha256=digest(p),size=p.stat().st_size)
           for p in sorted(out.rglob('*')) if p.is_file()]
    for item in ('audit','repeat','resample'):
        assert (out/'verification'/f'{item}.json').is_file(), f'missing completed verification: {item}'
    write_json(out/'manifest.json',dict(schema_version=1,primary_seed=PRIMARY_SEED,repeat_seeds=REPEAT_SEEDS,
                                        inputs={n:{'url':u,'sha256':s} for n,(u,s) in INPUTS.items()},files=files))


def unpack(root,out):
    if out.exists(): raise FileExistsError(f'use a new output directory: {out}')
    shutil.copytree(root,out)
    with gzip.open(root/'audit'/'mt_repeat_runs.jsonl.gz','rt') as f:
        for line in f:
            row=json.loads(line)
            assert Path(row['file']).name==row['file'] and row['file'].startswith('mt_')
            write_json(out/'audit'/row['file'],row['result'])
    (out/'audit'/'mt_repeat_runs.jsonl.gz').unlink()
    (out/'manifest.json').unlink()


def verify(root):
    m=json.loads((root/'manifest.json').read_text())
    for s in m['files']:
        p=root/s['path']
        if p.stat().st_size!=s['size'] or digest(p)!=s['sha256']:
            raise ValueError(f'bad packaged artifact: {p}')
    print(f'verified {len(m["files"])} packaged artifacts')


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('task',choices=['pack','unpack','verify'])
    p.add_argument('source',type=Path); p.add_argument('destination',type=Path,nargs='?')
    a=p.parse_args()
    if a.task=='verify': verify(a.source)
    elif a.task=='pack': pack(a.source,a.destination)
    else: verify(a.source); unpack(a.source,a.destination)

if __name__=='__main__': main()
