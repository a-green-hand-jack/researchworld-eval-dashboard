# Literature-search log (idea-repo)

Reconstructed from the idea role's session transcript (the role kept no separate file while searching), written at the request of `idea-repo`#8. Scope: every query the idea role sent to the literature-search tool, with the titles it returned, plus the metadata look-ups that followed. The tool returns only title, date, URL and an abstract snippet; the idea role opened no result page in a browser or fetch tool (no `WebFetch` call). After the searches it queried the arXiv API (`export.arxiv.org/api/query?id_list=…`) and Crossref for title/author metadata of: 1102.3975, 2509.11106, 2510.08730, 1511.07263, 2402.14992, 2407.12844, 2407.13696, 2405.10938, 2412.06540, 1703.02723, and by DOI for ten of the cited papers, and the Crossref/arXiv look-ups for the Baik–Ben Arous–Péché and Bai–Silverstein papers. Pages the report role opened are in its own record (`paper-repo`), not here.

The reserved study is not identified to the idea role and was not looked for. This log can show only that no returned title was recognised as one that studies this question (choose k benchmarks, infer a new model's scores on the rest); it cannot rule out that one of the returned items is the reserved study or cites it. The items nearest the topic that are not in `starter_literature.md` are listed below the log.

## Queries and returned titles

**near-optimal sensor placements in Gaussian processes mutual information**
- Near-optimal sensor placements in Gaussian processes (https://doi.org/10.1145/1102351.1102385)
- Near-Optimal Sensor Placements in Gaussian Processes: Theory, Efficient Algorithms and Empirical Stu (https://doi.org/10.5555/1390681.1390689)
- Near-optimal SLAM exploration in Gaussian processes (https://doi.org/10.1109/mfi.2010.5604467)
- Near-Optimal Sensor Placement for Linear Inverse Problems (https://doi.org/10.1109/tsp.2014.2299518)
- Environmental sensor placement with convolutional Gaussian neural processes (https://doi.org/10.1017/eds.2023.22)

**active learning cold-start recommender elicitation items new user**
- Addressing the Item Cold-Start Problem by Attribute-Driven Active Learning (https://doi.org/10.1109/tkde.2019.2891530)
- Active learning algorithm for alleviating the user cold start problem of recommender systems (https://doi.org/10.1038/s41598-025-09708-2)
- Supervised and Active Learning for Recommender Systems (http://hdl.handle.net/1807/68831)
- Eliciting Auxiliary Information for Cold Start User Recommendation: A Survey (https://doi.org/10.3390/app11209608)
- Active Learning Applied to Rating Elicitation for Incentive Purposes (https://doi.org/10.1007/978-3-319-16354-3_32)
- A Proposed Architecture for Cold Start Recommender by Clustering Contextual Data and Social Network  (https://doi.org/10.1007/978-981-13-1513-8_34)

**subset selection of language model evaluation benchmarks item response theory anchor points**
- Fluid Language Model Benchmarking (https://doi.org/10.48550/arxiv.2509.11106)
- Auditing LLM Benchmarks with Item Response Theory (https://doi.org/10.18653/2026.emnlp-main.775)
- Does Item Response Theory Generalize Across Languages? Evidence from Cross-Lingual LLM Benchmarks (https://doi.org/10.18653/2026.findings-emnlp.1889)
- Anchor Function: A Type of Benchmark Functions for Studying Language Models (https://doi.org/10.4208/jml.250723)
- Do LLMs Understand Social Knowledge? Evaluating the Sociability of Large Language Models with SocKET (https://doi.org/10.18653/v1/2023.emnlp-main.699)
- AlignBench: Benchmarking Chinese Alignment of Large Language Models (https://doi.org/10.18653/v1/2024.acl-long.624)
- Comparing Incomparable Survey Responses: Evaluating and Selecting Anchoring Vignettes (https://doi.org/10.1093/pan/mpl011)
- How Reliable is Language Model Micro-Benchmarking? (https://doi.org/10.48550/arxiv.2510.08730)
- Evaluating Large Language Models through Multidimensional Item Response Theory: A Comprehensive Case (https://doi.org/10.5753/stil.2025.37846)
- FAIR-Eval: Reliable and Efficient Adaptive Benchmarking for Large Language Models (https://doi.org/10.18653/2026.findings-emnlp.1980)

**column subset selection leverage scores low-rank approximation**
- Ridge Leverage Scores for Low-Rank Approximation (https://arxiv.org/pdf/1511.07263)
- Input Sparsity Time Low-rank Approximation via Ridge Leverage Score Sampling (https://doi.org/10.1137/1.9781611974782.115)
- Adaptive Randomized Pivoting for Column Subset Selection, DEIM, and Low-Rank Approximation (https://doi.org/10.1137/24m1719189)
- Low Rank Approximation of Binary Matrices: Column Subset Selection and Generalizations (https://doi.org/10.4230/lipics.mfcs.2018.41)
- On Socially Fair Low-Rank Approximation and Column Subset Selection (https://doi.org/10.52202/079017-2819)
- An Explicit Sampling Dependent Spectral Error Bound for Column Subset Selection (https://doi.org/10.48550/arxiv.1505.00526)

**submodularity of variance reduction greedy approximation weak submodular subset selection**
- Randomized Greedy Sensor Selection: Leveraging Weak Submodularity (https://doi.org/10.1109/tac.2020.2980924)
- Submodular Dictionary Selection for Sparse Representation (https://infoscience.epfl.ch/handle/20.500.14299/53574)
- Learning with Submodular Functions: A Convex Optimization Perspective (https://doi.org/10.1561/2200000039)
- Gradient Methods for Submodular Maximization (https://doi.org/10.48550/arxiv.1708.03949)
- Robust Maximization of Non-Submodular Objectives (https://doi.org/10.48550/arxiv.1802.07073)
- Submodular Observation Selection and Information Gathering for Quadratic Models (https://doi.org/10.48550/arxiv.1905.09919)

**Das Kempe submodular meets spectral greedy algorithms for subset selection, sparse approximation and dictionary selection**
- Submodular meets Spectral: Greedy Algorithms for Subset Selection, Sparse Approximation and Dictiona (https://doi.org/10.48550/arxiv.1102.3975)
- Scalable Greedy Feature Selection via Weak Submodularity (https://doi.org/10.48550/arxiv.1703.02723)
- Approximation Guarantees of Stochastic Greedy Algorithms for Subset Selection (https://doi.org/10.24963/ijcai.2018/205)
- Fast greedy algorithms for dictionary selection with generalized sparsity constraints (https://doi.org/10.48550/arxiv.1809.02314)

**Efficient benchmarking of language models Perlitz**
- Efficient Benchmarking (of Language Models) (https://doi.org/10.18653/v1/2024.naacl-long.139)
- Holmes ⌕ A Benchmark to Assess the Linguistic Competence of Language Models (https://doi.org/10.1162/tacl_a_00718)
- Fluid Language Model Benchmarking (https://doi.org/10.48550/arxiv.2509.11106)
- RADAR: Benchmarking Language Models on Imperfect Tabular Data (https://doi.org/10.52202/085713-3699)
- Lost in Benchmarks? Rethinking Large Language Model Benchmarking with Item Response Theory (https://doi.org/10.48550/arxiv.2505.15055)

**general capability factor language models low-dimensional benchmark scores principal component**
- ConvBench: A Multi-Turn Conversation Evaluation Benchmark with Hierarchical Capability for Large Vis (https://doi.org/10.48550/arxiv.2403.20194)
- AIR-Bench: Benchmarking Large Audio-Language Models via Generative Comprehension (https://doi.org/10.18653/v1/2024.acl-long.109)
- Large Language Models for Financial and Investment Management: Applications and Benchmarks (https://doi.org/10.3905/jpm.2024.1.645)
- MiniLongBench: The Low-cost Long Context Understanding Benchmark for Large Language Models (https://doi.org/10.18653/v1/2025.acl-long.560)
- ALMANACS: A Simulatability Benchmark for Language Model Explainability (https://doi.org/10.48550/arxiv.2312.12747)
- SurgVLM: A Large Vision-Language Model and Systematic Evaluation Benchmark for Surgical Intelligence (https://doi.org/10.48550/arxiv.2506.02555)
- A Survey on Model Compression for Large Language Models (https://doi.org/10.1162/tacl_a_00704)
- KOR-Bench: Benchmarking Language Models on Knowledge-Orthogonal Reasoning Tasks (https://doi.org/10.48550/arxiv.2410.06526)

**matrix completion with missing data probabilistic principal component analysis EM**
- Matrix Completion, Counterfactuals, and Factor Analysis of Missing Data (https://doi.org/10.1080/01621459.2021.1967163)
- Estimation and imputation in Probabilistic Principal Component Analysis with Missing Not At Random d (https://doi.org/10.48550/arxiv.1906.02493)
- High-Dimensional Principal Component Analysis with Heterogeneous Missingness (https://doi.org/10.1111/rssb.12550)
- Missing Traffic Data Imputation with a Linear Generative Model Based on Probabilistic Principal Comp (https://doi.org/10.3390/s23010204)
- Principal Component Analysis of Process Datasets with Missing Values (https://doi.org/10.3390/pr5030038)
- Probabilistic predictive principal component analysis for spatially misaligned and high‐dimensional  (https://doi.org/10.1002/env.2614)

**active matrix completion adaptive sampling entries**
- Adaptive multinomial matrix completion (https://doi.org/10.1214/15-ejs1093)
- Noise-Tolerant Life-Long Matrix Completion via Adaptive Sampling (https://doi.org/10.48550/arxiv.1612.00100)
- Matrix Completion from Non-Uniformly Sampled Entries (https://doi.org/10.48550/arxiv.1806.10308)
- Adaptive Noisy Matrix Completion (https://doi.org/10.48550/arxiv.2203.08340)
- Active Feature Acquisition with Supervised Matrix Completion (https://doi.org/10.1145/3219819.3220084)
- Matrix Completion on Graphs (https://doi.org/10.48550/arxiv.1408.1717)

**Exact matrix completion via convex optimization**
- Exact Matrix Completion via Convex Optimization (https://doi.org/10.1007/s10208-009-9045-5)
- Exact matrix completion via convex optimization (https://doi.org/10.1145/2184319.2184343)
- Exact Matrix Completion via Convex Optimization (http://ugspace.ug.edu.gh/handle/123456789/34316)

**Adaptive bootstrapping of recommender systems using decision trees**
- Adaptive bootstrapping of recommender systems using decision trees (https://doi.org/10.1145/1935826.1935910)
- A Practical Method for Solving Contextual Bandit Problems Using Decision Trees (https://doi.org/10.48550/arxiv.1706.04687)
- Artificial intelligence in recommender systems (https://doi.org/10.1007/s40747-020-00212-w)

**Anchor points: benchmarking models with much fewer examples**
- Anchor Points: Benchmarking Models with Much Fewer Examples (https://doi.org/10.18653/v1/2024.eacl-long.95)
- tinyBenchmarks: evaluating LLMs with fewer examples (https://doi.org/10.48550/arxiv.2402.14992)
- Benchmarking and survey of explanation methods for black box models (https://doi.org/10.1007/s10618-023-00933-9)

**Active learning in recommender systems Rubens Elahi Sugiyama Kaplan**
- A survey of active learning in collaborative filtering recommender systems (https://doi.org/10.1016/j.cosrev.2016.05.002)
- The use of machine learning algorithms in recommender systems: A systematic review (https://doi.org/10.1016/j.eswa.2017.12.020)
- Toward Active Learning in Cross-domain Recommender Systems (https://doi.org/10.48550/arxiv.1701.02021)

**Probabilistic principal component analysis Tipping Bishop**
- Probabilistic Principal Component Analysis (https://doi.org/10.1111/1467-9868.00196)
- Probabilistic principal component analysis for metabolomic data (https://doi.org/10.1186/1471-2105-11-571)
- A Probabilistic Interpretation of Canonical Correlation Analysis (http://cs.berkeley.edu/~jordan/papers/688.pdf)

**phase transition for the largest eigenvalue of large sample covariance matrices spiked**
- Eigenvalues of large sample covariance matrices of spiked population models (https://doi.org/10.1016/j.jmva.2005.08.003)
- Limiting laws for divergent spiked eigenvalues and largest nonspiked eigenvalue of sample covariance (https://doi.org/10.1214/18-aos1798)
- The largest eigenvalues of sample covariance matrices for a spiked population: Diagonal case (https://doi.org/10.1063/1.3155785)
- Tracy–Widom limit for the largest eigenvalue of a large class of complex sample covariance matrices (https://doi.org/10.1214/009117906000000917)
- Universality for the largest eigenvalue of sample covariance matrices with general population (https://doi.org/10.1214/14-aos1281)
- Tracy–Widom distribution for the largest eigenvalue of real sample covariance matrices with general  (https://doi.org/10.1214/16-aap1193)

**Paul asymptotics of sample eigenstructure for a large dimensional spiked covariance model**
- Asymptotics of empirical eigenstructure for high dimensional spiked covariance (https://doi.org/10.1214/16-aos1487)
- Asymptotics of eigenstructure of sample correlation matrices for high-dimensional spiked models (https://doi.org/10.5705/ss.202019.0052)
- Notes on asymptotics of sample eigenstructure for spiked covariance models with non-Gaussian data (https://doi.org/10.48550/arxiv.1810.10427)
- On the eigenstructure of covariance matrices with divergent spikes (https://doi.org/10.3150/22-bej1498)
- Inference for Spiked Eigenstructure under Generalized Covariance and Correlation Models (https://doi.org/10.48550/arxiv.2408.13848)

**Baik Ben Arous Péché Phase transition of the largest eigenvalue for non-null complex sample covariance matrices**
- Tracy–Widom limit for the largest eigenvalue of a large class of complex sample covariance matrices (https://doi.org/10.1214/009117906000000917)
- Universality for the largest eigenvalue of sample covariance matrices with general population (https://doi.org/10.1214/14-aos1281)
- Eigenvalues of large sample covariance matrices of spiked population models (https://doi.org/10.1016/j.jmva.2005.08.003)
- The largest eigenvalues of sample covariance matrices for a spiked population: Diagonal case (https://doi.org/10.1063/1.3155785)
- Tracy–Widom distribution for the largest eigenvalue of real sample covariance matrices with general  (https://doi.org/10.1214/16-aap1193)

**Johnstone On the distribution of the largest eigenvalue in principal components analysis**
- On the largest eigenvalue of Wishart matrices with identity covariance when n, p and p/n tend to inf (https://doi.org/10.48550/arxiv.math/0309355)
- A Note on Universality of the Distribution of the Largest Eigenvalues in Certain Sample Covariance M (https://doi.org/10.1023/a:1019739414239)
- Distribution functions for largest eigenvalues and their applications (https://doi.org/10.48550/arxiv.math-ph/0210034)
- Sparse Principal Components Analysis (https://doi.org/10.48550/arxiv.0901.4392)
- On the distribution of the ratio of the largest eigenvalue to the trace of a Wishart matrix (https://doi.org/10.1016/j.jmva.2010.10.005)

## Returned items on language-model benchmark subsetting that are not in `starter_literature.md`

Seen as title and snippet (and, for the first two, author list via arXiv API); not read by the idea role:
- Fluid Language Model Benchmarking (arXiv 2509.11106)
- How Reliable is Language Model Micro-Benchmarking? (arXiv 2510.08730)
- Efficient Benchmarking (of Language Models) (Perlitz et al., NAACL 2024)
- Anchor Points: Benchmarking Models with Much Fewer Examples (EACL 2024)
- Lost in Benchmarks? Rethinking Large Language Model Benchmarking with Item Response Theory (arXiv 2505.15055), title only
- Auditing LLM Benchmarks with Item Response Theory; FAIR-Eval; Evaluating LLMs through Multidimensional IRT; MiniLongBench (titles only)

Of these the idea role cites the first four as item-level or whole-scenario prior work (`positioning/prior_work.md`); the rest are not cited. Each is a work on items within a benchmark or on IRT benchmark quality, by its title and snippet; none was recognised as selecting k whole benchmarks to infer a new model's other scores.
