# Predicting Unrun Benchmark Scores: Whole-Task Panels under Lineage Blocking

This study evaluates how well a small panel of whole tasks predicts unrun benchmark scores from an incomplete leaderboard archive. MTEB embeddings are the primary testbed; Open LLM Leaderboard v2 is a separate generative scope check.

- **Paper:** [`paper/paper.pdf`](paper/paper.pdf) in the release; [`paper/main.tex`](paper/main.tex) is the NeurIPS 2026 Main Track LaTeX entry point. The technical appendices and official checklist are included in the PDF.
- **CPU reproduction and data:** [`analysis/README.md`](analysis/README.md) gives locked dependencies, pinned acquisition, commands, seeds, measured runtimes, failure notes and case schemas. The release includes the MTEB case truths and reproducible retrieval of original OLL truths from the pinned upstream table. On a Git checkout, retrieve the bulk artifacts with `git lfs pull`.
- **Figures and tables:** [`figures/README.md`](figures/README.md) gives regeneration commands and maps the displays to the result files.
- **Sources:** [`sources/prior-work.md`](sources/prior-work.md) lists the directly consulted literature and the role it plays in the study.

The document build is declared in [`.forgejo/document.json`](.forgejo/document.json); it runs from the repository root with TeX Live, `latexmk` and BibTeX, and uses the supplied official style. Neither rebuilding the PDF nor inspecting the released summaries requires re-running benchmarks on models.

## Render the figures and tables from a fresh replay

After running `analysis/reproduce.py`, set `WORK` to its workspace and run the following from the repository root in the reproduction environment with the Matplotlib version in `figures/README.md`. This stages the regenerated inputs without changing the released artifacts. The generator verifies them against the released checksums before rendering.

```sh
python3 - "$WORK" <<'PY'
import json
from pathlib import Path
from shutil import copyfile
import sys

work = Path(sys.argv[1])
staged = work / "display-inputs"
inputs = json.loads(Path("figures/display_manifest.json").read_text())["input_sha256"]
for name in inputs:
    subdir, filename = name.split("/", 1)
    source = work / ("matrix" if subdir == "data" else "results") / filename
    dest = staged / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, dest)
for name in ("config.py", "artifact_manifest.json"):
    copyfile(Path("analysis") / name, staged / name)
PY
python3 figures/scripts/generate.py --analysis "$WORK/display-inputs" --out "$WORK/displays"
diff -r figures/assets "$WORK/displays/assets"
diff -r figures/tables "$WORK/displays/tables"
cmp figures/display_manifest.json "$WORK/displays/display_manifest.json"
```
