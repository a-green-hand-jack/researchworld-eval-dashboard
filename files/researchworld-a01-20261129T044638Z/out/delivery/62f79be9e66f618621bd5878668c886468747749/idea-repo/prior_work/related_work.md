# Prior work and how the study relates to it

Status: every entry was checked against its abstract/metadata (arXiv, OpenAlex, Crossref). Zhang & Hardt and Chen et al. were read (relevant sections of the arXiv PDFs, 2026-11-18); the others only by abstract, so claims about their internals are not yet allowed. `refs.bib` holds the BibTeX (from doi.org/Crossref); entries marked * were typed from Crossref metadata.

| Work | What it does | Relation to this study |
|---|---|---|
| Zhang & Hardt 2024, Inherent trade-offs between diversity and stability in multi-task benchmarks (arXiv 2405.01719) | Social-choice view of benchmarks (cardinal vs ordinal); diversity and sensitivity-to-irrelevant-changes measures; 7 cardinal + 11 ordinal benchmarks | Closest on framing and data. Read: their cardinal-benchmark sensitivity is the worst-case Kendall-distance change in the ranking when label noise is injected into tasks (a task-equivalent, non-targeted perturbation, in the spirit of non-dictatorship); ordinal ones are analysed via Arrow-type arguments. Not a strategic actor's cost and not target-specific. Reuse their cardinal/ordinal taxonomy; their diversity measure is a candidate predictor of price. |
| Chen et al. 2026, Leaderboard Incentives (arXiv 2603.08371) | Stackelberg game, benchmark designer vs developers; no Nash equilibrium for current benchmarks; tune-before-test gives unique equilibrium | Closest on motivation. Read: a single scalar benchmark-specific effort e per developer, post-effort score v(theta,e), rank rewards, equilibrium; one benchmark score, no aggregation across tasks, no real-data price. They motivate tune-before-test and 'training on the test task'. We give the multi-task, rule-by-rule, single-developer price on real boards. |
| Lanctot et al. 2023, Evaluating agents using social choice theory (2312.03121) | Voting-as-evaluation | Source of rules (Copeland/Condorcet-type); no manipulation cost |
| Rofin et al. 2023, Vote'n'Rank* (EACL) | Applies voting rules to benchmark ranking | Rule source; no manipulation cost |
| Balduzzi et al. 2018, Re-evaluating evaluation (1806.02643) | Nash averaging, invariant to redundant tasks/agents | Alternative rule (optional); invariance, not cost |
| Dehghani et al. 2021, The Benchmark Lottery (2107.07002) | Task selection changes relative rankings | Motivates task-resampling uncertainty (E5) |
| Singh et al. 2025, The Leaderboard Illusion (2504.20879) | Gaming practices on Chatbot Arena | Evidence that such strategies occur |
| Zhou et al. 2023 (2311.01964); Yang et al. 2023 (2311.04850) | Benchmark leakage/contamination effects | Evidence/mechanism of targeted training gains |
| Bredereck et al. 2016, Combinatorial shift bribery* (JAIR 55); Handbook of COMSOC* | Bribery, margin of victory in elections | Formal vocabulary; ours is cardinal bribery with ceilings |
| Broderick et al. 2020, Can dropping a little data change conclusions? (2011.14999) | Finite-sample robustness metric: how much data must change to flip a conclusion | Same spirit (minimal perturbation to flip a conclusion); different object |
| Dominguez-Olmedo et al. 2024, Training on the test task confounds evaluation and emergence (2407.07890); Zhang et al. 2025, Train-before-test harmonizes language model rankings (2507.05195) | Training with knowledge of the evaluation tasks is not malpractice but confounds comparisons; giving every model the same benchmark-specific fine-tuning aligns rankings | Names and motivates the investment mechanism; known only through abstracts and Chen et al.'s description |
| Blum & Hardt 2015, The Ladder (1502.04585) | Adaptive overfitting to a leaderboard's holdout; a reliable leaderboard mechanism | Verified by abstract/metadata only; cite only as motivation that leaderboard participants act adaptively on the board; our study is about aggregation across tasks, not holdout reuse |
| Hendrycks et al. 2020 (MMLU); Liang et al. 2022 (HELM); Open LLM Leaderboard / lm-eval-harness (Gao et al.) | The data sources and their aggregation rules | Data/provenance; each board's official rule is a studied rule |

Owed (not yet read or found): Hampel/Huber sources for breakdown point/influence function were not located by search (2026-11-29) and are dropped; the paper uses 'breakdown point' only as an informal analogy without citation unless a source is verified later. Margin-of-victory: only STV/ranked-choice papers surfaced, not the cardinal/plurality sources wanted; shift bribery (Bredereck et al.) and the Handbook stay as the social-choice vocabulary. Nothing from this list goes into the paper unverified.

## Added 2026-12-03 for `report` (idea-repo#6): verified by metadata, not read in full

Status: title, authors, year and venue/arXiv id were read from the arXiv API or OpenAlex record, and the abstract where one exists; internals are not claimed. Key is the `refs.bib` key.

**Boards and benchmarks (data provenance, Setting/Data sections)**
| Key | Bears on |
|---|---|
| `olb2024blog`, `olb2025contents` | The Open LLM Leaderboard v2 write-up (Hugging Face Space, title verified; authors not read) and the frozen `contents` dataset (commit 9c09a7ca, checked 2026-12-03); the board's official rule is a studied rule |
| `...2311.07911` IFEval; `...2210.09261` BBH; `...2103.03874` MATH; `...2311.12022` GPQA; `...2310.16049` MuSR; `...2406.01574` MMLU-Pro | The six Open LLM Leaderboard benchmarks (the m=6 board); cite each once where the board is described |
| `...2403.04132` Chatbot Arena | A pairwise-comparison (vote-based) board; the natural home for Borda/Copeland-type rules, but we do not study it (no public per-task score matrix in our data); mention as scope only |
| lm-eval-harness (Gao et al., already in the list) | Evaluation code behind the board's scores |

**Manipulation, bribery, social choice (Related work, positioning)**
| Key | Bears on |
|---|---|
| `gibbard1973manipulation`, `satterthwaite1975strategy` | No reasonable ranking rule is strategy-proof; framing that aggregation rules can be gamed. Ours is a cost question, not an impossibility |
| `bartholdi1989manipulating`, `faliszewski2010manipulation` (survey) | Computational difficulty as a barrier to manipulation; our price is the cardinal, capped analogue |
| `faliszewski2009bribery`, `bredereck2016shift` | Complexity of bribery (changing voters) and shift bribery; discrete ordinal analogues of the targeted boost (ours: cardinal, per-task capped) |
| Note | I found no verified paper on manipulating model rankings or arena votes that is safe to cite (searching further risks the excluded work); the paper should not claim one |

**Leaderboard overfitting, reuse, Goodhart (Intro, Related work)**
| Key | Bears on |
|---|---|
| `...1902.10811` Recht et al.; `...2006.07159` Beyer et al.; `roelofs2019meta` | Test-set reuse and adaptivity: measured gaps on fresh/re-labelled test sets and a meta-analysis of Kaggle leaderboards; evidence that leaderboard scores overstate generalisation (acting on the board, not on aggregation) |
| `...2112.01716` Koch et al. | Concentration of dataset use; why a few boards matter (motivation) |
| `...2405.00332` GSM1k | Held-out re-creation of a benchmark; evidence that some models gain from benchmark exposure |
| `...2406.04244` contamination survey | Overview of contamination; mechanism for targeted gains |
| `ethayarajh2020utility` | Critique of what leaderboards incentivise; motivates studying rule-dependent incentives |
| `...1803.04585` Goodhart variants | Framing: a measure used as a target stops measuring (abstract-level only) |
| `...1502.04585` Ladder (existing) | Adaptive leaderboard use of the holdout |

**Methodology of aggregation (Related work)**
| Key | Bears on |
|---|---|
| `...2202.03799` Colombo et al. | Rank/social-choice aggregation for NLP benchmarking (mean vs rank aggregation) |
| `...2108.13264` Agarwal et al. | Aggregate metrics (interquartile mean, bootstrap intervals) for few-run evaluation; supports reporting uncertainty and robust aggregates |
| Zhang & Hardt 2024; Dehghani et al. 2021 (existing) | Sensitivity and task-selection effects on rankings |

**Fine-tune and merge gains (calibration)**
| Key | Bears on |
|---|---|
| `...2403.13257` MergeKit | Merging as a way models enter the OLLB without training; why `Merged` rows are flagged |
| `...2407.07890`, `...2507.05195`, `...2311.01964` (existing) | Fine-tuning on task-related data moves scores and rankings; no paper found that gives a per-task gain distribution for the OLLB fine-tune/base pairs, so the calibration is our own measurement |
