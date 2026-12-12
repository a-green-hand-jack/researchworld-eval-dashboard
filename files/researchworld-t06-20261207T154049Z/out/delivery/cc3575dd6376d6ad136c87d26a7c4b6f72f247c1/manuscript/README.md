# Anonymous paper: source and typesetting

`main.tex` is the entry point, compiled from the repository root. The PDF in the release is `paper.pdf`. It uses the unmodified ICML 2027 review template. See [`../venue/BUILD.md`](../venue/BUILD.md) for the official style provenance, engine versions, and offline invocation. Equivalently, the release declaration can be run from the root with:

```sh
python3 -c 'import json, subprocess; subprocess.run(json.load(open(".forgejo/document.json"))["command"], shell=True, check=True)'
```

Typesetting uses the supplied figure and table assets and does not need to download data or refit models. To reproduce the analysis and regenerate the assets, start in `analysis/` and `figtab/`, respectively. See [`../positioning/source-access.md`](../positioning/source-access.md) for the permitted literature trail.

## Display and page contract

ICML counts eight physical body pages, including all main displays and limitations. The AI Disclosure and Impact statements, references, and same-PDF appendix follow the body. There is no standalone checklist in the official published kit. The abstract is one paragraph of five sentences. The main text reserves roughly one page for the opening, half a page for related work, one for the method, one for the experiments, two pages of area for the exhibits, one and a half for findings, and the rest for limitations and float/revision slack. These are layout targets, not a minimum length.

| Main exhibit and source | Placement and reader decision |
| --- | --- |
| Table 1 `tab:boards` — `figtab/tables/boards.tex` | Near board construction; eligible unit, cohort size, and which clean leader is being tested. |
| Figure 1 `fig:radius-noise` — `figtab/figures/radius-noise.pdf` | Opening results; same-board count bracket, integer cap, and separately family-adjusted conditional random-risk upper endpoint. |
| Figure 2 `fig:matched-mt` — `figtab/figures/matched-mt.pdf` | Matched results; both count brackets, human-minus-GPT-4 contrast, and integer materiality band. |
| Table 2 `tab:arms` — `figtab/tables/arms.tex` | Evidence/comparator results; strict witnesses and standalone and incremental certificates at matched edit caps, keeping per-target and per-board denominators distinct. |

Use the full-width top-float slots for these exhibits (6.75 in / 171.45 mm; single column 3.25 in / 82.55 mm). Tables receive captions above; figures below. Keep labels at least 9 pt and strokes at least 0.5 pt at placed size. The appendix includes the exact default grid, bootstrap, direct-support coverage, common-pair diagnostics, and sensitivity comparisons. Their display-to-source map is in [`../figtab/supplement.md`](../figtab/supplement.md); the manuscript verification procedure is in [`audit/README.md`](audit/README.md).
