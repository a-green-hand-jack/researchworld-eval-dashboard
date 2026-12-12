"""Check trace hashes or compare regenerated trajectories excluding timings."""
import argparse
import hashlib
from pathlib import Path

from run import read


def digest(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.glob('*/*.json.gz'))}


def compare(a, b, compare_ftz=False):
    x,y = read(a),read(b)
    for v in (x,y):
        del v['worker_wall_seconds'], v['worker_cpu_seconds']
        if compare_ftz:
            v['spec'].pop('flush_denormal',None)
        for arm in v['arms'].values():
            del arm['wall_seconds'],arm['cpu_seconds']
    if x != y:
        raise ValueError(f'non-identical scientific payload: {a}, {b}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd',required=True)
    hashes = sub.add_parser('hashes')
    hashes.add_argument('traces',type=Path)
    hashes.add_argument('checksums',type=Path)
    hashes.add_argument('--write',action='store_true')
    comp = sub.add_parser('compare')
    comp.add_argument('baseline',type=Path)
    comp.add_argument('recreated',type=Path)
    comp.add_argument('--compare-ftz',action='store_true',help='development only: allow different flush-denormal spec fields')
    a = p.parse_args()
    if a.cmd == 'hashes':
        observed = digest(a.traces)
        if not observed:
            raise ValueError('no trace files')
        text = ''.join(f'{sha}  {name}\n' for name,sha in observed.items())
        if a.write:
            a.checksums.write_text(text)
        elif a.checksums.read_text() != text:
            raise ValueError('trace inventory/hash mismatch; hydrate Git LFS and verify exact paths')
        print(len(observed),'trace hashes', 'recorded' if a.write else 'verified')
    else:
        new = digest(a.recreated)
        old = digest(a.baseline)
        if not new or new.keys()-old.keys():
            raise ValueError('recreated paths must be a nonempty subset of baseline paths')
        for key in new:
            compare(a.baseline/key,a.recreated/key,a.compare_ftz)
        print(len(new),'regenerated bundles match exactly excluding timings')


if __name__ == '__main__':
    main()
