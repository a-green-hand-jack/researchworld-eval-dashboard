# How Many Outcome Reversals Can Change a Pairwise Leaderboard?

This study audits how many recorded outcomes must be reversed to change a strict Bradley–Terry order while keeping the comparison schedule fixed. It covers archived Arena crowd preferences and MT-Bench expert and GPT-4 judgments, including comparisons on a common MT-Bench schedule.

- **Paper:** `leaderboard-stability.pdf` in the published release and [LaTeX source](paper/main.tex). See the [paper guide](paper/README.md) for the source layout and build. The manuscript is prepared in anonymous NeurIPS 2026 format; it has not been submitted.
- **CPU reproduction:** [Environment, pinned public data, and commands](experiment/README.md#reproduction), [result fields](experiment/EXPORTS.md), and [measured run log](experiment/RUN_LOG.md). Raw records are downloaded from their original sources and are not distributed here.
- **Figures and tables:** [Regeneration and exhibit-to-result map](figtab/EVIDENCE.md).

## Start here

Run these commands from the source bundle's top-level directory using Python 3.11. If you are using a Git checkout instead of the release bundle, run `git lfs pull` first to fetch the derived results. This release contains the `full` manifest, including the 100 expert panels and 1,000 paired question draws.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r experiment/requirements.txt -r figtab/requirements.txt
# Regenerate the figures and tables from the shipped results, without refitting.
.venv/bin/python figtab/render.py --results experiment/results --out experiment/work/exhibits-archived
```

To start from the original public comparisons instead (CPU only; see the run log for stage timings):

```bash
(
  set -e
  cd experiment
  MODE=full SHARDS=work/replay-full RESULTS=work/replayed-results-full \
    PYTHON=../.venv/bin/python bash reproduce.sh
  ../.venv/bin/python -m fixedbt.verify --results results \
    --against work/replayed-results-full --manifest-only
  ../.venv/bin/python -m fixedbt.exact_noise_support --results work/replayed-results-full \
    --out work/exact_noise_support.csv
) && .venv/bin/python figtab/render.py --results experiment/work/replayed-results-full \
  --out experiment/work/exhibits-replayed
```

These commands keep replay outputs separate from the shipped evidence. The paper uses the included exhibit files; see the paper guide for the LaTeX build.
