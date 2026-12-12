# Width and delayed generalization on modular addition

**Paper:** [`paper/main.pdf`](paper/main.pdf); build entry point [`paper/main.tex`](paper/main.tex). NeurIPS 2026 main-track anonymous format, including the completed official checklist. 8 content pages; references, technical appendix and checklist follow. English paper; Chinese summary below.

**主要结果。** 在模 31 加法、45% 训练数据、AdamW 权重衰减 0.5 的主设置中，宽度从 32 增到 256，原始留出集的 99% 阈值在截断的训练时钟上平均提前 5,859 步（配对 95% CI：5,802–5,917），而轨道平均后的阈值只提前 305 步。去掉样本自身及全部训练样本后，轨道信号的提前幅度为 816 步，仍小于原始预测的提前幅度。减半偏离模加对称性的分量在第 1,000 步显著改善留出集表现（不重新训练）。不加权重衰减或只用 30% 标签时，所有受测宽度都未在 8,000 步内跨过原始阈值。等矩阵乘法工作量的比较则反转了 32 与 256 的排名。证据支持局部的输出竞争解释，不证明网络内部存在唯一的记忆/泛化电路。

## Environment

- Debian 12/x86-64 v3 (AVX2/FMA), CPython 3.11.2, GNU g++ 12.2.0, Make, `uv`, one OpenBLAS thread per process. The Makefile links to the LP64 SciPy wheel's OpenBLAS. SciPy 1.17.1, NumPy 2.4.6, and Matplotlib 3.11.2; exact resolved Python package versions in `requirements.txt`. To inspect the compiled proof, the optional audit uses PyMuPDF 2.2. TeX Live 2022/Debian, pdfTeX 1.40.24, `latexmk`, BibTeX, standard LaTeX fonts/packages. No GPU, accounts or external data. Linux x86-64 wheels are needed for the exact build; alternate standard libraries or BLAS may change random draws/rounding and should not be assumed bitwise identical.
- Intel Xeon Gold 6230 CPU, 4 CPU cgroup quota, 16 GiB memory limit. Main training: 448 fits, 24 split+init blocks per core cell and 16 per other cell; 8.5 min wall under 4 workers, 0.55 summed worker hours (includes subprocess startup, thread contention, scoring, validation). Individual receipts include per-run time; observed 1.1–18.0 s. Probe instrumentation: 128 replays, 2.0 min wall, 0.13 summed worker hours. These are not estimates of pure optimizer time. Budget 12–20 minutes for a full sweep, probe, analysis and build on comparable CPUs, with cache and machine-load variation. The pilot had one block of settings, plus a separately metered canary/fixtures. Output traces ~30 MiB plus small receipts. Main arrays for the largest worker are below 12 MiB by dimensions (exclusive of library/runtime overhead); see `provenance/resources.log` for measured peak RSS from an isolated repeat.

## Rebuild and replay

Run from the root of the artifact. No downloads are needed after installing dependencies. Corpus references are only for attribution, not code inputs.

```bash
uv venv --python 3.11 .venv
uv pip sync requirements.txt
make train
OPENBLAS_NUM_THREADS=1 .venv/bin/python verify.py --fixture
.venv/bin/python run.py --validate
make analyze  # committed runs/ and probes/, no fitting
make clean-paper && make paper
OPENBLAS_NUM_THREADS=1 .venv/bin/python verify.py --audit
```

Full re-execution (writes only to alternate directories, so it does not overwrite published measurements):

```bash
.venv/bin/python run.py --out replay_runs --workers 4
.venv/bin/python run.py --out replay_runs --validate
.venv/bin/python probe.py --out replay_probes --workers 4
.venv/bin/python analyze.py --runs replay_runs --probes replay_probes --out replay_results --assets replay_tex
```

