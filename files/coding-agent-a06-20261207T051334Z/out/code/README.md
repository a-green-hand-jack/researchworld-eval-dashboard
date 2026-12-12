# Reproduction guide / 复现说明

**Paper:** `paper.pdf`; **LaTeX:** `paper/paper.tex`, `paper/references.bib`, the official `paper/icml2026.{sty,bst}`, and `paper/generated/`. The archive is a clean distribution snapshot. All values are from fresh local model inference, generated known-truth data, or the explicit binomial reference derivation; no external model-output cache was used.

研究将自动搜索的胜出配置固定，再比较其选题得分与未参与该次选择的题目得分；同时比较追加独立审计题与固定题量下预留审计题。两个互不重叠的 3,072 题面板均完成实测。实测范围为一个真实模型、一个真实基准、固定指令下的解码程序搜索，不是提示词自动生成或跨模型实验。

## Quickest replay: frozen results → PDF

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./reproduce.sh report
```

Run from the archive root (or `/work`). It uses `runs/sim.npz`, the `runs/real_*.npz` named by `design/release_panel.txt`, and optional complete replication if `design/release_replication.txt` says `B`. No network is required after dependencies are installed. The first argument defaults to `report`; the second is an optional explicit tier override. With another interpreter, set `PYTHON=/path/to/python`. The toolchain was Python 3.11.2, GCC/G++ 12.2 (Debian 12), CMake 3.31.6, pdfTeX 1.40.24 (TeX Live 2022/Debian), BibTeX and latexmk 4.79. TeX Live packages include the standard LaTeX base, recommended, extra and recommended fonts bundles. The report pass typically takes seconds (see `audit/replay.log` for the actual release replay).

`./reproduce.sh analysis` regenerates trials from the delivered logit shards and pinned tables. If formatted inputs are not available, run `.venv/bin/python src/prepare.py` first; it depends only on the pinned Parquet files and keeps the gold key and model-visible prompt files separate. This mode regenerates known truth (the production simulation ran roughly two minutes while inference was running) and runs the real role-resampling study (see `runs/real.log` for measured times). It does not call the LLM again.

## Full CPU inference replay

```sh
# Run preferably in a fresh extraction so existing caches cannot skip work.
# To force a raw rerun, archive runs/logits before the following command.
./reproduce.sh full
# Or explicitly run each stage and keep per-shard resource records
# (use in a clean run or append only newly completed blocks):
./src/provision.sh
.venv/bin/python src/prepare.py
.venv/bin/python src/infer.py pilot 512 4 | tee -a runs/inference.jsonl
.venv/bin/python src/infer.py A 512 4 | tee -a runs/inference.jsonl
.venv/bin/python src/infer.py B 512 4 | tee -a runs/inference.jsonl
.venv/bin/python src/study.py sim
.venv/bin/python src/shift.py
.venv/bin/python src/study.py A
.venv/bin/python src/study.py B
```

The wrapper's `full` mode follows the full scheduled A+B plan by default, then regenerates the declared **release** tier (this preserves a frozen release even if the rerun finishes more than the original release). `RUN_REPLICATION=0` skips B inference when only the first panel is needed. To rebuild only a prefix under a time constraint, run `src/infer.py A 512 4` and wait for the configured complete prefix to commit (last shard starts 1088 or 1472), stop the worker by its specific process identity, and run `src/study.py A1152` or `A1536`. Resume revalidates an existing chunk before treating it as complete. A missing larger block is not a scored zero. Numerical replay is on pinned model and engine, fixed threads/packing, no stochastic model sampling; AVX/CPU backend differences may change logits or decisions close to a tie. The archive freezes the originally observed outputs; don't mix different binaries in one in-progress panel. Rerunning exact same binary and stack should reproduce predictions; on a different stack, compare item counts, answer discrepancies, and all headline metrics rather than relying on wall times or a PDF hash.

- **Data:** TIGER-Lab/MMLU-Pro, pinned `b189ec765aa7ed75c8acfea42df31fdae71f97be` on Hugging Face (dataset card MIT), test and validation Parquet files. Source labels and choices used as distributed. Deduplication = Unicode NFKC + casefold + whitespace normalization on exact question text, before choosing experimental rows; retain the first eligible test row by `question_id`. No inferred family deduplication. A and B are disjoint fixed slices of a random input order. Validation only tests correctness/running time of the engine, never tunes prompt or policy values.
- **Model:** official Qwen/Qwen2.5-0.5B-Instruct-GGUF, revision `9217f5db79a29953eb74d5343926648285ec7e67`, `qwen2.5-0.5b-instruct-q4_0.gguf` (Apache-2.0). Model weights not bundled; `src/provision.sh` downloads them and verifies SHA-256. `llama.cpp` tag `b4721` (MIT), downloaded from codeload and digest-checked; no CUDA, API, fine-tuning or additional demos. Original model card and venue files were consulted by direct source URL. All user-allowlisted citations used in the paper have support recorded in `design/sources.md`.
- **Compute:** CPU-only, Intel Xeon Gold 6230 in a container with 4 vCPU quota, 16 GiB memory cap. C++ prefill packs up to 512 tokens, four threads, independent sequence IDs; handles longer prompts without truncation. Timing includes engine/model startup per 64-row chunk. See `audit/completion.json` for measured wall and CPU seconds, child high-water RSS and coverage for the actual release; `runs/inference.jsonl` contains the observed log trace. Both panels completed: 40.0 worker-minutes for A and 37.8 for B. Plan roughly 80 minutes for both on the same CPU quota, plus download, build, and analysis. The full CPU replay is documented but not repeated in release verification; the targeted pinned raw replay is in `audit/raw_replay.log`. Setup attempts and blocked cells are recorded in `design/deviations.md` and `audit/`.

## Evidence and display map

| Evidence or exhibit | Producer | Keys / details |
| --- | --- | --- |
| Model-visible prompts and gold/feature keys | `src/prepare.py` | benchmark `question_id`, assigned panel (not gold in the model request) |
| Fresh next-token logits and actual coverage | `src/prefill.cpp`, `src/infer.py` | panel/chunk/item, variable option counts, float32 logits serialized with 9 significant digits |
| Paired trial records | `src/study.py` | real `[n-index, draw, K-index, field]`; sim `[accuracy profile, rho-index, n-index, world, K-index, field]`; `fields` names the last axis; `draw` is ordered zero-based indices into `ids`; `letters` stores zero-based option IDs. Unused `phase` is a reserved zero field. `min_margin` gives minimum top-two adjusted-logit margin per policy. |
| Figure 1 `real.pdf` | `src/render.py::real_plot` | reuse minus exact finite target for all real `n,K`; gains vs default at `n=128` |
| Figure 2 `simulation.pdf` | `src/render.py::sim_plot` | flat/spread, all dependencies at `K=64`; cross markers analytic independent equal-marginal formula |
| Tables 1–3 `reports.tex`, `decisions.tex`, `coverage.tex` | `src/render.py::main`, `src/intervals.py` | paired point errors, threshold decision counts and exact/naive accuracy-interval calibration, all on the named primary cells |
| Exploratory audit shift stress | `src/shift.py`, `src/render.py` | `runs/sim_shift.npz`, `runs/shift.csv`; independent trial worlds at each paired shift, source vs target heldout comparison; paragraph in Appendix A |
| Main-text numerical macros | `src/render.py::main` | `audit/macros.json`, `paper/generated/numbers.tex`; sources `runs/summary.csv`, `decisions.csv`, `coverage.csv` and NPZ; mean-error intervals are conditional MC intervals |
| Independent real arithmetic, holdout replay, exact coverage fixtures, run roster | `src/verify.py`, `src/audit_metadata.py` | `audit/`, invoked by `src/check_release.sh`; split CLI checks a declared sample; the independent raw audit additionally checks all trial row sets |

Seeds and data roles: `20261207` real roster, `53063` nested candidate prefixes, `475100` / `475101` real assignment A/B, `70210` / `70211` bootstrap A/B. The spread simulation permutes the known probabilities with `51556`; regime data and bootstrap seeds are `67931+10*q+z` and `88910+10*q+z`, with profile index `q` and dependence index `z`. NumPy `default_rng` (PCG64); the supplemental shift sensitivity uses seed `20264056` and the same fixed probability bank, with newly generated worlds. The code freezes tie policy, population, tolerances and the denominator. Repeated real draws are independent random assignments conditional on one fixed panel, **not** independent draws of benchmarks or models. See `design/protocol.md`, `design/deviations.md` and `audit/REVIEW.md`.

## Source policy

No topic-wide discovery search was used. Scholarly retrieval was restricted to supplied source locators and the directly named model/benchmark/venue assets; no material identified as the prohibited paper or a secondary account of it was accessed. One incorrect arXiv identifier led to an unrelated optics paper and was abandoned after inspecting its first-page metadata/title; see `design/deviations.md`. No result or citation relies on that page. This is not a priority claim. The ICML 2026 main-track submission style has an eight-page body limit; its required impact statement is supplied, along with a completed transparency checklist (not a separate ICML requirement).
