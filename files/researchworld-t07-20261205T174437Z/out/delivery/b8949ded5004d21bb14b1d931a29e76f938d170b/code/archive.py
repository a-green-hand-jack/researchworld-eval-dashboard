"""Verify the exact case/grid inputs identified by a scientific summary manifest."""
import argparse
import hashlib
import json
from pathlib import Path


def sha256(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def input_manifest(cases, grid, infos, metas):
    """The reducer has checked metadata/payload matches before signing this roster."""
    entries = {}
    for info,meta in zip(infos,metas,strict=True):
        name = info.with_suffix('.npz').name
        entries[f'cases/{info.name}'] = sha256(cases/info.name)
        entries[f'cases/{name}'] = meta['payload_sha256']
        if grid is not None:
            entries[f'grid/{name}'] = sha256(grid/name)
    return entries


def verify_bundle(root, summary_dir=None):
    root = Path(root)
    summary = root/'summary' if summary_dir is None else Path(summary_dir)
    m = json.loads((summary/'manifest.json').read_text())
    submitted = m['input_files']
    expected = {f'{d}/{x.name}' for d,exts in (('cases',('.json','.npz')),('grid',('.npz',)))
                for x in (root/d).glob('*') if x.is_file() and x.suffix in exts}
    if submitted.keys()!=expected:
        raise ValueError(f'input manifest coverage: missing {sorted(submitted.keys()-expected)}; extra {sorted(expected-submitted.keys())}')
    for name,h in sorted(submitted.items()):
        if sha256(root/name)!=h:
            raise ValueError(f'Incorrect LFS payload or changed input: {root/name}')
    n = m['n_shards']
    if m['mode']=='locked' and (n!=235 or len(submitted)!=n*3):
        raise ValueError('Expected all locked cases and matched grid shards')
    for name,h in sorted(m['payload_files'].items()):
        if sha256(summary/name)!=h['sha256']:
            raise ValueError(f'Incorrect LFS payload or changed summary: {summary/name}')
    print(f'{m["mode"]}: {n} fit shards; {len(submitted)} verified case/grid files and {len(m["payload_files"])} summary CSVs')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,help='Location of cases/, grid/, and summary/ in the replay bundle')
    p.add_argument('--summary',type=Path,help='Separate summary directory, if not at root/summary')
    a = p.parse_args()
    verify_bundle(a.root,a.summary)
