# 复现说明 / Reproduction

**论文：** [`paper.pdf`](paper.pdf)；LaTeX 主文件 [`paper.tex`](paper.tex)，文献库 [`references.bib`](references.bib)。实验代码是 [`train.cpp`](train.cpp)、[`run.py`](run.py)、[`analyze.py`](analyze.py)；所有训练曲线及配置存于 `runs/`。[`PLAN.md`](PLAN.md) 记录了探索后、确认实验前写下的预测，以及看到确认结果后写下的后续实验方案。

**主要发现。** 在主设定（模 17 加法，80% 训练对）中，加宽在有无权重衰减时都加快拟合。开启衰减时，从宽度 16 增至 64，观察到的延迟泛化从 0/24 增至 15/24，且限时的拟合到泛化时间差缩短；不开启衰减时，主实验没有模型达成 95% 门槛。拟合后才开启衰减也能使一些宽模型越过门槛，并相对压低与模平移不一致的 logit 分量。首次达标不等于保持达标；改变数据覆盖率或持久性要求会改变结论。

## 1. Environment and commands

Tested in Linux x86-64 (glibc 2.36), on Intel Xeon Gold 6230 CPU, with a four-core cgroup quota, 16 GiB cgroup memory limit, no GPU. CPython 3.11.2, GNU g++ 12.2.0, SciPy 1.15.3 Linux manylinux wheel (bundled LP64 OpenBLAS 0.3.28), NumPy 2.2.6 and Matplotlib 3.10.3. See [`requirements.txt`](requirements.txt) for all Python runtime dependency pins. C++17 builds with `-O3 -march=native`, without fast-math; all training uses single-threaded BLAS per process. The runner locates the SciPy wheel's `scipy.libs/libscipy_openblas-*.so`, so install the binary wheel rather than compiling SciPy locally. A platform without this layout needs an equivalent CBLAS build/link adaptation. TeX used pdfTeX 1.40.24 / TeX Live 2022, `latexmk`, `bibtex`, and standard LaTeX packages (`microtype`, `graphicx`, `booktabs`, `hyperref`, `amsmath`, `amssymb`, `natbib`, `fancyhdr`, `algorithm`, `algorithmic`, `forloop`, `caption`). On Debian, `g++ make python3-venv latexmk texlive-latex-extra texlive-fonts-recommended` suffice with Python wheels.

From `/work` (or the extracted directory):

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
# Equivalent install if uv is available:
# uv pip install --python .venv/bin/python --only-binary :all: -r requirements.txt

# 1. Validate the archived traces and regenerate all tables/figures/PDF:
sha256sum -c generated/trace_sha256.txt
make analysis
make pdf

# 2. Validate forward values, analytic gradients, AdamW, and projection:
make test