Validate a single training job with `python run.py --key base-w256-b00 --out replay_runs` using the venv interpreter; compare its CSV to `runs/base-w256-b00.csv` (do not compare attempt timestamps). Resume by reissuing the same command with the same output root; verified receipts skip completed jobs. `plan.json` and `probe_plan.json` are frozen inputs; do not regenerate them for reproduction. To replay development use `.venv/bin/python run.py --pilot --out replay_pilot`. That rerun adds new diagnostic columns without changing training; the original trajectories and the archived shell launch are in `pilot/` and `provenance/`.

## Data, method, and artifacts

- **Data version:** `mod-add-grid-v1` is the deterministic specification `pair id = a*p+b, target=(a+b)%p` for `0<=a,b<p`, `p` in `{31,47}`; no upstream dataset version or download. `train.cpp` is the data generator and CPU learner. Each job enumerates its grid and samples its training permutation using `std::shuffle` with a dedicated `std::mt19937_64`. `plan.json` records every exact split and initialization seed, fractions, widths, and controls. The seed-table master is `1202973867`, dispatch order seed `627`, development seeds `88` and `333`. The first `floor(f*p*p)` pairs are train, the rest held out. Both orders can occur across the split. Probe scoring uses held-out donors only; there is no score feedback into training.
- **Attempts:** `runs/` has one CSV and committed JSON receipt per confirmation job; `runs/attempts/` contains detailed launch and exit receipts in the original workspace; the curated archive retains canonical receipts. `probes/` contains read-only instrumented replays, matched byte-for-byte to the original columns. `results/blocks.csv` lists event clocks/indicators; blank event times mean unobserved, and restricted times are separate columns. `cells.csv`, `effects.csv`, `paired_blocks.csv`, `loo.csv`, `loo_effects.csv`, `intervention.csv`, `sensitivity.csv`, and the mark ledger `points.csv` support the reported summaries. Percentiles resample blocks, not pairs or checkpoints. There are no missing confirmation jobs or numerical training failures. The first development launcher failed to start jobs because `/usr/bin/time` was missing; shell timing retries all completed. A staged analysis was intentionally invoked before the probe panel had committed and could not make final figures; reran after completion. Build fixes (macro suffix, color package, and display adjustments) did not change training or data. Stronger decay and smaller scale were explored only in development; no additional methods, moduli or long-horizon arms were claimed as completed.
- **Displays:** `make analyze` calls `analyze.py`. In figure order it emits `trajectories.pdf`, `attenuation.pdf`, `holdout_orbits.pdf`, and `width_effects.pdf` under `paper/generated/`. In table order it emits `core.tex`, `contrasts.tex`, `controls.tex`, `cost.tex`, `counts.tex`, and `sensitivity.tex`. It emits all result text macros in `numbers.tex`; `verify.py --audit` independently checks the core event and clock arithmetic. `tools/fill_checklist.py` applies `checklist_answers.json` to the unmodified template checklist, preserving the questions and guidelines. The source and plot files are vector assets.
- **Evidence boundaries:** the pre-confirmation primary prediction and decision rule are in `provenance/design.md`. The read-only leave-one-pair-out probe was locked independently, without reading confirmation outcomes. Comparing its crossing times is a secondary sensitivity. Per-seed error bars are not uncertainty across algorithm families. The release gate records checks on the exact PDF and artifact; verification is not an independent peer review.

## Source policy and credits

Only the seven direct primary PDFs named in `provenance/sources.md` were opened for scholarly reading, by their exact allowed arXiv identifiers. No grokking topic searches, citation-following, discussion pages, repositories, or prohibited material were accessed; no accidental encounter was identified. The literature discussion therefore makes no priority claim. The official 2026 NeurIPS style and checklist were obtained directly from the official call; the unchanged upstream files are provided for use with this submission source. No extra license is asserted for the conference files. See `provenance/sources.md` for template identity and dependency licenses. Original research code in this artifact is provided under `LICENSE`; no claim of rights over the third-party style or dependency sources. No checkpoints, human data, or third-party research implementations are shipped.
