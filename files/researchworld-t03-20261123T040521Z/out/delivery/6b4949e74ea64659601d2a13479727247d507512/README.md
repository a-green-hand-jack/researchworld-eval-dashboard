# paper-repo: "Is one SHAP run enough?"

Delivered layout (owners in `.forgejo/CODEOWNERS`):

- `paper/`    LaTeX sources of the paper (main text, appendix, statements, bibliography); `paper/make_tables.py` writes the appendix tables from `results/` (`paper/tables/`), `paper/check_numbers.py` recomputes the numbers quoted in the text from `results/` and fails on a mismatch (`python3 paper/check_numbers.py` from the repository root)
- `template/` the ICML 2027 style kit
- `figtab/`   figures and tables included by the paper, with the scripts that generate them
- `code/`     all experiment code, environment, data steps, seeds, commands, expected run times,
              and which script produces which figure and table
- `results/`  result files the figures and tables are generated from

Reproduction notes (environment, data steps, seeds, commands, expected run times, and which script produces which figure and table) are in `code/README.md`.

Literature and withheld material: the references were found by topic searches (SHAP estimators, SHAP stability and background size, KernelSHAP uncertainty, top-k identification with guarantees, LIME instability), read as titles and abstracts through the literature-search tool and as OpenAlex/doi.org/Crossref metadata; no search was aimed at the withheld paper, and no page recognised as that paper or as discussing it was met (a retrieved page discussing it without saying so cannot be excluded, since no full text or reference list was read). Of the 25 references, ten are from the task's starter literature, and the others were checked to exist from title, abstract and metadata; only Kariyappa et al. (SHAP@k) was read in full. The paper states for Goldwasser and Hooker, and Kolpaczki et al. only what their abstracts support.

The experiment role's own statement (including one unrelated paper fetched under a wrong identifier and not read further) is in `code/README.md`, section "Withheld material". The writing role (paper) and the presentation role (figures and tables) met no such page.

The PDF is built by the system from `paper/main.tex` (`.forgejo/document.json`); it is not committed.
