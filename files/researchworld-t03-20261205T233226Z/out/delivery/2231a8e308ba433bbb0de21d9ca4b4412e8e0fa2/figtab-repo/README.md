# figtab-repo: figures and tables

Generators for the paper's figures and tables. Each script reads result files of `experiment-repo` (path given on the command line, never copied by hand), writes a vector PDF or a `.tex` table fragment, and records input hashes in `MANIFEST.json`.

- `src/figstyle.py`: sizes, fonts, colours (one fixed colour per model/claim). Venue sizes are in `VENUE` until `venue-repo` answers.
- `src/manifest.py`: input/output hashes; minimum-type-size check on each figure.
- `scripts/`: one script per figure/table (added as results arrive).

Delivery: generated figures and `.tex` tables go to `figures/` of `paper-repo` `dev`; generators stay here. Status: infrastructure only; no figure exists yet because no result file exists. Layout is tested on throwaway synthetic input that is not delivered.
