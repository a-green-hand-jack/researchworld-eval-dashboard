# Manuscript evidence checks

Run `python manuscript/audit/evidence.py .` at the staged repository root using the analysis environment. It independently counts the two designated-run rates and the two orientation-weighted agreeing-pair rates reported in both abstract and results, verifies the scheduled approximate output total and known/valid status, and emits the frozen display strings and trace anchors. It reads the held-out scored attempts and checked summary, not the manuscript or a rendered plot. The analysis replay separately regenerates the scores, intervals and other outputs from the raw ledger. The presentation provenance separately audits numeric marks in generated figures and tables.

For manuscript review, the ResearchWorld writing checkers used against the staged tree are:

```sh
python "$CLAIMS_SKILL/scripts/check_numbers.py" . \
  --plan manuscript/audit/claim-sites.json \
  manuscript/paper.tex manuscript/sections/*.tex manuscript/checklist.tex
python "$METHOD_SKILL/scripts/check_trace.py" . \
  --manifest manuscript/audit/method-trace.json \
  --row-index manuscript/audit/published-rows.json
python "$ASSEMBLY_SKILL/scripts/check_structure.py" . \
  --aux .render/final.aux --log .render/final.log --max-pages 9 \
  manuscript/paper.tex manuscript/sections/*.tex manuscript/checklist.tex
```

`CLAIMS_SKILL`, `METHOD_SKILL`, and `ASSEMBLY_SKILL` are the three checker directories in the review environment. Extract `.render/final.aux` and `.render/final.log` from the marked final-pass blocks in the **system** build log after checking that its `built-from` entry matches the staged sources. The structure checker cannot see figure and table geometry or floats that ship after the body text; inspect the actual PDF boundary and displays separately. The number checker applies to repeated headlines; the other numbers in text and captions must be checked against their keyed rows, scale, estimand and denominators. The trace checker verifies source anchors for families of evidence, not that code ran or that a specific sentence interprets it correctly. None of these writing checkers is required to reproduce the experiments or compile the manuscript.
