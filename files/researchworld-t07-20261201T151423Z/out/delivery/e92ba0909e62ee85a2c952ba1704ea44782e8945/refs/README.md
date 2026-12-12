# refs/ (owner: idea-repo)

`references.bib`: only works whose metadata was checked (arXiv API for the arXiv entries; Crossref for Cassel et al. 1976, Angelopoulos et al. 2023, Breidt and Opsomer 2017). Venue names for the starter-list papers are as given in the task's starter list. Positioning of each work: `related_work.md` in `idea-repo`.

Keys: baselines `vivek2024anchor`, `maiapolo2024tiny`, `kipnis2025metabench`, `pacchiardi2024100`, `li2025active`, `zhang2025benchmark` (data and implementations: `zhang2025benchpredcode`); related adaptive testing `balkir2026confident`, `hofmann2025fluid`, `ghosh2024onebench`; closest statistical neighbours `wu2026efficient`, `fisch2024stratified`, `angelopoulos2023prediction`, `breidt2017model`, `cassel1976some`; data origins `liang2023helm`, `fourrier2024openllm`, `wang2024mmlupro`.

Rule: `wu2026efficient`, `hofmann2025fluid` and any other post-2025 work are cited from title/abstract-level reading only (the objective forbids pages discussing the specific published work on this question).

## Added in the second batch (answer to idea-repo#7)

How each was checked: arXiv entries by the arXiv API (title, authors, year, abstract); journal and book entries by Crossref (title, authors, year, journal, volume, pages, DOI); Rodriguez et al. and Chaganty et al. by their ACL Anthology BibTeX; Holm 1979 by OpenAlex (Crossref has no record). **Full texts were not read**: the one-line descriptions below rest on the abstract (arXiv entries) or on the title and the work's standard role (classics); describe a work no more specifically than its line. arXiv-only entries are cited as preprints because a published venue was not checked. Two `book` entries carry the reprint year Crossref gives (the note field says when the book first appeared).

**1. Survey sampling**
- `neyman1934two`: introduces stratified sampling with optimal allocation, set against purposive selection (title; classic).
- `horvitz1952generalization`: unequal-probability sampling without replacement from a finite universe; the Horvitz–Thompson estimator (title; classic).
- `hansen1943theory`: sampling from finite populations, with-replacement unequal-probability selection (title; classic).
- `hajek1964asymptotic`: asymptotic theory of rejective (conditional Poisson) sampling with varying probabilities (title).
- `yates1953selection`: selection without replacement within strata with probability proportional to size (title).
- `madow1944systematic`: theory of systematic sampling (title).
- `deville1992calibration`: calibration estimators (weights adjusted to match known auxiliary totals) (title).
- `isaki1982survey`: survey design under a regression superpopulation model, i.e. design with model-based auxiliary information (title).
- `sarndal1992model`: textbook on model-assisted survey sampling (difference/GREG estimators) (title).

**2. IRT and adaptive testing**
- `bock1981marginal`: marginal maximum likelihood estimation of item parameters (EM) (title).
- `lord1980applications`: textbook on IRT applied to practical testing problems.
- `embretson2000item`: textbook introduction to IRT.
- `reckase2009multidimensional`: textbook on multidimensional IRT.
- `weiss1984application`: computerised adaptive testing applied to educational problems (title).
- `rodriguez2021evaluation`: uses IRT to show that evaluation examples differ in informativeness and asks how leaderboards should change (title).
- `zhuang2023position`: position paper: AI evaluation should adopt psychometric (adaptive-testing) practice; names evaluation cost, contamination and low-quality items as problems of static evaluation (abstract).

