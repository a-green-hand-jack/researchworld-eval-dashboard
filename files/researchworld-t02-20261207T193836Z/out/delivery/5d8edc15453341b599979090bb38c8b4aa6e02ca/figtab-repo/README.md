# figtab-repo

Presentation for the modular-addition width study. [`display-contract.md`](display-contract.md) maps planned evidence and interpretation checks; it is not a results source. Measured publication assets belong under `figures/` in the delivery repository (`paper-repo`) once the executed snapshot and story are available.

`tools/check_placed_type.py` supplements the skill proof inventory check. It needs PyMuPDF (`1.28.2` tested) and the exact system-built `document.pdf` and `built-from`; it does not compile the manuscript or replace visual inspection. Record exhibit regions in `type_regions` in the proof inventory, in PDF points (1/72 in; TeX pt differ).

```sh
python3 -m unittest discover -s tests -v
python3 tools/check_placed_type.py /path/to/document.pdf /path/to/proof-inventory.json \
  --built-from /path/to/built-from --revision "$CANDIDATE_REVISION" > placed-type.json
```

The tests exercise proof-tool behavior only. No candidate results or proof have been checked yet.