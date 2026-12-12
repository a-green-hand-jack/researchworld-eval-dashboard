"""Publish study-key-only artifacts; restore internal request keys locally for auditing RNG."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import pandas as pd

from data import load
from study import dump


def key(dataset, field, value):
    if value is None:
        return None
    # Deterministic pseudonyms, not anonymity guarantees. Raw PUMS IDs/row indexes
    # do not ship in the results; mapping is rebuilt on locally acquired sources.
    payload = json.dumps(['shap-audit-public-key-v1',dataset,field,str(value)],separators=(',',':')).encode()
    return ('C' if field=='case' else 'U') + hashlib.sha256(payload).hexdigest()[:24]


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify(root):
    manifest = json.loads((root/'archive-manifest.json').read_text())
    if manifest.get('key_version') != 'shap-audit-public-key-v1':
        raise ValueError('Unrecognized archive key version')
    seen = set()
    for record in manifest['files']:
        rel = Path(record['file'])
        if rel.is_absolute() or '..' in rel.parts or rel in seen:
            raise ValueError(f'Invalid archive path: {rel}')
        seen.add(rel)
        f = root/rel
        if not f.is_file() or f.stat().st_size != record['bytes'] or digest(f) != record['output_sha256']:
            raise ValueError(f'Archive checksum mismatch or missing file: {rel} (fetch Git LFS files if needed)')
    if not seen:
        raise ValueError('Observation archive is empty')
    return len(seen)


def convert_file(fp, to, ds, maps):
    def conv(field,v):
        return key(ds,field,v) if maps is None else maps[ds][field][v]
    def walk(v):
        if isinstance(v,dict):
            return {k: [conv('case',x) for x in xval] if k=='background_ids' else
                    conv(k,xval) if k in ('case','unit') else walk(xval) for k,xval in v.items()}
        if isinstance(v,list):
            return [walk(x) for x in v]
        return v
    to.parent.mkdir(parents=True,exist_ok=True)
    if fp.suffix == '.parquet':
        df = pd.read_parquet(fp)
        for c in ('case','unit'):
            if c in df:
                df[c] = df[c].map(lambda v: conv(c,v))
        # Redundant raw position in public source, not needed for any summary.
        df = df.drop(columns='source_eligible_index',errors='ignore')
        df.to_parquet(to,index=False,compression='zstd')
    elif fp.suffix == '.json' and ds is not None:
        dump(walk(json.loads(fp.read_text())),to)
    else:
        shutil.copyfile(fp,to)


def archive(src,dst,source=None):
    maps = None
    if source is not None:
        verify(src)
        maps = {}
        for d in ('german','acs'):
            _,_,case,unit,_,_ = load(d,source)
            maps[d] = {}
            for label,x in [('case',case),('unit',unit)]:
                raw = set(x)
                maps[d][label] = {key(d,label,k):str(k) for k in raw}
                assert len(maps[d][label])==len(raw)
    files = sorted([p for group in ('pilot','cal','test') for p in (src/group).glob('*')
                    if p.is_file() and p.suffix in ('.parquet','.json')])
    files += sorted((src/'per_case').glob('*.parquet'))
    files += [src/n for n in ('calibration_lock.json','fidelity.json','compute_jobs.json') if (src/n).is_file()]
    assert files
    seen = []
    for f in files:
        relative = f.relative_to(src)
        ds = f.name.split('_')[0]
        ds = ds if ds in ('german','acs') else None
        if f.suffix=='.parquet':
            assert ds
        to = dst/relative
        convert_file(f,to,ds,maps)
        seen.append({'file':str(relative),'input_sha256':digest(f),'output_sha256':digest(to),'bytes':to.stat().st_size})
    if maps is None:
        dump({'key_version':'shap-audit-public-key-v1','files':seen},dst/'archive-manifest.json')


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('phase',choices=['package','restore','verify'])
    ap.add_argument('input',type=Path)
    ap.add_argument('output',type=Path,nargs='?')
    ap.add_argument('--source',type=Path)
    args = ap.parse_args()
    if ((args.source is not None) != (args.phase=='restore') or
            (args.output is None) != (args.phase=='verify')):
        ap.error('package INPUT OUTPUT; restore INPUT OUTPUT --source SOURCES; or verify INPUT')
    if args.phase=='verify':
        print(f'Verified {verify(args.input)} observation files')
    else:
        archive(args.input,args.output,args.source)
