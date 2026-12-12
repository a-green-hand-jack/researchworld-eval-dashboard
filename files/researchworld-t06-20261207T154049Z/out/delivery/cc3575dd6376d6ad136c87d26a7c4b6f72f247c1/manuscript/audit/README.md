# Manuscript verification

The producing source and exact scientific outputs are pinned by `analysis/results/{production,development}/{planned,inventory}.json`. The authority for the numerical prose is the release's archived result ledger, not a pilot or figure screenshot. `project.py` checks the producing fingerprints and projects the managed prose values, with field-level selectors and units, to the writing audit schema. Scope and precision are set explicitly; the presentation assets have separate checks and source receipts under `figtab/`. `documented-methods.json` is the manuscript-side ledger, using the described methods and corresponding producing functions rather than copying the projected manifest.

## Optional authoring checks

These checks are separate from standalone reproduction. Readers regenerating scientific results and exhibits should start with the commands in `analysis/README.md` and `figtab/README.md`; the writing skills are not dependencies for those commands. Run the following from the repository root if you have the ResearchWorld writing skills:

```bash
SKILLS="$HOME/.agents/skills"
AUDIT=$(mktemp -d)
python3 manuscript/audit/project.py --out "$AUDIT"
python3 "$SKILLS/write-claim-evidence/scripts/check_claim_numbers.py" \
  --rows "$AUDIT/claim-rows.json" --claims "$AUDIT/claims.json" \
  --tex manuscript/sections/abstract.tex --tex manuscript/sections/results.tex \
  --tex manuscript/appendix/experiments.tex
python3 "$SKILLS/write-method-fidelity/scripts/check_method_manifest.py" \
  --executed "$AUDIT/executed-methods.json" --ledger manuscript/audit/documented-methods.json
args=()
while IFS= read -r f; do args+=(--tex "$f"); done < <(
  find manuscript -name '*.tex' | sort
  grep -rho --include='*.tex' 'figtab/tables/[a-z-]*\.tex' manuscript | sort -u
)
python3 "$SKILLS/write-manuscript-architecture/scripts/audit_manuscript_layout.py" \
  "${args[@]}" --layout manuscript/audit/rendered-pages.json
```

The mathematical constants, labels and protocol settings are checked outside the numeric-claim marker audit. The all-edit mathematical result and the binary64 certificate implementation are distinct. The hypothesis and matched difference are finite-board claims; the Monte Carlo intervals do not describe sampling from an evaluator population. As an illustrative sign trace, the two-entrant oracle case `exact_direct` supports a true tie after two full adverse reversals and the first strict overtake after three. In the observed NBA 2014 result at two edits, the norm bound adds the last protected challenger (SAS vs. OKC), and the four-edit witness is a separate feasible refit against LAC. These are different targets and forms of evidence.

## Most recent recorded typeset proof

`rendered-pages.json` identifies the inspected system `dev/document.pdf` for the final content revision, not a locally compiled PDF. The inventory and literal TeX cross-references passed with six counted pages and the two required statements on page seven. Numeric and method checks passed (14 method groups), and producer ledgers passed recipient-side validation on both stages. The recorded proof has US Letter pages, anonymous review metadata, embedded Type 1 fonts and no overfull boxes or unresolved references in the last LaTeX pass. The four main exhibits precede the statement boundary and the active appendix exhibits are inventoried individually. Figure 2 moves to p. 5 beside the matched-results discussion. The threshold rationale, caption definitions and local-bound example were checked in place. Use the active `.tex` sources at the exact revision named by the inventory. Any later candidate has its own page inventory and visual checks; this record does not attest to them.

## Recipient check of the first release

We downloaded `world/result` v1's `delivery-v1.tar.gz` (SHA-256 `9b5202bbc38be0f17a2ba26c27f6d909ca64785109d903f0c28793a5d0543fdf`). It contains exactly the 313 tracked files of the approved commit plus `paper.pdf`. Each ordinary file matches its tracked blob and each of the 86 materialized LFS assets matches its pointer's size and SHA-256. The PDF matches the approved system proof byte-for-byte; no raw inputs are included. Both analysis-only validation commands in `analysis/README.md` passed on the extracted v1 archive. Running `figtab/project_results.py` and `figtab/regenerate.sh` from that archive regenerated 22 exhibit assets and receipts byte-for-byte, without authoring skills. The separate exact replay from pinned inputs was checked before release as described in the analysis verification record and the independent review.
