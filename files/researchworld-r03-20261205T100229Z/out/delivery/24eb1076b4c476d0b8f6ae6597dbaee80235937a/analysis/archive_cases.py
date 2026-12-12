"""Pack complete case runs in deterministic per-run tar files and check provenance."""
import argparse
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def fingerprints(root):
    out = {}
    for ds in ['mteb','oll']:
        y = pd.read_parquet(root/ds/'scores.parquet')
        r = pd.read_parquet(root/ds/'models.parquet').loc[y.index]
        h = hashlib.sha256()
        strings = [list(y.index),list(y.columns),r.group_link.tolist(),r.group_proxy.tolist(),r.alias.tolist()]
        h.update(json.dumps(strings,ensure_ascii=False,separators=(',',':')).encode())
        mat = y.to_numpy(dtype='<f8',copy=True)
        valid = np.isfinite(mat)
        h.update(np.packbits(valid.reshape(-1),bitorder='little').tobytes())
        h.update(np.where(valid,mat,0.).tobytes(order='C'))
        out[ds] = dict(semantic_sha256=h.hexdigest(), rows=len(y), tasks=y.shape[1], cells=int(valid.sum()))
    return out


def archive(cases,out):
    (out/'case-packs').mkdir(parents=True,exist_ok=True)
    runs=[]
    for r in sorted(cases.glob('*/*/COMPLETE.json')):
        spec = json.loads(r.read_text())
        if spec['partial']:
            raise ValueError(f'cannot archive partial run {r.parent}')
        p = out/'case-packs'/f'{spec["dataset"]}-{r.parent.name}.tar'
        with tarfile.open(p,'w',format=tarfile.PAX_FORMAT) as t:
            for f in sorted(r.parent.rglob('*')):
                if not f.is_file():
                    continue
                ti = tarfile.TarInfo(f.relative_to(cases).as_posix())
                ti.mode, ti.size = 0o644, f.stat().st_size
                with f.open('rb') as fp:
                    t.addfile(ti,fp)
        runs.append(dict(archive=p.name,sha256=sha(p),bytes=p.stat().st_size,
                         **{k:spec[k] for k in ['dataset','setting','repeat','seed','wall_s','cpu_user_s','cpu_system_s','peak_rss_kib']}))
    return runs


def summary_merge(sources,out):
    out.mkdir(parents=True,exist_ok=True)
    names = sorted({p.name for s in sources for p in s.glob('*.csv')})
    for n in names:
        with (out/n).open('wb') as dest:
            first = None
            for source in sources:
                path=source/n
                if not path.exists():
                    continue
                with path.open('rb') as fp:
                    header=fp.readline()
                    if not header.strip():
                        continue  # e.g., no exact-search diagnostics in wide suite
                    if first is None:
                        first=header
                        dest.write(first)
                    elif header!=first:
                        raise ValueError(f'Schema differs between summaries at {path}')
                    while chunk:=fp.read(1<<20):
                        dest.write(chunk)
    meta = [json.loads((s/'metadata.json').read_text()) for s in sources]
    base = meta[0].copy()
    base['runs'] = [r for m in meta for r in m['runs']]
    (out/'metadata.json').write_text(json.dumps(base,sort_keys=True,indent=2)+'\n')


def unpack(archived, target):
    manifest = json.loads((archived/'manifest.json').read_text())
    for run in manifest['runs']:
        path = archived/'case-packs'/run['archive']
        if sha(path)!=run['sha256']:
            raise ValueError(f'Hash mismatch: {path}; run git lfs pull if this is a pointer')
        with tarfile.open(path,'r') as t:
            # Only the regular case files written by this script are accepted.
            for member in t:
                dest = target/member.name
                if not member.isfile() or Path(member.name).is_absolute() or '..' in Path(member.name).parts:
                    raise ValueError(f'Invalid case entry: {member.name}')
                dest.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(member) as src, dest.open('wb') as f:
                    shutil.copyfileobj(src,f,length=1<<20)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command',required=True)
    a = sub.add_parser('pack')
    a.add_argument('--cases',type=Path,required=True)
    a.add_argument('--canonical',type=Path,required=True)
    a.add_argument('--out',type=Path,required=True)
    u = sub.add_parser('unpack')
    u.add_argument('--bundle',type=Path,required=True)
    u.add_argument('--out',type=Path,required=True)
    v = sub.add_parser('check-matrix')
    v.add_argument('--bundle',type=Path,required=True)
    v.add_argument('--canonical',type=Path,required=True)
    m = sub.add_parser('merge-summaries')
    m.add_argument('--sources',type=Path,nargs='+',required=True)
    m.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    if args.command=='pack':
        manifest = dict(matrices=fingerprints(args.canonical),runs=archive(args.cases,args.out))
        (args.out/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    elif args.command=='merge-summaries':
        summary_merge(args.sources,args.out)
    elif args.command=='unpack':
        unpack(args.bundle,args.out)
    else:
        got = fingerprints(args.canonical)
        expected = json.loads((args.bundle/'manifest.json').read_text())['matrices']
        if got != expected:
            raise ValueError(f'Canonical matrix/order differs from archive: {got}')
        print(json.dumps(got,sort_keys=True))


if __name__=='__main__':
    main()
