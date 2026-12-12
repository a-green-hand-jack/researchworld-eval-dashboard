#!/usr/bin/env bash
# Package the reviewed paper and distributable artifacts, not third-party raw tables.
set -euo pipefail
cd "$(dirname "$0")"
py=${PYTHON:-.venv/bin/python}
"$py" - <<'PY'
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

files = [Path(s) for s in ('README.md','PROTOCOL.md','LICENSE-CODE','requirements.txt','reproduce.sh','package.sh',
    'paper/paper.tex','paper/references.bib','paper/paper.bbl','paper/neurips_2026.sty','paper/checklist.tex','paper/paper.pdf',
    'paper/official/neurips_2026.tex','paper/official/checklist.tex','paper/official/neurips_2026.sty','paper/official/neurips.zip',
    'data/processed/mteb.csv','data/processed/mteb_catalog.csv','data/processed/extraction.json',
    'results/main/COMPLETE.json','results/main/folds.json','results/main/plans.json',
    'results/main/summary/means.csv','results/main/summary/contrasts.csv',
    'logs/data.log','logs/confirm.log','logs/resources.txt','logs/independent_verify.log','logs/pdf_check.log','logs/final_replay_check.log')]
files.extend(Path('code').glob('*.py'))
files.extend(Path('paper/generated').glob('*'))
files = sorted(files)
manifest = Path('SHA256SUMS')
manifest.write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in files))
with ZipFile('research_artifact.zip','w',compression=ZIP_DEFLATED,compresslevel=6) as z:
    for p in [*files,manifest]:
        z.write(p,Path('research_artifact') / p)
print(f'Packaged {len(files)} files and the manifest.')
PY
