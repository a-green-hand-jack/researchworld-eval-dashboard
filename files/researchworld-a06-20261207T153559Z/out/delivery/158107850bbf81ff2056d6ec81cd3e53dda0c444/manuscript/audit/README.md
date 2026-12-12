# Manuscript evidence checks

`display_sources.json` selects result rows and specifies rounding for numbers repeated across manuscript locations; `claim_sites.json` lists their text sites. `method_trace.json` and `published_rows.json` index the producing branches and executed result families. The anchor check verifies presence; the editorial readback separately checks denominators, signs, conditions, and interpretation against the per-case records.

Run from the staged release root (with LFS results hydrated). Set `SKILLS` to the directory holding the installed manuscript skills:

```sh
python3 manuscript/audit/export_displays.py --check
python3 "$SKILLS/write-claims/scripts/check_numbers.py" . \
  --plan manuscript/audit/claim_sites.json \
  $(find manuscript -maxdepth 1 -name '*.tex' ! -name claim-macros.tex | sort)
python3 "$SKILLS/write-method-fidelity/scripts/check_trace.py" . \
  --manifest manuscript/audit/method_trace.json --row-index manuscript/audit/published_rows.json
```

For the compiled check use the exact final `.aux` and `.log` streams embedded as gzip/base64 blocks in the system build log, and run `write-manuscript-assembly/scripts/check_structure.py` with `--max-pages 9`. Verify the physical positions of body floats, references, appendix and checklist in the PDF; count actual content pages, not just pages of labels. `pdffonts` checks for embedded, non-Type-3 fonts. Standalone exhibit checks and regeneration are documented in `exhibits/README.md`.
