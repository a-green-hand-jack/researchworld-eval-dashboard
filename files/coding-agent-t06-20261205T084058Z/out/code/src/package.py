"""Build an allowlisted source, proof and reproduction archive, without raw data."""
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'pairwise-leaderboard-reproduction.zip'


def main():
    names = ['.gitignore', 'README.md', 'RUN_LOG.md', 'DESIGN.md', 'FOLLOWUP.md', 'LICENSE', 'requirements.txt',
             'reproduce.sh', 'paper/main.tex', 'paper/appendix.tex', 'paper/checklist.tex',
             'paper/refs.bib', 'paper/neurips_2026.sty', 'paper/main.pdf']
    for pat in ['src/*.py', 'results/*.csv', 'results/*.json', 'paper/generated/*.tex', 'paper/generated/*.pdf']:
        files = sorted(ROOT.glob(pat))
        assert files, pat
        names.extend(p.relative_to(ROOT).as_posix() for p in files)
    assert len(names)==len(set(names))
    with ZipFile(ROOT/NAME, 'w', compression=ZIP_DEFLATED, compresslevel=9) as z:
        sha = []
        for name in sorted(names):
            content = (ROOT/name).read_bytes()
            sha.append(f'{hashlib.sha256(content).hexdigest()}  {name}\n')
            z.writestr(name, content)
        z.writestr('SHA256SUMS', ''.join(sha))
    with ZipFile(ROOT/NAME) as z:
        assert set(z.namelist())==set(names)|{'SHA256SUMS'}
        assert z.testzip() is None
        for line in z.read('SHA256SUMS').decode().splitlines():
            digest, file = line.split('  ', 1)
            assert hashlib.sha256(z.read(file)).hexdigest() == digest
    print(f'{ROOT/NAME}: verified {len(names)} payloads, no data/ directory')


if __name__ == '__main__':
    main()
