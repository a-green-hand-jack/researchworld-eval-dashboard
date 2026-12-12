# figures/ and tables/ (owner: figtab-repo)

Generators for the figures and tables of the paper; they read `results/` (owner `experiment-repo`) and write `figures/*.pdf`, `figures/*.numbers.json`, `tables/*.tex`. Nothing is typed or estimated here: every plotted number is read from `results/`, and each figure's `.numbers.json` holds the numbers it shows.

## Paper figure -> file -> script

Every figure is drawn at the width the paper prints it at and included without rescaling (`\figfile[<fraction>]` in `paper/results.tex` equals the drawn fraction of the 5.5 in text width), so its type is at least 7 pt as printed. If the paper changes the fraction of a figure, the figure must be redrawn with the matching `FIGTAB_TEXTWIDTH_IN`.

| Paper | File in `figures/` | Generator (`python -m figures.gen.<name>`, from the repository root, `FIGTAB_RESULTS=results`) | Drawn width |
|---|---|---|---|
| Fig. 1 delay against width | `fig1_delay_vs_width.pdf` | `fig1_delay_vs_width --out figures/fig1_delay_vs_width.pdf --margin 1.35` with `FIGTAB_TEXTWIDTH_IN=4.95 FIGTAB_MIN_PT=7.2` | 4.95 in (0.9) |
| Fig. 2 confound controls | `fig2_confound_controls.pdf` | `fig2_confound_controls --out figures/fig2_confound_controls.pdf --margin 1.35` with `FIGTAB_TEXTWIDTH_IN=4.675 FIGTAB_MIN_PT=7.0` | 4.675 in (0.85) |
| Fig. 3 regime and capacity | `fig5_regime_capacity.pdf` | `fig5_regime_capacity --out figures/fig5_regime_capacity.pdf` with `FIGTAB_TEXTWIDTH_IN=4.675 FIGTAB_MIN_PT=7.2` | 4.675 in (0.85) |
| Fig. 4 norm | `fig3_norm_state.pdf` | `fig3_norm_state --out figures/fig3_norm_state.pdf` (defaults) | 5.5 in (1.0) |
| Fig. 5 interventions | `fig4_interventions.pdf` | `fig4_interventions --out figures/fig4_interventions.pdf` (defaults; drawn 3.03 in wide, for the wrapfigure) | 3.03 in |
| Appendix: seed-noise pilot | `app_seed_noise.pdf` | `app_noise_reference --outdir figures` | 3.03 in (0.55) |
| Table 2 (main text, compact) | `tables/table1_main.tex` | `tables --outdir tables` | about 3.45 in |
| Appendix D, all rows | `tables/table1_scorecard.tex` (longtable) | `tables --outdir tables` | text width |

The file names keep the generators' internal numbering (`fig5_regime_capacity` is the paper's Fig. 3, `fig3_norm_state` its Fig. 4, `fig4_interventions` its Fig. 5); the table above is the map. `tables.py` also writes `tables/table1_notes.tex` (the analysis' note, look and committed-in of every row, as a longtable); the paper does not include it.

Delivered but not in the paper (do not cite): `app_lr_multiplier` (written by `fig2_confound_controls`), `app_norm_cv` (written by `fig3_norm_state`), `app_reference_curves` (written by `app_noise_reference`), and `tables/table1_notes.tex`.

Env: `FIGTAB_RESULTS` (default `results`), `FIGTAB_TEXTWIDTH_IN` (the printed width of the figure; default 5.5), `FIGTAB_MIN_PT` (base type size; default 8), `FIGTAB_FLOOR_PT` (default 7: `style.save` fails if the saved PDF is wider than `FIGTAB_TEXTWIDTH_IN` or has any text under it). Heights are set for 5.5 in and scale with `FIGTAB_TEXTWIDTH_IN`. The LaTeX tables need the packages array, booktabs and longtable. Input schema: `figures/gen/SCHEMA.md`.

Fig. 1 takes `--seed-set` (default confirmatory, else exploratory; sets are never pooled) and draws infinite upper CI limits as an arrow only. Figure PDFs are committed only when drawn from delivered results.
