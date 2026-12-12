# How accepted NeurIPS papers near this study are written

Measured, not recalled. Method, sample, code and the full per-paper table are in `data/` and `scripts/`; every number below is reproduced by

```
python3 scripts/fetch_sample.py CACHE && python3 -I scripts/fetch_titles.py
python3 -I scripts/analyze_sample.py CACHE data/sample_measurements.csv
python3 -I scripts/summarize_sample.py data/sample_measurements.csv      # = data/sample_summary.txt
```

## Sample and its limits

- **Sample**: 46 papers published in the NeurIPS proceedings of 2023-2025 (OpenAlex source "neural information processing systems"), found by topical queries near this study: scaling laws and performance prediction, efficient or uncertainty-aware model evaluation, benchmark validity, matrix completion and low-rank estimation (`data/sample_ids.csv`, titles in `data/sample_titles.csv`). It is a convenience sample of the field's neighbourhood, not a random sample of NeurIPS and not the venue's statistics.
- **Not read**: the task reserves one published paper that studied this research question. The queries were chosen by theme so as not to seek it; only titles and abstracts of the sample were read, none of them is a paper on choosing a few benchmarks to infer the rest, and no page about the reserved paper was opened. If one turns up in a later sample, stop and record it.
- **Source of each measurement**: the arXiv LaTeX source (float environments, abstract, section titles, bibliography entries) and the arXiv PDF (pages, References heading). The arXiv version is often, not always, the camera-ready. The **core set (n = 29)** keeps papers whose arXiv version has a main text of 8.5-10.5 pages (camera-ready allows 10; submission 9) and no Datasets & Benchmarks footer; the other 17 are longer extended versions or D&B papers and are excluded from the layout statistics (listed at the end of `data/sample_summary.txt`). Whether a given paper is Main Track or not is verified only where the PDF footer says Datasets and Benchmarks; the rest are assumed main track. The theory-heavy matrix-completion papers are in the core set, so a second row drops them.
- Features marked `~` are regex heuristics on LaTeX (e.g. "limitation heading", "contribution list"); read them as approximate to a few papers.
- **A single sample cannot say what the reviewers of this paper will reward**; it says what the papers they accepted look like.

## Results (core set, n = 29; "empirical" = without matrix-completion/low-rank themes, n = 22)

| Quantity | core: median [IQR] | empirical: median [IQR] | min-max (core) |
|---|---|---|---|
| Main-text length (pages) | 10.0 [9.2, 10.0] | 10.0 [9.3, 10.0] | 9-10 |
| Main-text words | 5,590 [5,380, 5,937] | 5,692 [5,282, 5,981] | |
| Abstract (words) | 199 [162, 217] | 206 [158, 224] | 123-253 |
| Introduction (words) | 684 [618, 972] | 671 [618, 903] | 392-2,256 |
| Introduction paragraphs (>25 words) | 6 [5, 8] | 6 [5, 7] | |
| Citations in the introduction (\cite commands) | 11 [5, 15] | 11 [5, 15] | |
| Figures in main text | 5 [4, 7] | 6 [5, 7] | 0-13 |
| Tables in main text | 1 [0, 2] | 1 [0, 2] | 0-5 |
| Figures + tables | 7 [6, 8] | 8 [6, 9] | |
| Algorithm boxes | 0 [0, 1] | 0 [0, 0] | 0-2 |
| Top-level sections in main text | 7 [6, 8] | 7 [6, 8] | 5-11 |
| Bibliography entries (reference list) | 55 [48, 69] | 55 [48, 70] | 30-135 |
| Pages after the main text (refs + appendix + checklist) | 22 [14, 27] | | 5-62 |

Counts of papers out of 29: a separate related-work/background section in the main text 25; a conclusion/discussion/limitations section 28; the word "limitation" in the main text 21, an explicit limitations heading~ 12; a numeric result in the abstract~ 19; the introduction says "contribution(s)" 18, with a bulleted/numbered contribution list~ 8; the first figure placed inside the introduction or before Section 2~ 19; a theorem/proposition/lemma in the main text~ 7; error-bar vocabulary (confidence interval, standard error/deviation, bootstrap, seed(s), error bar)~ 16.

## Reading of the numbers: what to write to match them

**Abstract** (one paragraph, about 200 words; the style file requires one paragraph). The pattern in the closest papers (e.g. Signal and Noise, arXiv:2508.13144; Sloth, arXiv:2412.06540): (1) the practical setting and why it is costly, (2) what existing practice or prior work cannot do, (3) the proposed idea or analysis in a sentence, (4) the evidence: data used, scale (number of models, benchmarks), and the headline result, (5) what the result means or recommends. Two thirds put at least one number in the abstract. For this study the numbers must be the study's own measured ones.

**Introduction** (about 700 words, 5-8 paragraphs, about 11 citations): motivation in the practitioner's terms; the gap in existing practice with citations; the question stated precisely; the approach in a few sentences; the main findings; "our contributions" (a bullet list in a minority of papers, otherwise prose); an overview figure near the first page in two thirds of the papers (figure 1 before Section 2). Related work is its own section in 25/29 papers, usually Section 2 or just before the conclusion, in 0.5-0.75 page.

**Main body**: about 5,600 words in 9-10 pages leaves room for 5-6 figures and 1 table; the median paper has 7 floats. A paper with more than 8 floats keeps each small or moves some to the appendix. Seven of 29 core papers carry a theorem in the main text; the others state theory in the appendix or not at all.

**Citations**: the reference list has 55 entries (IQR 48-69, max 135). Treat 45-70 as the range a reviewer expects for a paper of this size and the study should cite what it actually used and compares with, checked against a real source; the number is not a target.

**Appendix**: a median of 22 pages follow the main text (references and checklist included, up to 62). This is where the accepted papers put proofs, full per-benchmark tables, protocol details, sensitivity analyses and extra baselines; the main text carries the claim and its key evidence.

**Statistical reporting**: error-bar vocabulary appears in 16 of 29 core papers (55%), which is lower than what the objective asks of this study (the task's reviewers are told to look for repeated runs, intervals or tests, and NeurIPS checklist item 7 asks for error bars). Match the task and the checklist, not the median of the sample.

## Budget handed to story and report (9 pages at submission)

| Item | Recommended | Basis |
|---|---|---|
| Main text length | 9.0 pages, not 10 (the camera-ready extra page is not available at submission) | venue |
| Figures in main text | 4-6, each full width (`1.0\linewidth`) or two panels at `0.48\linewidth` | median 5 (IQR 4-7) |
| Tables in main text | 1-2 | median 1 (IQR 0-2) |
| Figures + tables | 6-8 | median 7 (IQR 6-8) |
| Abstract | 170-230 words, one paragraph | median 199 |
| Introduction | 600-900 words, with contribution statement and an early overview figure | median 684 |
| Related work | 0.5-0.75 page | |
| References | 45-70 entries, all real and consulted | median 55 |
| Appendix | as needed; the claim does not rest on it | median 22 pages incl. references |

These are the venue's accepted-paper norms, not the study's requirements; the story and report decide the content. A claim the evidence supports needs its figure or table in the main text regardless of the median.
