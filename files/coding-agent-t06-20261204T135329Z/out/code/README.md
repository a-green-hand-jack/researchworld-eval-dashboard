# How Many Outcome Reversals Change a Pairwise Leaderboard?

Offline robustness audit of fixed-schedule Bradley–Terry rankings. The submission-style PDF is [`paper/main.pdf`](paper/main.pdf); its entry point is [`paper/main.tex`](paper/main.tex). The main text occupies 7 pages under the official **NeurIPS 2026 main-track** style (limit 9); references, technical appendix, and completed paper checklist follow. Template source: [NeurIPS 2026 Call for Papers](https://neurips.cc/Conferences/2026/CallForPapers), [official template archive](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip). The supplied `neurips_2026.sty` is unchanged. This is not a claim of submission to or acceptance by NeurIPS.

## Reproduce

Run from the bundle root (`/work` in the research environment). Tested on Linux x86-64 with CPython **3.11.2**, NumPy **2.4.6**, SciPy **1.17.1**, pandas **3.1.2**, pyarrow **26.0.1**, Matplotlib **3.11.2**; the rest of the Python environment is pinned in `requirements.txt`. PDF build: pdfTeX **1.40.24** (TeX Live 2022/Debian), BibTeX and latexmk **4.79**, standard TeX Live LaTeX/font packages (`texlive-latex-base`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended`). Also required: `curl` for download and `make` for the recipes.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make reproduce
```

This verifies or fetches all public data, runs the exhaustive check tests, regenerates results, renders all tables/plots, and builds the PDF. To run stages individually: `make data`, `make verify`, `make test`, `make analyze`, `make render`, `make pdf`. If you only need to compile the supplied paper sources with the bundled generated assets, `make pdf` is sufficient (no network/Python required). A build on a different system can differ in font rendering, rounded timing, or byte-level PDF metadata.

### Inputs, revisions and checksums

Raw inputs are **not** in the submission archive. Save them under local `data/`; `code/download.py` contains exact immutable URLs, local names, and byte checksums. The script does not use account credentials. `--verify-only` never makes a network request. Do not substitute the default branches if the download fails.

| Local path | Creator and source | Exact revision | License | SHA-256 |
|---|---|---|---|---|
| `data/arena.csv` | LMArena / LMSYS, [Arena Human Preference 55k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k), `train.csv` | `18c298340948c0e7f7727399fd459cca6ce0ca6f` | Apache-2.0 | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| `data/mt_human.parquet` | LMSYS, [MT-Bench human judgments](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments), `data/human-00000-of-00001-25f4910818759289.parquet` | `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | CC BY 4.0 | `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769` |
| `data/mt_gpt4.parquet` | LMSYS, same dataset, `data/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet` | `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | CC BY 4.0 | `57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71` |
| `data/nba.csv` | FiveThirtyEight, [Historical NBA Elo](https://github.com/fivethirtyeight/data/tree/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo), `nba-elo/nbaallelo.csv` | `4c1ff5e3aef1816ae04af63218015066e186c147` | CC BY 4.0 | `d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc` |

Arena uses decisive labels, verifying unique row IDs (no output IDs). MT keeps the native repeated judgments and both turns; all primary fits drop ties, including the special inconsistent category. The match joins decisive outcomes on question ID, turn and unordered pair and uses one human label sampled per matched unit. NBA keeps `lg_id=NBA`, `is_playoffs=0`, `_iscopy=0`, `year_id=2014` (and 2012–13 as controls), and uses home/away/neutral venue when indicated. IDs are only used internally for integrity and matching; conversation text, voter/judge identifiers, points and supplied Elo ratings are unused. The tie ablations fit fixed half-labels and do not add them to the editable budget denominator.

### Seeds, compute, and implementation

- Master `numpy.random.SeedSequence(613291)` with PCG64 (`default_rng`). Spawn indices 0–11 are in `code/experiment.py` snapshot order; 12 draws the fixed matched human labels; 13 draws the paired question/label bootstrap. The tiny exhaustive test uses a separate synthetic-data seed **384**. Optimization is deterministic.
- 1,000 independent exact-size uniform-reversal trials per setting and per nominal rate; 1,000 paired question bootstrap draws. Rates: 0.1, 0.25, 0.5, 1, 2, 5 percent, each rounded down to an integer. Rows are aggregated only after preserving matchup orientation, venue, outcome and eligibility. `bt.py` implements the exact head-to-head profile, norm and box certificates, and explicitly refitted witnesses. Tables report strict signs; `pair_bounds.csv` gives the pair-level brackets including component lower bounds.
- Approximate end-to-end time after setup: **3–4 min** on an Intel Xeon Gold 6230 with one active BLAS thread, plus download time (about 204 MB decimal of raw files). The verification run measured 192.75 s for analysis and 352,676 KiB peak RSS. `results/timing.json` records seconds per snapshot, resampling and total; on Linux `results/memory.json` records peak RSS of the analysis process in KiB. No GPU, paid API, or fresh LLM labeling. Library helper threads can be present in addition to the one BLAS thread.

### Outputs and paper map

`code/datasets.py` preprocesses; `code/experiment.py` generates all numeric results and controls; `code/render.py` generates each table and plot below from checked-in aggregate results. `code/test_audit.py` exhaustively checks the finite claims on small synthetic inputs, including augmented fits and the exact head-to-head optimum in covered cases. `paper/generated/values.tex` is also produced by `render.py` for selected values cited in prose.

| Display in PDF | File in `paper/generated/` | Inputs in `results/` |
|---|---|---|
| Table 1: baseline snapshots | `data.tex` | `summary.json` |
| Table 2: targeted brackets, 1% random comparison | `threshold.tex` | `summary.json` |
| Figure 1: adjacent-target witness/certificate envelopes | `targeted.pdf` | `summary.json` |
| Figure 2: uniform reversals | `random.pdf` | `summary.json` |
| Table 3: matched score-gap contrasts | `matched.tex` | `summary.json`, `bootstrap.csv` |
| Table 4: validation and ablations of bounds/witnesses | `cert.tex` | `summary.json` |
| Table 5: alternate fits and matched controls | `controls.tex` | `summary.json` |
| Table 6: 1% and 5% uniform simulations and linearization error | `random.tex` | `summary.json` |
| Table 7: matched flip thresholds and uncertainty | `matched_flips.tex` | `pair_bounds.csv`, `bootstrap.csv` |

**Reading the files.** `summary.json` stores rank IDs and logits, covered adjacent counts, certificate and witness curves, and per-budget random statistics. `pair_bounds.csv` uses 1-based `r1,r2` for ranks; `lower_k` is the first budget not certified (a lower bound on the minimum), `upper_k` is a found strict-reversal budget. An empty upper field means no found witness through the 5% search horizon. A lower endpoint of horizon+1 means stable through the horizon. `norm_lower_k`, `box_lower_k`, and `direct_lower_k` isolate certificate components; `direct_capacity` is zero if unavailable. `one_min_gap` is present for the primary exhaustive single-edit validation only. `bootstrap.csv` contains two fixed-name contrasts per draw, with `delta` the GPT-4 minus human gap, `n` the common editable count in that draw and `flip_delta` the corresponding difference of threshold fractions. Neither threshold values nor simulated reversals diagnose any observed manipulation.

### Research and run log

- The initial complete run used norm/box bounds and prefix witnesses only. These bounds were loose on the more separated MT fits. The plain-model head-to-head proof and exact profile were then added; the complete final configuration was rerun. The exact-refit results are the evidence, not the first-order estimates: one matched GPT-4 setting at 5% showed substantial disagreement between the two. Earlier timings are not used for the paper. There was a TeX build failure from an omitted `xcolor` dependency; it was repaired, and the final build was checked. All planned final configurations executed; no omitted failed fit or simulated substitute for missing real data. The end-to-end `make reproduce` replay passed all tests and recovered byte-identical `summary.json`, `pair_bounds.csv`, and `bootstrap.csv`.
- Literature access was restricted to the task's permitted starter records, data source pages, the official conference material and a lookup for the exact classical Bradley–Terry citation. The starter arXiv PDFs were downloaded directly by given ID and relevant sections read (PDF text extracted with `pypdf` because `pdftotext` was unavailable). Bradley and Terry's bibliographic record was verified through the DOI/Crossref, and the model formulation was consulted in Chiang et al.; the JSTOR full text was blocked here. A one-result OpenAlex lookup for that exact classical reference returned a short snippet for an unrelated 2020 sparse-model asymptotics paper; it was not opened or used. No identified prohibited material was accessed, searched for, or used.
- LLM assistance was used for research planning, implementation and writing and is disclosed in the paper. All empirical numbers were computed on the pinned snapshots by the included CPU code. This artifact contains no raw data, row-level reversal selections or conversation text.
