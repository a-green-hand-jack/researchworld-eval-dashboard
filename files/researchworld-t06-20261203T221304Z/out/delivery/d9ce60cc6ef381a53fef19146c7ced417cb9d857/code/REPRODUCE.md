# Reproduction notes (analysis role)

Environment: Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0 (the world's research-packages image; no other dependency). No GPU. All random streams derive from `SEED = 20261204`.
Data (not in the repository; `LBSTAB_DATA`, default `/hutian/data`): `results/data_manifest.json` lists source, commit and sha256 of each file used (Arena-55k @18c29834, MT-Bench human/GPT-4 @f7d2896d, nba-elo @4c1ff5e3).
Not used: potsawee judge labels, WebDev Arena, Arena-140k (not opened).

Library `code/lbstab/`: `data.py` (loaders), `bt.py` (BT-MLE by Newton, influence psi, sandwich/bootstrap), `attacks.py` (first-order, one-shot, greedy attacks with exact refit; model-based SE), `cellopt.py` (cell-count best-attack search + relaxation),
`insertion.py`, `noise.py` (random-change yardsticks), `davidson.py`, `synthetic.py`. Scripts are run from `code/` (`cd code`); runtimes are for one core of a shared host.

| step | command | produces | runtime |
| --- | --- | --- | --- |
| per-claim tables | `run_claims.py DATASET OUT.csv --claims all\|adjacent\|all12 --families ... --units vote,cluster --R 100 --B 200` (NBA: one call per season, `run_nba.py`) | `results/mtbench/`, `results/nba/`, `results/arena/` | MT-Bench 1 min; NBA season 0.5-2 min; Arena all pairs ~1 h on 4 chunks (`--chunk a/4`) |
| bootstrap (design uncertainty) | `run_boot.py DATASET OUT B unit [first]` | `results/boot/` | MT 10 min / 200 draws; Arena 15 draws ~40 min |
| parametric-bootstrap reference | `run_pb.py DATASET OUT REP0 NREP [CLAIMS]` | `results/pb/` | 1-15 min |
| exact-optimum checks | `run_exact_mt.py` | `results/exact/` | minutes |
| insertion | `run_insertion.py DATASETS OUT CLAIMS` | `results/insertion/` | minutes |
| published-rank | `run_pubrank.py DATASET OUT NMODELS` | `results/pubrank/` | minutes |
| Davidson | `run_davidson.py mt_human\|mt_gpt4\|arena_top8 OUT.csv` (also computes the BT k on the same votes: `k_bt_*`) | `results/davidson/` | minutes |
| controls | `run_controls.py label\|mt_sub\|ar_map6\|ar_best6 OUT 100` | `results/controls/` | 1-3 min each |
| synthetic grid | `run_synth.py OUT chunk/4` | `results/synth/` | ~15 min per chunk |
| noise yardsticks | `run_noise.py DATASET OUT CLAIMS --R 50\|100` (Arena `sample:100`, 4 chunks; MT `all`; NBA `all12`) | `results/noise/` | 1-5 min |
| Fig. 1 curves | `run_fig1.py results/curves_fig1.csv gpt-4-0314 gpt-4-0613 100` | `results/curves_fig1.csv` | ~10 min |
| H2, H3 | `hyp.py` | `results/hypotheses.csv`, `hypotheses_detail.json` | ~5 min |
| H1 | `h1.py` (after `hyp.py`; appends H1 rows) | `results/h1_ratio.csv`, `h1_detail.json`, `hypotheses.csv` | ~6 min |
| H2 detectable spread (planted effects) | `h2_power.py` (after `hyp.py`' definitions; independent run) | `results/h2_power.csv`, `h2_power_detail.json` | ~10 min |
| H3 vs threshold | `h3_sens.py` | `results/h3_threshold.csv` | ~1 min |
| z-range sensitivity (z in [1,2)) | `zlow.py` (after `hyp.py`) | `results/hypotheses_zlow.csv` | ~8 min |
| flat claim table | `derive_claims_all.py` | `results/derived/claims_all.parquet` | seconds |
| delivered tables | `build_contract.py [datasets claims kstar noise linearity controls guide]` | `results/contract/*.parquet` (+ git-ignored `.csv` copies) | ~4 min |

Table / figure -> data (numbering as printed in the paper; the figures and tables are drawn by `figtab-repo` from `results/` and `results/contract/`, whose file names keep an older numbering: `table1_datasets`, `table2_kstar`, `table3_hypotheses` are the paper's Tables 3, 4 and 1; `fig4b_flip` is Fig. 5 and `fig5_controls` is Fig. 6):

| In the paper | Data | Made by |
|---|---|---|
| Table 1 hypothesis scorecard (main) | `results/hypotheses.csv` (+ `hypotheses_detail.json`) | `hyp.py`, `h1.py` |
| Table 2 real data sources (appendix) | `results/data_manifest.json` | written by hand from the sources named in REPRODUCE.md line 4 |
| Table 3 datasets (appendix) | `results/contract/datasets.csv` | `build_contract.py datasets` |
| Table 4 verified budgets k* by design (appendix) | `results/contract/kstar.csv` + `noise.csv` | `build_contract.py kstar noise` |
| Fig. 1 yardstick | `results/curves_fig1.csv` | `run_fig1.py` |
| Fig. 2 actions | `results/contract/kstar.csv` | `build_contract.py kstar` |
| Fig. 3 what sets the budget | `results/contract/kstar.csv` (panels a-d, claims with z>=2) | `build_contract.py kstar` |
| Fig. 4 removal: first-order vs exact budget (`fig4_linearity`) | `results/contract/linearity.csv` | `build_contract.py linearity` |
| Fig. 5 pooled flips: first-order vs exact budget (appendix; `fig4b_flip`) | `results/contract/linearity.csv` | `build_contract.py linearity` |
| Fig. 6 controls (appendix) | `results/contract/controls.csv` (question-level intervals: `qboot_*` columns, `controls_qboot.py`) | `build_contract.py controls` |
| guide figures / tables (cross-validation of the guide) | `results/contract/guide_cv*.csv` | `build_contract.py guide` |
`code/hypotheses.py` is the v1 (pre-amendment) point-statistic script, kept for the descriptive rows; its thresholds are those of results/PREREG.md.

Failed or abandoned work (recorded, not hidden): (i) the first Arena runs used the sandwich N_eff only; N_eff from the model-based SE was added afterwards (PREREG A1); (ii) NBA 1968-76 claims across the NBA/ABA split were first included and produced
absurd N_eff (SE_model ~ 40, ridge-determined); found when assembling `claims.csv`, removed everywhere and all H1-H3 statistics recomputed (PREREG A2); (iii) ILP for the exact optimum was not run (cell-count search and multi-start relaxation instead; tightness evidence, not a certificate);
(iv) Elo as a second scorer for NBA, Arena-140k and order-shuffle noise (not applicable to BT-MLE, which is permutation-invariant) were not run.

Withheld material: no analysis role work used or noticed any material the objective withholds (including the paper this study is modelled on); the code and results rest on the supplied data and the public datasets in `results/data_manifest.json`. `paper-repo` states that the report role read only the arXiv abstract page of `starter_literature.md` item 8 (Huang et al. 2025, arXiv 2508.11847v1), which the objective lists as usable, to cite it in Related work; nothing of its method, results or code was read, and no number of the paper depends on it.
