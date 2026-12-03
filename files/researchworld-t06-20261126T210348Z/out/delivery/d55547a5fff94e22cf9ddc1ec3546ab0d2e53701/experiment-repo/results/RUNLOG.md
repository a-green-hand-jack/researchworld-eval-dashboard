# Run log (what has finished; updated with every push)

Raw outputs are `results/e*.csv`, `results/leverage_*.csv`; tidy tables are `results/tables/*.csv`, rebuilt by
`python3 code/scripts/analyze.py` from the raw files only.  A table row is only as complete as the raw file behind it.

State at this push (2026-11-27, ~01:15 UTC): all planned experiments have finished.
- finished: E0 (exact calibration, all sources), E0b, E1 (MT-Bench human and GPT-4 incl. tie-dropped; Arena 55k all 2,016 pairs; NBA 1947-2015, 17,700 pair-order
  conclusions), E2 (MT-Bench both, B=100; Arena B=60 over 120 pairs; NBA 1990-2015 B=30 over 30 pairs/season), E3 (all four datasets), E4 (MT-Bench, Arena,
  NBA 2000-2015), E5 (matched design), E6, leverage diagnostic.  Tables rebuilt with `analyze.py` from these files only.
- `tables/attacks.csv` and `tables/noise.csv` are in Git LFS (size); all other tables are plain CSV.
- compute record: `code/README.md` (Compute record) and `results/compute_measured.csv`.
- not done (cut, written as such in the paper): Rao-Kupper ties, Elo aggregator, Arena 140k, WebDev Arena, Arena vs LLM judge
  (potsawee: licence not stated), tau_b conclusions, rank-interval columns; tie-dropped E1 for Arena and NBA (MT-Bench only); E4 for NBA before 2000.
