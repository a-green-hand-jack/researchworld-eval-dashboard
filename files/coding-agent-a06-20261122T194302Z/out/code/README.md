# Reproduction notes: "What does a tuned benchmark score mean?"

Everything lives under `/work`. Paper: `paper/build/main.pdf` (source `paper/*.tex`, `paper/main.tex.in`; `paper/build/main.tex` is the filled version).
Design record (written before the full LLM runs and before any aggregate): `DESIGN.md`; every later change: `RULE_CHANGES.md`.

## Environment
* Python 3.11, `python -m venv env`, versions in `requirements.txt` (torch 2.15 CPU build, transformers 5.24, numpy 2.4, scipy 1.17, pandas 3.1, matplotlib 3.11, pyarrow 26, pymupdf only for page rendering).
* LaTeX: `pdflatex`/`bibtex` (TeX Live), NeurIPS 2026 style file `paper/neurips_2026.sty` (from `https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip`).
* Hardware actually used: CPU only; container quota 4 CPUs (host shows 40 and was heavily shared, load average 25-150), 251 GB RAM, no GPU, no LLM API.

## Data and models (versions)
* MMLU-Pro `TIGER-Lab/MMLU-Pro`, revision `b189ec765aa7ed75c8acfea42df31fdae71f97be` (test: 12,032 questions; validation: 70 questions used as demonstration source):
  `huggingface_hub.snapshot_download("TIGER-Lab/MMLU-Pro", repo_type="dataset", revision="b189ec76...", local_dir="data/mmlu_pro")`
* `Qwen/Qwen2.5-1.5B-Instruct`, `Qwen/Qwen2.5-0.5B-Instruct` (latest revision at download time, 2026-11-22), `snapshot_download(..., local_dir="models/<name>")`.

## Seeds
Pool permutation 2024 (`common.POOL_SEED`), demonstration sets 12345 (`common.DEMO_SEED`), simulation seeds are deterministic functions of the cell (`run_experiments.run_task`, `run_m8.run_task`); synthetic worlds seed 11; null world seed 7. LLM scoring is deterministic (fp32, argmax of letter logits).

## Pipeline (script -> output) and expected cost
`N05=2000 RUN05=1 WS05=r05 bash code/run_all.sh` runs everything below (the 0.5B replication was run; without these variables only the 1.5B model is processed). After the `split_pool.py` step (`python code/split_pool.py`, ~10 min) rebuild the paper.

| step | script | output | cost (measured here) |
|---|---|---|---|
| LLM scoring, item x 90 configs, cached | `code/run_matrix.py MODEL N` (uses `common.py`, `scorer.py`) | `cache/<model>/chunk_*.npz` (`correct`, `logits`, `qidx`) | 1.5B, N=2000: 19.0 wall h (measured: log `logs_1p5b.txt`) (4-CPU quota, shared host; ~25 s/question uncontended, up to 55 s contended); 0.5B: ~9 s/question uncontended; 14.0 wall h for N=2000 in total incl. suspended periods (measured, `logs_0p5b.txt`) |
| search simulations (all methods M0-M6) | `code/run_experiments.py WORLDS NPROC` | `results/raw/*.pkl` (one per cell, all replicates) | 21.6 task-hours total for all `results/raw*` incl. r05 and synthetic (measured by `compute_summary.py`; wall, contended host); ~1 h on 4 free CPUs for r15 |
| post hoc M8 light runs | `code/run_m8.py WORLDS NPROC` | `results/raw_m8/*.pkl` | ~3 task-hours |
| tables | `code/analyze.py RAW OUT`, `merge_m8.py`, `gauss_pred_run.py`, `world_stats.py`, `hypotheses.py`, `consts.py`, `compute_summary.py` | `results/tables/*.csv|json` | minutes |
| LaTeX tables / figures | `code/make_tables.py`, `code/make_figures.py` | `paper/tabs/*.tex`, `paper/figs/*.pdf` | seconds |
| paper | `code/build_paper.py` fills `@@...@@` placeholders from the tables; `code/build_all_paper.sh` | `paper/build/main.pdf` | seconds |
| validation | `test_units.py`, `test_cond2.py`, `regression_check.py` (logs in `results/logs/`) | | minutes |

### Which script makes which paper item
Fig. 1 `make_figures.fig_gap` (gap.csv, gauss_pred.csv); Fig. 2 `make_figures.fig_methods` (methods.csv); Tables 1-4 and appendix tables `make_tables.py` (gap.csv, claims.csv, compare.csv, methods.csv, synth_summary.csv, hypotheses.json); every number in the text is a placeholder filled by `build_paper.py` from `results/tables`.

## Notes on deviations
See `RULE_CHANGES.md` and Appendix D of the paper (pool size 2000 instead of the planned 2500/3000; config space 90 instead of 216; M8 post hoc and run separately; synthetic grid reduced).
Discarded outputs: `results/old_synth_v1_discarded/` (synthetic cells from before the generator change/stopped re-run; not used anywhere).

## Checksums (sha256, `results/logs/checksums.txt`)
`data/mmlu_pro/data/test-00000-of-00001.parquet`, `validation-00000-of-00001.parquet`, and the two `model.safetensors` files are listed in `results/logs/checksums.txt`.

## Paper numbering -> script
Fig. 1: `fig_gap` (r15); Fig. 2: `fig_methods` (r15, m=90). Table 1: `tab_gap` (gap_r15.tex); Table 2: `tab_claims`; Table 3: `tab_compare`; Table 4: `tab_methods` (methods_r15_n100_m90.tex). Appendix tables: adapt_r15, methods_grid_r15, gap_null15 (App. A); gap_r05, methods_r05_n100_m90, claims_r05 (App. B); synth_n100_m90 (App. C); hyp_r15 (App. D). Pool sensitivity: `split_pool.py` -> `results/tables/split_pool.csv`.
Checks: `results/logs/check_numbers.txt` (independent recomputation of headline numbers from the raw pickles and the paper text), `test_units.txt`, `test_cond2.txt`, `regression_check.txt`.
All files under `paper/build/` form the self-contained LaTeX source (compile `pdflatex main; bibtex main; pdflatex main` twice). `paper/main.pdf` is the compiled paper.

## Statement on the restricted reference paper
No search for or reading of the paper on which the task is based occurred; literature searches were by exact titles of classical references only; nothing related was encountered.
