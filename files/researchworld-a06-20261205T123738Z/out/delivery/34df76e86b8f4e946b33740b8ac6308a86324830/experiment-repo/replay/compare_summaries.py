"""Check regenerated result tables, allowing only validated BLAS rounding drift."""
import argparse
import csv
from itertools import zip_longest
import math
from pathlib import Path


ABS_TOL = 1e-8  # fraction units, or 1e-6 percentage points
BOOT_COLUMNS = {
    'reports.csv': {f'{k}_mae_diff_{b}' for k in ('accuracy','gain') for b in ('lo','hi')},
    'reuse_contrasts.csv': {f'{k}_{m}_diff_{b}' for k in ('accuracy','gain')
                            for m in ('bias','mae') for b in ('lo','hi')},
}


def compare(reference, regenerated):
    expected = {f.name for f in reference.glob('*.csv')}
    measured = {f.name for f in regenerated.glob('*.csv')}
    if not expected or expected != measured:
        raise ValueError(f'summary CSV sets differ: missing={expected-measured}, extra={measured-expected}')
    offsets = {}
    for file in sorted(expected):
        r, t = reference/file, regenerated/file
        if r.read_bytes() == t.read_bytes():
            continue
        if file not in BOOT_COLUMNS:
            raise ValueError(f'{file} does not match byte-for-byte')
        with r.open(newline='') as f, t.open(newline='') as g:
            x, y = csv.reader(f), csv.reader(g)
            header = next(x)
            if header != next(y) or not BOOT_COLUMNS[file].issubset(header):
                raise ValueError(f'{file}: summary headers differ')
            delta = []
            for i, (a,b) in enumerate(zip_longest(x,y),2):
                if a is None or b is None or len(a) != len(b) or len(a) != len(header):
                    raise ValueError(f'{file}:{i}: summary row structure differs')
                for k, u, v in zip(header,a,b):
                    if u == v:
                        continue
                    if k not in BOOT_COLUMNS[file]:
                        raise ValueError(f'{file}:{i}:{k} differs outside the rounding allowance')
                    u, v = float(u), float(v)
                    if not (math.isfinite(u) and math.isfinite(v) and abs(u-v) <= ABS_TOL):
                        raise ValueError(f'{file}:{i}:{k} exceeds the rounding allowance')
                    delta.append(abs(u-v))
            offsets[file] = (len(delta),max(delta,default=0.))
    return offsets


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path)
    p.add_argument('regenerated',type=Path)
    a = p.parse_args()
    offsets = compare(a.reference,a.regenerated)
    if not offsets:
        print('Summary comparison: all CSVs identical byte-for-byte.')
    else:
        for file,(count,mx) in offsets.items():
            print(f'{file}: {count} descriptive bootstrap endpoints within {ABS_TOL:g}, max delta {mx:.4g}.')
        print('All other CSV values match exactly.')


if __name__ == '__main__':
    main()
