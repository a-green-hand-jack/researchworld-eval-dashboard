# Presentation proof checks

Checked `paper-repo:document/dev/document.pdf`, built from delivery source
`2ef2cc2d97003cd4daa4a8e40c361b08ddda78dc`, not a local TeX build.

- Main Figures 1–3: on PDF pages 5–7, full 5.50-inch placement. The minimum
  effective extracted graphic text size was 9.54 TeX pt on each; labels fit
  the text block. The plotted count scales, oracle and allocation symbols,
  zero/equality and decision threshold cues are distinct and legible.
- Main calibration table: page 7; numeric text at 9.00 TeX pt; booktabs rules
  span approximately x=128 to x=482 PDF pt inside x=108–504. No clipped or
  overlapped headers. Its +1 pp false/all and false/null denominators are
  identical by design; true-alternative rates are marked unavailable.
- Point reversals: page 14; the checked finite-frame cap is printed alongside
  the +1 pp rows (23/3,388 ≈ +0.679 pp for complement uplift). The table shows
  both directions separately from interval-based decisions.
- The system log shows no overfull boxes; extracted fonts include embedded
  TrueType figure lettering and no Type 3 faces. References begin on page 9
  in this proof, after the complete main story and main floats.

## Integration review, `paper-repo` #8

Reviewed source `5ada28a7a16fa6734d226c7fa558a2405728dffa` against the
system `dev/document.pdf` whose `built-from` exactly matched that PR head.
Figures 1–3 still occupy pp. 5–7 with 9.54 TeX pt minimum. Table 1 fits on
p. 8 (x=128.0–481.8 PDF pt, 9.00 TeX pt body). The complete half-frame table
fits on p. 14 (x=134.9–474.8 PDF pt, 9.00 TeX pt body) and shows all four
counts for each frame. References start on p. 9; no Type 3 fonts or overfull
boxes. From a checkout of that commit, all 19 figure/table assets regenerated
byte-for-byte and the 15 display tests passed.

These are checks of the listed proofs. Source-level regeneration and lettering
checks are documented in `figures/README.md`; check placement again if a later
candidate moves or rescales a float.
