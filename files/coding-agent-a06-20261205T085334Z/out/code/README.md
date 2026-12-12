# A Score Is Not an Audit — reproduction artifact

- **Paper:** [`paper.pdf`](paper.pdf), [`paper.tex`](paper.tex), [`checklist.tex`](checklist.tex), [`references.bib`](references.bib), and [`generated/`](generated/). The submission-mode NeurIPS 2026 Main Track style and checklist came from the [official 2026 call](https://neurips.cc/Conferences/2026/CallForPapers) ([formatting ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`). The style is unchanged. The checklist is filled, not replaced. The official limit is nine content pages, excluding references, appendix and checklist.
- **Research inputs:** [`PROTOCOL.md`](PROTOCOL.md) records the primary layout before test scoring. [`results/real_panel.csv`](results/real_panel.csv) holds our original predictions, not numbers downloaded from a leaderboard. [`results/primary_episodes.csv`](results/primary_episodes.csv) holds the case data for the primary replay; `real.json` and `sim.json` contain complete summaries including support and intervals. See [`NOTICE.md`](NOTICE.md) for the asset record.
- **No credentials or GPU are required.** The quick replay starts from these predictions. The full replay regenerates them with public model weights and public questions. Neither replay attempts to recreate LLM pretraining or extrapolate to a different decoder or population.

## Environment

Measured on Linux x86-64, Intel Xeon Gold 6230, cgroup quota of 4 CPU cores and allocation limit of 16 GiB (not measured memory requirement), Debian GCC/G++ 12.2.0, Python 3.11.2, CMake 3.31.6, `llama.cpp` b5092, NumPy 2.2.6, SciPy 1.15.3, PyArrow 19.0.1, Matplotlib 3.10.3, PyMuPDF 1.25.5, pdfTeX from TeX Live 2022 and latexmk 4.79. `requirements.txt` pins Python dependencies. The TeX installation needs LaTeX, natbib/plainnat, booktabs, graphics, AMS packages, Latin Modern, lineno, microtype, and hyperref. The full replay additionally needs `g++`, `make`, `curl`, `sha256sum`, `tar`, and about 2 GB working storage. CPU affinity in the measured environment was `4-7` for the first inference invocation, `12-15` for its suffix, and `8` for simulation/real analysis; omit `taskset` or adapt CPU IDs on systems where they are not assigned. Hardware-specific quantized kernels can differ in predictions near a decision boundary; the included cache is the exact input to published analyses.

From the root of the unpacked artifact:

```sh
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c MANIFEST.sha256                    # before modifying files
.venv/bin/python code/test_exact.py
.venv/bin/python code/verify.py results         # independent per-episode joins, ~seconds
mkdir -p replay
.venv/bin/python code/analyze.py real --out replay
.venv/bin/python code/analyze.py sim --out replay
cmp results/primary_episodes.csv replay/primary_episodes.csv
cmp results/real.json replay/real.json
cmp results/sim.json replay/sim.json
.venv/bin/python code/render.py --results replay --logs logs
.venv/bin/python code/checklist.py
latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex
.venv/bin/python code/check_pdf.py paper.pdf
```

Quick replay on this CPU is on the order of tens of seconds, after dependencies are installed. `code/render.py` reads the *original* timed stage logs when building the published displays. Timing values then remain identical when rebuilding from the cache. Rebuilds may have different PDF metadata; document content, rather than a fresh PDF SHA, is the comparison object. For quantitative JSON discrepancies across library versions check the integer support and selected identities before comparing rounded values or tiny floating-point differences.

## Full inference replay

Run the following from the root after dependency setup. Use a fresh output directory, keeping the evidence delivered with the paper intact.

```sh
bash code/fetch.sh
bash code/build.sh
mkdir raw_replay
p=.venv/bin/python
$p code/panel.py prepare inputs/validation.parquet 25 raw_replay/probe.bin
{ time .deps/infer inputs/qwen.gguf raw_replay/probe.bin raw_replay/probe.csv 4; } \
  >raw_replay/pilot.log 2>&1
$p code/panel.py score inputs/validation.parquet 25 raw_replay/probe_panel.csv \
  --predictions raw_replay/probe.csv
$p code/panel.py prepare inputs/test.parquet 512 raw_replay/test.bin
{ time .deps/infer inputs/qwen.gguf raw_replay/test.bin raw_replay/predictions.csv 4; } \
  >raw_replay/main.log 2>&1
$p code/panel.py score inputs/test.parquet 512 raw_replay/real_panel.csv \
  --predictions raw_replay/predictions.csv
cmp results/real_panel.csv raw_replay/real_panel.csv
$p code/analyze.py real --panel raw_replay/real_panel.csv --out raw_replay
```

`fetch.sh` checks the complete model and two parquet files with SHA-256. It fetches the MMLU-Pro dataset revision `b189ec765aa7ed75c8acfea42df31fdae71f97be` and the official Qwen2.5-0.5B-Instruct-GGUF Q4_K_M at revision `9217f5db79a29953eb74d5343926648285ec7e67`. `build.sh` checks the llama.cpp release archive by hash. Data in the binary inference stream include item IDs, option counts, and formatted questions/options only; `panel.py score` joins gold labels afterward. The score step refuses incomplete predictions, mismatched IDs, and invalid options. Inference progress is committed in flushed blocks. If a run stalls, first confirm it no longer progresses and terminate it, then use `code/resume.py suffix FULL.bin REMAINING.bin PREFIX.csv` to identify the untouched suffix. Decode with the same binary and a fresh output path, then `code/resume.py merge FULL.bin JOINED.csv PREFIX.csv SUFFIX.csv` before scoring. This validates every row ID and refuses an incomplete join. The measured main inference, including a terminated invocation, took on the order of 20 wall minutes on this CPU (exact timed sum in `logs/main.log` and the paper); cold compilation took minutes. Downloads depend on the connection and are not counted as inference. The validation split uses distinct IDs and has no verbatim question overlap with test. No validation score was used to select prompts, and the 512 real items were fixed before test scoring.

**Seeds.** Panel shuffle `781003` after sorting each data split by question ID; real split orders `11593`; synthetic panels/split orders `240915` via NumPy `SeedSequence` spawning independent child streams. Candidate and letter tie-breaks are deterministic lowest index. Within an episode, the indexes for each tune size are the first `n` of that episode's order and the audit is the next `h`; the corresponding datasets may share indexes *across* procedures, not between search and audit within a procedure.

## Display provenance and file schemas

| Paper display | Regeneration | Source evidence |
|---|---|---|
| Fig. 1 (optimism) | `code/render.py` → `generated/optimism.pdf` | Diagnostic real grid and paired fixed-margin synthetic panels |
| Table 1 (point estimates) | `code/render.py` → `generated/scores.tex` | `real.json`, primary scores, complement totals and matched-slot comparator |
| Table 2 (accuracy intervals) | `code/render.py` → `generated/coverage.tex` | `real.json`, coverage counts and widths |
| Table 3 (decisions) | `code/render.py` → `generated/decisions.tex` | `real.json`, approvals, positive targets and false approvals with support |
| Table 4 (simulations) | `code/render.py` → `generated/simulations.tex` | `sim.json`, six separate panels per simulation condition |
| Appendix prompt bank | `code/render.py` → `generated/prompts.tex` | Literal arrays in `code/infer.cpp`; fixed design, not an empirical table |
| In-text empirical values | `code/render.py` → `generated/macros.tex` | `real.json`, `sim.json`, `logs/{main,pilot,sim,real}.log` |

`real_panel.csv`: 0-based gold and predictions `p0...p15`, original MMLU-Pro ID/category and option count, number of physically evaluated trie token positions, and number of input tokens if prefixes were not shared. It contains no question prose or freeform generations. `primary_episodes.csv`: 0-based row positions in the retained panel (not MMLU-Pro IDs), the winner, rates in [0,1] or differences in [−1,1], paired counts, p-values at both looks, stage sample size, approval flags, and interval endpoints. The CSV order stores 128 positions for reuse across the diagnostic tuning-size grid. JSON `k/n` fields are event counts and their eligibility denominator; zero denominator gives `null`, not zero. RMSE intervals transform the mean squared-error interval. Synthetic JSON panel ranges are not confidence intervals or evidence about additional independently trained models.

## Engineering, checks, and incomplete work

- We first tested the validation acquisition → decode → score path and ran exact enumeration and the full episode-join fixture before launching the simulation batch. The simulation smoke run used one panel per design and twelve splits, separate from the final simulation output. Whole-benchmark MMLU-Pro inference, other models, alternative quantization, and multi-stage prompts were not run; the real study covers the fixed panel and decoder only.
- The main process stopped making progress after its 475-row flush; the input offset also stopped advancing while CPU time continued. We terminated it (exit 143), verified the 475 persisted IDs against the locked order, and evaluated the 37-row suffix with the same binary and thread count in a fresh output file. No item was excluded or filtered by score. The combined stage time includes the interrupted work and replay; output counts cover only the completed panel. `logs/{main_attempt,suffix,main}.log` are the underlying records. Failure cause was not isolated.
- The former NeurIPS style subpage and an optional llama.cpp release API lookup returned 404; we used the current official call's archive and pinned b5092 source. An initial short-timeout CMake build did not complete; the same build tree was resumed only after the first attempt was gone. Two diagnostic link commands used the wrong library flag before the absolute-file link succeeded. These engineering failures did not replace the scientific scenario or its locked cases.
- The fixture reconstructed the first validation prompt with shared and unmerged prefixes (`INFER_FLAGS=-DLOGITS_FIXTURE` and `INFER_FLAGS='-DLOGITS_FIXTURE -DUNMERGED_FIXTURE'` with different `INFER_BIN` values under `.deps/`, one thread, `prepare ... 1`). Table-cell predictions in the final run use shared prefixes throughout. For that item the two layouts agree for 14/16 candidate choices and differ on two top letters; option-score differences in the fixture can be seen in `logs/{merged,unmerged}_values.log`. This is a negative engineering result, not a paired accuracy experiment. The measured pipeline was kept fixed. Logical evaluation slots do not demonstrate physical speedup, especially if exact replication requires a particular batch shape.
- `code/test_exact.py` uses independent exhaustive permutation/subset checks on small populations. `code/verify.py` independently reduces the retained primary cases using sets, including baseline equality, finite complement targets, and exact approval counts. `code/check_pdf.py` checks pagination, expected displays, and link annotations. See `VERIFICATION.md` for the completed release checks and their scope.
- The research agent used named starter works, direct public model/benchmark metadata, the model technical report, and official conference material. It did not search for the prohibited paper or for topical papers about this task; no prohibited content was encountered. Named direct citations were consulted via their public abstracts (and in overlapping cases, the relevant paper sections); bibliographic URLs are in `references.bib`. No external research results enter the experiment tables.