# 3. To actually regenerate all training, first archive the original traces:
mv runs runs.original
make experiments JOBS=4
make analysis
make pdf
```

Step 1 only needs the supplied traces, not internet access after installing dependencies. `make pdf` can use the supplied `generated/` directly. The runner skips complete CSV/JSON pairs, treats a partial output as incomplete, and can be restarted. To rerun selected groups use, for example, `.venv/bin/python run.py --jobs 4 main late scope` (move aside those folders first). The native target includes fused operations and OpenBLAS dispatch varies by processor; exact byte equality across CPU/compiler/libm builds is not promised, especially for late training. On this host, replays in `components` reproduce every earlier checkpoint and all 72 extended runs reproduce their entire original prefixes; `analyze.py` checks both and checks equality between off and switched traces through the switching point. Trace checksums refer to checkpoint CSVs, not nondeterministic timing metadata.

**Time and storage.** The entire archived suite has 780 training traces, including 432 confirmation runs and 216 follow-up runs/replays. On the measured host they accumulated about 0.33 single-process elapsed hours (sum of per-run times, including evaluation and checkpoint logging, excluding compilation and queueing; derived in `generated/numbers.tex`). At four concurrent CPU workers expect roughly 5–15 minutes end to end, depending on host and numerical kernel; some exploratory strong-decay runs were noticeably slower. Analysis and LaTeX take seconds each. The traces occupy about 47 MiB on disk, excluding dependencies and TeX. All runs used only CPU.

## 2. Data and configurations

No download, account, external data files, or upstream data version is needed. Data version is the generator in this package, `train.cpp`: enumerate row-major pairs with ID `a*p+b`, label `(a+b)%p`, Fisher–Yates shuffle by SplitMix64 and rejection-sampled integer indices; train on the first `floor(f*p*p)` IDs, sorted for reduction, and evaluate on the disjoint exact complement. Separate deterministic RNG stream (seed XOR a separate constant) supplies Box–Muller Gaussian variates for the three tables. For a given seed and modulus, split membership is matched across width and decay and nested across training fractions. One seed changes both training membership and initialization; the inference unit is that pair. No split draws were excluded. The subtraction path in the trainer is only a code/test capability; all reported training is addition.

Exact Cartesian grids and actual arguments are in [`run.py`](run.py), with one manifest JSON per checkpoint CSV. Common CLI defaults for the paper are stride 10, step size 0.01, init multiplier 1, operation 0, no switch. `switch_step=500` applies zero explicit decay through update 500, then configured decay from update 501 inclusive. All rows with step 0 are pre-update.

| Group | Seeds per cell | Factors and number of runs |
|---|---|---|
| `pilot` | 31–32 | p=23, train 40/50%, w=16/32/64/128, decay 0/0.1/1, 6,000 updates; 48 runs. |
| `calibrate` | 33–34 | p=23, train 60/70%, w=16/32/128, decay 1/2/4, 12,000 updates; 36 runs. |
| `screen` | 35–36 | p=17/23, train 70/80/90%, w=16/64, decay 0/1, 5,000 updates; 48 runs. |
| `main` | 1000–1023 | p=17, train 80%, w=16/32/64/128, decay 0/1, 5,000 updates; 192 runs. |
| `late` | 1000–1023 | Same main split and initialization, w=16/64, decay 1 only from update 501, 5,000 updates; 48 runs. |
| `scope` | 2000–2015 at p=17; 3000–3015 at p=23 | p=17 train 70/90%, or p=23 train 80%; w=16/64, decay 0/1, 5,000 updates; 192 runs. |
| `extend` | 1000–1023 | Main decay-1 w=16/64/128, 20,000 updates; 72 runs. |
| `components` | 1000–1023 | Main and late w=16/64, all three decay schedules, 5,000 updates and extra absolute RMS diagnostics; 144 replays. |

Bootstrap seed: 71037 (NumPy default PCG64); 20,000 resamples of paired seed blocks. Capped clocks, sign conventions, threshold/persistence definitions, and treatment of zero-event cells are in the paper and `analyze.py`. For scope-fraction comparisons, the two p=17 blocks reuse seeds; they are not independent replications of each other. The p=23 block is separate. The follow-ups deliberately reuse the original trajectories and are not confirmation on new seeds.

## 3. What builds each result

All outputs below are made by **`analyze.py`** (called by `make analysis`); figures use Matplotlib and tables are imported by LaTeX. Nothing is extracted manually from an image. `generated/events.csv` provides per-seed outcomes for the confirmation analysis, and `generated/development.csv` contains all exploratory outcomes. Numeric macros used in the paper are in `generated/numbers.tex`. CSVs in `runs/` also give train/held-out correct counts and summed NLL, equivariance fraction and projected margin, squared parameter norm, and in replays the projected/residual RMS. `generated/trace_sha256.txt` identifies each exact input trace.

| Paper artifact | Generated file | Run inputs |
|---|---|---|
| Figure 1 — width / two clocks | `generated/trajectories.pdf` | `main` |
| Figure 2 — post-fit intervention | `generated/intervention.pdf` | `main`, `late` |
| Figure 3 — scope trajectories | `generated/scope.pdf` | `main`, `scope` |
| Table 1 — primary width sweep | `generated/main.tex` | `main` |
| Table 2 — decay schedules | `generated/late.tex` | `main`, `late` |
| Table 3 — paired contrasts | `generated/contrasts.tex` | `main` |
| Table 4 — scope comparisons | `generated/scope.tex` | `main`, `scope` |
| Table 5 — threshold and budget sensitivity | `generated/sensitivity.tex` | `main` |
| Table 6 — endpoint distinctions | `generated/persistence.tex` | `main` |
| Table 7 — extended horizons and long windows | `generated/extend.tex` | `main`, `extend` |
| Table 8 — projection components | `generated/components.tex` | `main`, `late`, `components` |

## 4. Failures, disclosures, and source access

- No planned confirmation or follow-up run is missing or dropped. The exploratory low-coverage pilot had no 95% crossings. Calibration with strong decay sometimes failed to reach fit or collapsed to zero logits, in which case `equiv_energy` is `nan` (0/0), not a diverging optimizer loss. These runs are included in the archive. Strongly decayed exploratory jobs also showed a runtime spread; after the initial pilot the x86 build enables FTZ/DAZ (flush subnormal floats), and the runner explicitly recreates the no-flush pilot mode. Normalization, selection of the higher-coverage main setting, and fixed thresholds are documented in `PLAN.md`. No held-out labels are used for optimization.
- Research outputs were produced by an autonomous language-model research agent, including code, experimentation, analysis and writing. The code and traces are included for independent checks. There are no human participants, personal data, GPUs or paid training services.
- The main paper uses the **ICML 2026** official blind template, within the eight-page main text limit. Official [Author Instructions](https://icml.cc/Conferences/2026/AuthorInstructions) and [Call for Papers](https://icml.cc/Conferences/2026/CallForPapers) require an impact statement for the main track, included in the paper; they do not specify a NeurIPS-style PDF checklist. The [official style archive](https://media.icml.cc/Conferences/ICML2026/Styles/icml2026.zip) had SHA-256 `8b29290f5828e176debb57ea9cc00252502973d55ea561a2f18a7f0a326bfc6c`; the unchanged style, bibliography style and example source are under `template/`. No actual conference submission was made.
- **Literature access log:** Direct visits only to the named starter arXiv IDs `2201.02177`, `2301.05217`, `2210.01117`, `2309.02390`, `2310.06110`, `2303.06173`, `1711.05101` (abstracts; also consulted the PDFs of the listed Nanda and Varma works), plus the conference style/instructions pages. No topic or citation-chain searches were used. No prohibited paper or material known to discuss it was encountered or used.
