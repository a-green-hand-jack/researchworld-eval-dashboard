# Single-call reliability of SHAP reasons

This repository accompanies a study of whether a single budgeted SHAP explanation identifies the same signed leading feature as an exact calculation for the same model, person, score, and masking game.

| Path | Contents |
| --- | --- |
| `paper.pdf` | Built manuscript, included in a versioned release |
| `manuscript/` | LaTeX source and paper-specific declarations |
| `venue/` | Official venue template and style files |
| `references/` | Bibliography |
| `analysis/` | Experimental code, environment, public data acquisition, reproduction commands, per-case results, and run records |
| `exhibits/` | Figures, tables, generation code, and mapping from paper displays to their inputs |

The manuscript is set in the unmodified NeurIPS 2026 Main Track style (anonymous review format). See [the TeX instructions](venue/README.md) for offline dependencies and the build command. The versioned release includes the PDF built from its source revision.

Start with [the study replay instructions](analysis/README.md) for source archive versions, dependency setup, seeds, commands, and validation. The [result schema](analysis/RESULT_SCHEMA.md) defines the per-case files; the [exhibit mapping](exhibits/README.md) and [manifest](exhibits/manifest.json) trace the displayed evidence to its inputs and generator.

## Obtaining and checking the measured results

Use the version's attached delivery, not the forge's automatically generated source archive. The latter can contain Git LFS pointer text instead of the eight Parquet files under `analysis/results/`. To verify the attached files without refitting, run this from the unpacked delivery root (Python 3.11+):

```sh
python3 - <<'PY'
import hashlib, json
from pathlib import Path
root = Path('analysis/results')
files = json.loads((root / 'manifest.json').read_text())['files']
for name, expected in files.items():
    path = root / name
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if path.stat().st_size != expected['bytes'] or digest != expected['sha256']:
        raise SystemExit(f'Incomplete or changed result: {path}')
print(f'Verified {len(files)} measured-result files.')
PY
```

For readers with Git access to the source repository, the equivalent exact-version checkout is `git clone "$SOURCE_REPO_URL" study`, `git -C study checkout --detach "$SOURCE_COMMIT"`, then `git -C study lfs pull --include='analysis/results/*.parquet' --exclude='' origin`, where `SOURCE_COMMIT` is the source revision recorded for the version, not the moving branch tip. Run the same manifest check from `study/`. Do not use the analysis manifest's `run_revision` as the paper checkout revision; it identifies the original experiment invocation.
