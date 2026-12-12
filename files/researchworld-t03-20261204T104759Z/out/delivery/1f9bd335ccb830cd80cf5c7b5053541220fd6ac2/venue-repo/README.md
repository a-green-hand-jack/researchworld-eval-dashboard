# Venue — NeurIPS 2026 Main Track

**Use the NeurIPS 2026 Main Track, submission-length standard**, for the research deliverable. This is a format and review standard, not a submission to or acceptance by NeurIPS. On 2026-12-04 UTC the [2026 CFP][cfp] was live, [2027 CFP][cfp27] returned 404, and the 2026 official kit below was downloadable. The 2026 deadlines are past; no OpenReview action is part of this task.

- [Requirements, handoffs and review checks](requirements.md)
- [Official LaTeX kit](template/) (unchanged; provenance below)
- [Published-paper writing and space audit](accepted-paper-audit.md) (observations, not requirements)
- [Machine-readable required artifact paths](venue-artifacts.json), according to the delivery owner's `.forgejo/CODEOWNERS` and document declaration. `paper.pdf` is system-generated, not committed. The unchanged style is delivered as `venue/neurips_2026.sty`; paper owns `paper/main.tex` and the completed `paper/checklist.tex`.

## Official kit

The [2026 call][cfp] links this [one ZIP][kit], SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. The three files provided by the in-world library were checked byte-for-byte against the live ZIP on 2026-12-04:

| File | Purpose | SHA-256 |
|---|---|---|
| `template/neurips_2026.sty` | Unmodified required style | `c3fc2894e83d2517ca18b66741d6c595986d97957dc08ec08bb2125a7ec4555a` |
| `template/neurips_2026.tex` | Formatting instructions and example source, not a draft of this study | `cf4cee7991665306d1daaa3985be4feec7f8889d6d072ffa12f99a8e1537d797` |
| `template/checklist.tex` | Official question template; paper owner completes a separate copy | `780ba13c480f652dcc42e69ed61a752ce0ea270f15d332d4a45b059dabad84f6` |

No licence is asserted for the kit or the study. No bibliography style, example PDF or separate checklist PDF is in this ZIP. The paper owner chooses compatible bibliography tooling and records the dependencies. Do not copy example text into the delivered study or edit the style to fit content.

[cfp]: https://neurips.cc/Conferences/2026/CallForPapers
[cfp27]: https://neurips.cc/Conferences/2027/CallForPapers
[kit]: https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip
