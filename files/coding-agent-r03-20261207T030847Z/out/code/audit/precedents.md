# Authorized source and comparator ledger

References in `paper/references.bib` were checked against the primary sources via exact locators, not inferred from the task's related-paper constraint. No priority claim is made. There are no reported cross-paper numerical advantages.

| Source | Consulted locus | Overlap with this work / why not a paired reference |
| --- | --- | --- |
| [MTEB](https://arxiv.org/pdf/2210.07316) | Abstract, Secs. 2–3 (task taxonomy and metrics) | Source context: task-level text embeddings, varied task types and metrics. The experiment uses the pinned results repository rather than the paper's original experimental subset. |
| [HELM](https://arxiv.org/pdf/2211.09110) | Abstract, introductory scenario and metric scope | Source context: systematic scenario-by-metric benchmark reporting. The experiment uses the later Lite Accuracy table. |
| [tinyBenchmarks](https://arxiv.org/pdf/2402.14992) | Secs. 3.2–3.3, representatives and item response model | Overlap: less measurement to forecast full scores. Unit is an item within a benchmark and needs item responses; our archives only contain aggregates. A named reproduction cannot be made from these inputs. |
| [metabench](https://arxiv.org/pdf/2407.12844) | Abstract, Sec. 2 measurement model and consolidated sparse benchmark | Overlap: redundancy across tasks and recovering benchmark-specific scores. Uses sparse sets of questions and fitted abilities; question-level access is unmatched. |
| [BenchBench](https://arxiv.org/pdf/2407.13696) | Introduction and benchmark agreement-testing methodology | Agreement between metrics and effects of analytic choices; not equal-size scored probe panels on newly held-out models. |
| [Observational Scaling Laws](https://arxiv.org/pdf/2405.10938) | Framework, Predictability of Agentic Capabilities | Overlap: several simple benchmarks can inform harder capabilities. Uses latent capabilities and scaling, not a comparison of which whole tasks to run at equal k. |
| [Sloth](https://arxiv.org/pdf/2412.06540) | Secs. 3.1–3.3, 4.1–4.2 | Overlap: multi-benchmark latent structure and model-family transfer. Uses parameters/training resources via compute, and family scaling structure; compare a score-only factor baseline, not a native reproduction. |
| [Joshi and Boyd](https://web.stanford.edu/~boyd/papers/pdf/sensor_selection.pdf) | Introduction and determinant objective | Classic subset-design context. Their parameter reconstruction and setup use a measurement model and a determinant objective. Our rank-one trace rule is not their convex relaxation. |
| [Mazumder et al.](https://www.jmlr.org/papers/volume11/mazumder10a/mazumder10a.pdf) | Abstract and Secs. 1–2 | Related missing-data low-rank imputation. Our rank-truncated SVD comparator is not directly Soft-Impute: no nuclear-norm shrinkage. |

`baseline_plan.json` and `baseline_delivery.json` track versions and the same-target, same-k execution contract for the actual methods. External methods with incompatible inputs are context, not as-if weaker competitors. Dataset and license notes are in the paper and README.
