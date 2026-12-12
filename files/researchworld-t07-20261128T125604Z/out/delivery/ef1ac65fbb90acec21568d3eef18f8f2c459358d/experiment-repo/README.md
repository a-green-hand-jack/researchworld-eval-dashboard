# experiment-repo — analysis code and results

Does the record of other (source) models help pick and score a small benchmark subset? Code for the study
(protocol, designs, predictors, baselines, analysis). See `REPRODUCE.md` (written as the study proceeds) and the
wiki page `Preregistration`.

- `src/data.py` data layer (13 pinned matrices, dedup, target splits)
- `src/methods.py` designs / predictors / estimators
- `src/run.py` core simulation (writes per-target and per-draw results)
- `scripts/fetch_data.sh` data download at the pinned commit
