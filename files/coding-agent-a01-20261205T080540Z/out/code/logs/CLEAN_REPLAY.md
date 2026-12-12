# Clean replay and final proof check

**2026-12-05 UTC, Linux x86-64 / Debian 12 userspace.** Extracted the release candidate ZIP to an empty directory with no `data/` and no Python environment, verified `ARTIFACTS.sha256`, created a new CPython 3.11.2 environment with the documented `uv` commands, installed all 13 pins, then ran `bash reproduce.sh` from the extraction root. The system TeX installation and uv's downloaded-wheel cache were available; this was not a fresh provision of system packages. The acquisition step fetched all three input artifacts anew using the recorded public URLs, then checked their SHA-256s. This regenerated the score matrices, all interventions/controls, and all tables and the figure; it was not a replay from the saved outcome CSVs.

All checks passed. `RESULTS.sha256` matched exactly for all 16 result, exhibit, and filled-checklist files. The rebuilt paper matched the distributed paper **byte-for-byte**, SHA-256 `8bf95fe06b47eda188fc1345daebaf5ddedcd91b74568bc82d4db292a57a2136`. `code/verify.py` checked the actual recovered source rows: exhaustive size-b subsets on Open LLM (full eligible target census) and constructed optima / coordinate bounds on HELM. Independent reference-budget counts reproduced all six main-cohort values, and verified the paired switch counts. Separately, the figure/table renderer validates contrast arithmetic from the saved perturbations and confirms both budget profiles pass through the table's reference point. No new model evaluations or training occurred.

| Timed replay action | Wall s | CPU s (user + sys) | Peak child RSS (KiB) |
|---|---:|---:|---:|
| Download/verify pinned inputs | 2.7505 | 0.3612 | 18,164 |
| Unit tests | 1.0314 | 1.0307 | 42,916 |
| Compute all outcomes | 1.8206 | 1.8214 | 104,628 |
| Generate exhibits (fresh Matplotlib font cache) | 2.5332 | 2.5324 | 106,296 |
| Build LaTeX/PDF | 4.1768 | 4.1256 | 42,668 |
| Independent verification | 1.0889 | 1.0906 | 116,324 |
| Recorded subtotal | 13.4014 | 10.9619 | — |

This subtotal excludes Python dependency installation (~64 s for uv's install phase), checksums outside the timing wrapper, the checklist filling command, human/agent time, packaging and PDF visual rendering. The per-command child RSS is not a whole-process-tree maximum or an allocation.

**Proof.** Opened the final PDF and inspected the placed figure and tables at page width; axes and legend are legible and the page layout is within the style. Table 2 shows the fractional Open LLM deletion median as +42.5 pp rather than rounding it to a whole pp. Final build: no overflow, unresolved citations/references or LaTeX/package warnings; one underfull output vbox at the float-heavy page 5 had no clipping or lost text. The main text ends on page 6; there are 17 pages including references, appendices and the complete checklist. Embedded fonts and 59 internal / 27 web link annotations passed programmatic inspection (`validation.json`). Neither the paper nor the inherited checklist has a local-file link action in the final PDF. External URLs were checked for valid web URI structure, not guaranteed to remain live.

The final packaging pass added this replay record and diagnostic logs; the analysis and reproduction recipe, inputs-by-hash, evidence and PDF bytes validated above were retained.
