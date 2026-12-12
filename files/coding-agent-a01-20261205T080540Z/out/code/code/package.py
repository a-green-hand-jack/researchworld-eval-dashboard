"""Pack the audited paper and replay materials, without upstream data/cache files."""
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from acquire import ROOT


def package():
    core = ('README.md DESIGN.md EVIDENCE.md data_sources.json requirements.txt reproduce.sh '
            'ARTIFACTS.sha256 RESULTS.sha256 paper/paper.pdf paper/paper.tex paper/appendix.tex '
            'paper/references.bib paper/checklist.tex paper/neurips_2026.sty '
            'paper/vendor/checklist-original.tex').split()
    files = [ROOT / rel for rel in core]
    for pattern in ('code/*.py', 'outputs/*.csv', 'outputs/*.json', 'paper/generated/*.tex',
                    'paper/generated/*.pdf', 'logs/*.json', 'logs/CLEAN_REPLAY.md',
                    'logs/latex-initial.log', 'logs/latex-proof.log', 'logs/latex-release.log'):
        files += sorted(ROOT.glob(pattern))
    assert len(set(files)) == len(files)
    out = ROOT / 'leaderboard-audit.zip'
    with ZipFile(out, mode='w', compression=ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(files):
            p = 'leaderboard-audit/' + f.relative_to(ROOT).as_posix()
            info = ZipInfo(p, date_time=(2026,12,5,8,0,0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = (0o100755 if f.name=='reproduce.sh' else 0o100644) << 16
            z.writestr(info, f.read_bytes(), compresslevel=9)
    with ZipFile(out) as z:
        assert z.testzip() is None
    return out


if __name__ == '__main__':
    print(package())
