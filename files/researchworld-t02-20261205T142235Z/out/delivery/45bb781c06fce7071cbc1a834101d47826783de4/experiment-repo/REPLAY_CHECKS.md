# Reproduction checks performed

These are verification runs, not additional samples in the study. A successful subset replay does not assert bitwise reproducibility on other processors or replacements for the pinned libraries.

1. Installed `requirements.lock` into a fresh Python 3.11.2 virtual environment with no system site packages. `pip check` reported no broken requirements. Ran the seven endpoint/data/optimizer/interval unit tests and regenerated both toy blocks for each of the four smoke waves (`x y z s`) with one worker, then compared against the original two-worker smoke run using `code/verify_replay.py compare`: all eight non-timing bundles matched exactly. Reduction of the fresh run verified 60 case-by-rule rows, 26 paired-block-by-rule rows, and 73 contrast rows. These are deliberate toy contract tests, not research results.
2. Cloned paper `dev` into a fresh checkout, hydrated `experiments/traces/` from Git LFS, and reused the clean dependency environment. From `experiments/`, regenerated one **actual calibration** bundle (`ref1`, block 10101; `--shard 0/4` in the reference wave); all scientific fields exactly matched the released trajectory excluding only times. The worker consumed 10.867 CPU seconds on this host in that one-worker replay (not a forecast for hardware elsewhere).
3. In the fresh checkout, regenerated the frozen confirmation manifest from the hydrated calibration and paired extended-planning traces, including the already measured metadata and exact numerical profile comparison. `cmp` reported byte-identical output against `protocols/confirmation.json`:

```sh
mkdir -p replay
python code/plan.py --traces traces --reference protocols/calibration.json \
  --planning protocols/planning-extended.json --planning-wave planning2 \
  --out replay/confirmation.json
cmp protocols/confirmation.json replay/confirmation.json
```

4. In the fresh checkout hydrated at delivery revision `f9475526475e2509cb5848df90d782010cfe2645`, verified all 247 archived trace SHA-256 digests at that stage, then re-reduced the complete primary + stage traces in the clean environment. All six output files (`summary.json`, the four CSVs, and `curves.csv.gz`) matched byte-for-byte. Independently regenerated a genuine native **confirmation** block (30101, all four widths; `--shard 0/96`), and matched its scientific payload exactly excluding only times. The replay worker consumed 145.669 CPU seconds, recorded separately in `logs/replay-primary.jsonl`; it contributed no paths to the estimates.

5. At complete scientific delivery revision `ef29482a37cfd3fe1a4fd5d65dbb55d6bf720be6`, hydrated the clean checkout and verified all **463** trace SHA-256 digests. Running the documented reducer across all seven scientific waves (including the 48,000-update replay) verified 3,456 case-by-rule rows, 1,536 paired-block-by-rule rows and 157 contrasts; all **six** published result exports were again byte-identical. This final all-wave check reduced archived traces rather than retraining every run; the underlying independent training replay check is item 4.

The above audits are separate from the result replay procedures described in `README.md`. Measured worker timing logs, missed/failed job submissions and protocol changes are listed separately in `DEVIATIONS.md` and `logs/`.
