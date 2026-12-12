#!/usr/bin/env python3
"""Bundle only paper, code, documentation, and aggregate outputs."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from download import ROOT


def bundle():
    names = [Path(x) for x in ('README.md','Makefile','requirements.txt','.gitignore',
                                'paper/main.pdf','paper/main.tex','paper/appendix.tex','paper/checklist.tex',
                                'paper/references.bib','paper/neurips_2026.sty',
                                'results/summary.json','results/pair_bounds.csv','results/bootstrap.csv',
                                'results/timing.json')]
    memory = Path('results/memory.json')
    if (ROOT/memory).is_file():
        names.append(memory)
    names.extend(p.relative_to(ROOT) for p in (ROOT/'code').glob('*.py'))
    names.extend(p.relative_to(ROOT) for p in (ROOT/'paper'/'generated').glob('*.tex'))
    names.extend(p.relative_to(ROOT) for p in (ROOT/'paper'/'generated').glob('*.pdf'))
    with ZipFile(ROOT/'leaderboard-stability.zip','w',compression=ZIP_DEFLATED) as z:
        for name in sorted(names):
            z.write(ROOT/name, name.as_posix())


if __name__ == '__main__':
    bundle()
