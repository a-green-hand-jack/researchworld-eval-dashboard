"""Verify a collected delivery archive against a materialized matching git tree and system proof."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile


def sha(path):
    with path.open('rb') as fh:
        return hashlib.file_digest(fh, 'sha256').hexdigest()


def check(tar_path, source, proof, out):
    git = ['git', '-C', str(source)]
    head = subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()
    tree = subprocess.check_output([*git, 'rev-parse', 'HEAD^{tree}'], text=True).strip()
    tracked = subprocess.check_output([*git, 'ls-tree', '-rz', '--name-only', head]).decode().rstrip('\0').split('\0')
    expected = {name: source / name for name in tracked}
    assert 'paper.pdf' not in expected
    expected['paper.pdf'] = proof
    dirs = {str(p) for path in expected for p in PurePosixPath(path).parents} - {'.'}
    if out.exists() or out.is_symlink():
        raise ValueError('Extraction destination must not already exist')
    with tarfile.open(tar_path, 'r:gz') as tar:
        names = set()
        found = {}
        for member in tar.getmembers():
            n = member.name
            assert n not in names and not n.startswith('/') and all(x not in {'.','..',''} for x in n.split('/')), n
            names.add(n)
            if member.isdir():
                assert n in dirs, n
            else:
                assert member.isfile() and n in expected, n
                path = expected[n]
                assert path.is_file() and not path.is_symlink() and member.size == path.stat().st_size, n
                with tar.extractfile(member) as fh:
                    h = hashlib.file_digest(fh, 'sha256').hexdigest()
                assert h == sha(path), n
                found[n] = [member.size, h]
        assert set(found) == set(expected), set(expected)-set(found)
        out.mkdir(parents=True)
        for n in found:
            dest = out / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(n) as fh, dest.open('xb') as target:
                shutil.copyfileobj(fh, target)
    got = {str(p.relative_to(out)) for p in out.rglob('*') if p.is_file()}
    assert got == set(expected)
    assert all(sha(out / n) == info[1] for n, info in found.items())
    lfs = subprocess.check_output([*git, 'lfs', 'ls-files', '-l', head], text=True).splitlines()
    for line in lfs:
        oid, name = re.match(r'([0-9a-f]{64}) [-*] (.+)$', line).groups()
        assert found[name][1] == oid, name
    return {'archive_sha256':sha(tar_path), 'source_head':head, 'source_tree':tree,
            'proof_sha256':found['paper.pdf'][1], 'files':len(found), 'lfs':len(lfs),
            'members':found}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ['archive','source','proof','out']:
        parser.add_argument(field,type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.archive,args.source,args.proof,args.out),indent=2))
