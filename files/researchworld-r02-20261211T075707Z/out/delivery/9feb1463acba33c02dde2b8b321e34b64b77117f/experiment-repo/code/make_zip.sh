#!/bin/bash
# Builds the anonymised code+results ZIP of the release (venue: one ZIP, <= 100 MB, no .git, no author/institution names).
# contents: the delivered paths code/, results/, REPRODUCE.md (figure and paper sources are the other roles' paths)
# usage (from a checkout of this repository or of the delivery (paper-repo dev), after `git lfs pull`): bash code/make_zip.sh OUT.zip
set -e
out="${1:-code_and_results.zip}"
git lfs pull >/dev/null 2>&1 || true            # real per-case files instead of LFS pointers
rm -f "$out"
git ls-files -z | grep -z -e '^code/' -e '^results/' -e '^REPRODUCE.md$' | python3 -c "
import sys, zipfile
names = [n for n in sys.stdin.buffer.read().decode().split('\0') if n]
with zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n in names: z.write(n)
" "$out"     # python zipfile: the zip binary is not installed everywhere
# checks: size, no .git, no LFS pointer files, one parquet file opens
python3 - "$out" <<'PY'
import sys, zipfile, io
z = zipfile.ZipFile(sys.argv[1])
names = z.namelist()
mb = sum(i.file_size for i in z.infolist()) / 1e6
assert not any(n.startswith('.git') or '/.git' in n for n in names), 'git metadata in zip'
bad = [n for n in names if z.read(n)[:40].startswith(b'version https://git-lfs')]
assert not bad, f'LFS pointer files in zip: {bad[:3]}'
pq = [n for n in names if n.endswith('.parquet')]
import pandas as pd
df = pd.read_parquet(io.BytesIO(z.read(pq[0])))
print(f'{len(names)} files, {mb:.1f} MB uncompressed; opened {pq[0]}: {df.shape}')
PY
ls -l "$out"