**3. Other efficient or sparse LLM evaluation, contamination, debiasing**
- `perlitz2023efficient`: poses efficient benchmarking (cut evaluation cost without losing reliability); studies it on HELM (abstract).
- `polo2024efficient`: PromptEval: estimates the performance distribution over many prompt variants by borrowing strength across prompts and examples (abstract).
- `prabhu2024lifelong`: Lifelong Benchmarks and Sort & Search, which reuses previously evaluated models to cut evaluation cost (abstract).
- `ruan2024observational`: builds scaling laws from about 100 public models instead of training models at many scales (abstract).
- `truong2025amortized`: addresses the cost of holistic evaluation by amortised model-based evaluation (abstract is cut after the cost motivation; I did not read its method).
- `madaan2024variance`: defines and measures variance metrics for evaluation benchmarks (abstract).
- `miller2024errorbars`: treats evaluation questions as drawn from a super-population and gives formulas for error bars, model differences and eval planning (abstract).
- `zhou2023cheater`: discusses the risk and impact of using benchmarks inappropriately, including training-data leakage (abstract).
- `xu2024contamination`: survey of benchmark data contamination in LLM evaluation (abstract).
- `kossen2021active`: active testing: choose which test points to label so that model evaluation is sample-efficient (abstract).
- `zrnic2024active`: active inference: a model flags which points to label (labels where it is uncertain), the budget is fixed, and inference stays valid (abstract); the closest statistical relative of variance-aware inclusion probabilities in SADE.
- `angelopoulos2023ppipp`: PPI++: prediction-powered inference that adapts to the quality of the predictions and never does worse than the labels-only interval (abstract).
- `boyeau2024autoeval`: statistically principled, unbiased autoevaluation with AI-labelled synthetic data; reports up to 50% more effective human-labelled sample size (abstract).
- `dorner2024limits`: bounds on what judge-model debiasing with a few high-quality labels can buy (abstract: "won't beat twice the data").
- `chaganty2018price`: debiasing automatic NLG metrics with a few human labels (title only; not read further).

**4. Evaluation methodology of the protocol**
- `efron1979bootstrap`: the bootstrap (title).
- `cameron2008bootstrap`: bootstrap-based improvements for inference with clustered errors (title).
- `field2007bootstrapping`: bootstrapping clustered data (title).
- `kendall1938new`: introduces Kendall's rank correlation (title).
- `kendall1945ties`: the treatment of ties in rank correlation, i.e. tau-b (title).
- `holm1979simple`: Holm's sequentially rejective multiple-test procedure (title).
- `efron1973stein`, `efron1975data`: Stein's rule from an empirical-Bayes view; Stein's estimator applied to data (titles). James–Stein 1961 is not included: I could not check its metadata.

**5. Benchmark sets** (arXiv entries cited as the datasets' source papers; the title names the dataset)
`clark2018arc` (ARC), `suzgun2023bbh` (BBH), `rein2023gpqa` (GPQA), `zhou2023ifeval` (IFEval), `sprague2023musr` (MuSR), `hendrycks2021math` (MATH), `hendrycks2021mmlu` (MMLU), `cobbe2021gsm8k` (GSM8K), `guha2023legalbench` (LegalBench), `jin2020medqa` (MedQA). Already present: `wang2024mmlupro`, `fourrier2024openllm`, `liang2023helm`.
Not cited: the HELM `commonsense` scenario. The data description does not say which dataset it is, so no source paper is claimed; the paper should say "the HELM commonsense scenario" until the experiment role reads it off the data repo. The Open LLM Leaderboard v2 math set is named `openllm_math` in the data; whether it is the leaderboard's MATH subset is not stated in the task material, so describe it by that name.
Not included: Horvitz–Thompson-style textbooks without a verifiable record (Cochran 1977, Kish 1965), Rasch 1960, Birnbaum 1968, James–Stein 1961.

**Added for idea-repo#9 (ADAPT positioning)**
- `vanderlaan2007super`: Super Learner, cross-validated selection/weighting among candidate estimators with an oracle-type guarantee (metadata checked on Crossref, DOI 10.2202/1544-6115.1309; full text not read). Cited for ADAPT, which is cross-validated estimator selection in kind; the study's claim is the source-only, family-blocked, nested version.
