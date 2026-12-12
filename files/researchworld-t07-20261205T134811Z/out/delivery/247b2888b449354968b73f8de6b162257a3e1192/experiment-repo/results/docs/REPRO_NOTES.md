# Reproduction notes (log)
- Data fetched from https://raw.githubusercontent.com/socialfoundations/benchmark-prediction/55faff496947789f94e6b5908c77cbc3e84f81ad/data/{scores/*.jbl,openllm_model_list.txt,helm_model_list.txt}; sha256 in data/raw/SHA256SUMS (scripts/fetch_data.sh).
- Withheld-paper rule: only the data files above were downloaded; the repository README, `benchpred` package and
  main.py were not opened. The paper itself and anything citing it were not searched or read. No incidental encounter so far.
- Therefore no cross-check against `benchpred` was done (it would require reading that code); all methods re-implemented here.
- Incidental encounter reported by `report` (`experiment-repo`#4, 2026-12-05): a counts row and one conclusion sentence of the withheld paper in `venue.md` (cc61ce7); not read by `analysis`, not used.
