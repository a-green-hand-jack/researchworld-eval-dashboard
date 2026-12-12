# Source, use and licensing ledger

## Authorized primary-source reads

The following were read from the exact direct PDF URLs (`https://arxiv.org/pdf/<id>`) on the execution date, with no reference-following or topic/title search. Bibliographic entries in `paper/references.bib` use the allowed records and publication metadata visible in those PDFs. Relevance was checked on the portions below. No third-party code or data was copied from those articles.

| ID | Portions inspected | Claim/dependency |
|---|---|---|
| 2201.02177 | abstract/introduction, Sec. 3 modular-operation data and sampling | algorithmic grokking and partition by subsampling available pairs |
| 2301.05217 | abstract, circuit and logit Fourier analysis, restricted/excluded loss sections | early hidden Fourier progress in Transformer; not our invariance projection or width contrast |
| 2210.01117 | abstract, introduction/Goldilocks norm discussion, algorithmic-data representations | train/test loss mismatch and norm-based view |
| 2309.02390 | abstract, circuit efficiency account, Sec. 5.1 randomized-target setup | competing memorization/generalization circuits, shuffled-label rationale |
| 2310.06110 | abstract, Secs. 3 and 6, App. 8.3 | lazy/rich alternative, decay-free examples, two-layer architecture precedent |
| 2303.06173 | abstract, intro, modular-division appendix and weight-decay discussion | competing patterns and connection to epoch-wise double descent |
| 1711.05101 | abstract and AdamW decoupled decay update | optimizer attribution |

The constraint against the unspecified excluded publication was handled by not searching for related papers, not guessing the excluded identity, and accessing only above allowed entries. No accidental encounter was identified. No comprehensive novelty or earliest-priority claim is made. No literature files are part of the release.

## Venue and code assets

- Main Track, NeurIPS 2026, initial double-blind review. Official call: https://neurips.cc/Conferences/2026/CallForPapers . Style/format instructions and checklist from https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip (SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`). `paper/neurips_2026.sty` is unchanged from the archive. Template instructions permit nine counted pages including figures; references, technical appendices and checklist excluded. The filled checklist preserves official questions and guidelines. These upstream conference assets are provided as distributed, not relicensed. Ethics review source: https://neurips.cc/public/EthicsGuidelines .
- Python CPython runtime PSF License; SciPy/NumPy BSD-3-Clause, wheel's OpenBLAS BSD-3-Clause, Matplotlib PSF-based license; PyMuPDF optional proof inspection AGPL-3.0 or commercial. Dependencies are separately installed unmodified and not redistributed. See package metadata / wheel license files for dependencies of dependencies and dual licensing notices. TeX Live distribution uses individual upstream package licenses (including LPPL and GPL); GNU compiler/toolchain separately installed, not distributed.
- All research original code/configs, no external weights, training/data releases or inputs. Data generator arithmetic definition fully specified in the README. Original research code is released under the accompanying MIT license, excluding named third-party files.
