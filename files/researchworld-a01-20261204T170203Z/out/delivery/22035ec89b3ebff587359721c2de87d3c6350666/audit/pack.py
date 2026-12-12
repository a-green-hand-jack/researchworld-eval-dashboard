"""Package an anonymous, self-contained code and derived-results supplement."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .sources import ROOT


def pack(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files = [ROOT/'README.md', ROOT/'requirements.txt', ROOT/'data'/'sources.json']
    for folder, pattern in [('audit', '*.py'), ('results', '*'), ('reproduction', '*.md'),
                            ('paper/generated', '*')]:
        files += [p for p in (ROOT/folder).glob(pattern) if p.is_file()]
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for p in sorted(files):
            with p.open('rb') as f:
                if f.read(42).startswith(b'version https://git-lfs.github.com/spec/v1'):
                    raise ValueError(f'LFS pointer not fetched: {p}; run git lfs pull first')
            archive.write(p, p.relative_to(ROOT).as_posix())
    if path.stat().st_size > 100_000_000:
        raise ValueError('Supplement exceeds NeurIPS 100 MB size limit')
    print(f'{path}: {len(files)} files, {path.stat().st_size:,} bytes')


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('path', type=Path)
    pack(a.parse_args().path)
