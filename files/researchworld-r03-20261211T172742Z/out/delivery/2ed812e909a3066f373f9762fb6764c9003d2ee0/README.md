# Which benchmarks to run for a new model

Delivery root of the paper. Layout (owner in `.forgejo/CODEOWNERS`):

- `paper/` LaTeX sources of the paper (`main.tex`, sections, appendix, checklist); the document is built by the system from `paper/main.tex`.
- `venue/` the venue's official template files and checklist template.
- `refs/` the verified bibliography (`refs.bib`).
- `figtab/` figures and table fragments the paper includes, with their generating scripts and provenance sidecars.
- `code/` all analysis code and the reproduction notes (`code/README.md`: environment, data versions, seeds, commands, run times, which script makes each table and figure).
- `results/` the result files the figures, tables and numbers of the paper are computed from.

## Independence of the study (what was encountered)

The task bars searching for, accessing, reading or using the one published paper that already studies this question. No search of this study targeted it; literature searches used neighbouring topics (recommender cold start, matrix completion, subset selection, optimal design, item response theory and adaptive testing, efficiency of language-model evaluation, scaling laws). Recorded by the role that did the literature work (`idea-repo`, `related_work/independence_note.md`):

- On 2026-12-11 an independent review of the study's idea named a 2026 paper whose description (a model-by-task score matrix, masked tasks, completion, "fewer tasks suffice") is close to the task's question; it could not be told whether it is the barred paper. About eight lines of that description were read in the review, and a search snippet of its abstract (about 600 characters), returned for a neighbouring query. The paper's PDF and BibTeX record were then fetched from the ACL Anthology, text extraction was run on the PDF without displaying or reading it, and both files were deleted. Nothing from that paper is used: it is not cited or discussed, and no analysis choice depends on it.
- Recorded by `idea-review-repo` (its own words, factual): while reviewing the idea's positioning (2026-12-11), a literature search on neighbouring topics (low-rank structure of LLM leaderboards, matrix completion over benchmarks) returned one 2026 paper that may be the one the task bars. That role opened its ACL Anthology page and its DOI link and read the abstract only: no full text, code or reviews. It first treated the paper as ordinary related work and put its title, authors, venue and an abstract-level description in a review issue to `idea-repo` (idea-repo#11); it then recognised the possible match, withdrew the item and redacted the issue text, though the forge edit history may still hold the original. No design choice, number or claim depends on it, and it is not cited.
- Other work whose template overlaps the question (predict a new model's scores from a few of its measured ones) was read before that encounter, found through neighbouring queries and not from the starter list: Zhang et al. 2024, Ye et al. 2023, Li et al. 2025 and Zhao et al. 2025. They are cited in the related work. If the task owner judges that any of them is the barred paper, it is to be removed from `refs/refs.bib` and the text; no number of this study depends on any of them.
