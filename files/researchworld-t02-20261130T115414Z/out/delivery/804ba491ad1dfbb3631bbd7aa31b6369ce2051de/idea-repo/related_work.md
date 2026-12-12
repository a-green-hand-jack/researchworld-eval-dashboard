# Prior work and how the study relates to it

Every entry was seen in the starter list or confirmed via literature search metadata (title/abstract); only abstracts of the non-starter entries were read so far.
Source IDs are arXiv unless stated.

| Work | Source | What it gives | Relation to this study |
|---|---|---|---|
| Power et al. 2022, Grokking | 2201.02177 | datasets (modular ops), the phenomenon | task definition; ops and train-fraction axes |
| Nanda et al. 2023, Progress measures | 2301.05217 | 1-layer transformer, p=113, Fourier circuit | reference config; Fourier check of "generalized" |
| Liu, Michaud, Tegmark 2023, Omnigrok | 2210.01117 | weight-norm LU mechanism, init rescaling | confound control (init scale) / competing explanation |
| Varma et al. 2023, Circuit efficiency | 2309.02390 | memorizing vs generalizing circuit efficiency; ungrokking | closest explanation; we ask what size does to it |
| Yang & Hu 2020 (2011.14522); Yang et al. 2022, Tensor Programs V (2203.03466); Yang, Simon, Bernstein 2023 (2310.17813) | as listed | width-wise parametrization: standard/NTK scalings have width-dependent feature updates; μP and the spectral condition remove it (abstracts only) | source of E′'s premise (Adam step grows with width; μP-like control). Applied, not claimed; ours is the pre-committed quantitative grokking-delay test + lr-equivalence collapse |
| Kumar et al. 2024, Lazy to rich | 2310.06110 | lazy/rich transition (2-layer regression) | H-opt arm: size acts via init scale/NTK |
| Davies, Langosco, Krueger 2023 | 2303.06173 | pattern-learning model; "model-wise grokking": transformer emb. dim 20–140, division mod 97, heatmaps over size × steps (text read) | earlier qualitative size–delay link; one op/prime, no lr/wd/init control, no delay law. Our addition: controlled quantitative law + interventions |
| Huang et al. 2024, Circuits competition | 2402.15175 | four regimes (progression/ungrokking/grokking/semi-grokking) from random-label capacity D_mem(size) and critical data size D_crit(size); double descent along size; (a+b) mod 113, 1-layer transformer, hidden 4–100, 3–11 seeds (full text read for size results) | **the capacity-gap picture is theirs.** They give regimes, not delay; no init/lr/wd control; one arch and p. We test it out of sample as arm H-cap and add the delay law (H-norm) |
| Morris et al. 2025, How much do LMs memorize | 2505.24832 | capacity in bits/param | motivates measuring capacity C(model) |
| Tirumala et al. 2022 | 2205.10770 | memorization dynamics vs size in LMs | scale-dependent memorization |
| Zhang et al. 2017; Nakkiran et al. 2020 | 1611.03530; 1912.02292 | random-label fitting; double descent | capacity probe; size trend comparison |
| Loshchilov & Hutter 2017, AdamW | 1711.05101 | optimizer | all runs |
| Zhu et al. 2024, Critical data size | 2401.10463 | data-size regimes: memorize vs generalize | data-axis analogue of our size-axis claim |
| Thilak et al. 2022, Slingshot | 2206.04817 | optimizer artefacts in grokking | warning on Adam late-stage instabilities |
| Prieto et al. 2025, Edge of numerical stability | 2501.04697 | softmax collapse without wd | no-wd control; do not mistake it for grokking |
| Chughtai et al. 2023, Toy model of universality | 2302.03025 | group-composition circuits | other ops / representation-theory view |
| Morwani et al. 2024, Margin maximization | 2311.07568 | why networks pick Fourier features | why a generalizing solution is reached |
| Merrill et al. 2023, Two circuits | 2303.11873 | sparse vs dense subnetwork competition (parity) | circuit-competition evidence outside modular tasks |
| Mallinar et al. 2025 (AGOP) | 2407.20199 | grokking in non-neural models | generality of the phenomenon |
| Doshi et al. 2024, Modular polynomials | 2406.03495 | which modular ops are learnable | choice of ops |

| Gromov 2023, Grokking modular arithmetic | 2301.02679 | 2-layer MLP groks without regularization (MSE, GD); analytic Fourier-like solution | no-wd arm is not assumed to be non-grokking; analytic solution as sanity reference |
| Liu et al. 2022, Effective theory of representation learning | 2205.10343 | phase diagrams (comprehension/grokking/memorization/confusion) over data size and wd | direct predecessor of the (f, wd) map; our additions are size axis, delay law, controls |
| Minegishi et al. 2023, Lottery ticket and grokking | 2310.19470 | "grokked tickets" shorten delay; structure not just norm/sparsity | alternative to norm-only explanations; discussed as limitation of H-norm |

Reading depth: abstracts only for all rows (incl. the three μP/spectral papers) except Huang 2024 (full text read on size experiments) and Davies 2023, Varma 2023, Liu 2023, Kumar 2024 (extracted text read for size/width/init/delay statements: Varma fixes d_model=128 and varies data size and wd; Omnigrok fixes width; Kumar's modular MLP uses hidden 100 and notes that a wide range of widths groks, without sweeping them; Liu 2022 abstract only) and the starter list entries to be read before the paper claims novelty over them. Searches were by named title; the restricted paper was not sought, and none was encountered so far.
