# Review 2 of Version 1 (release), paper-repo#5, head 04d79deedaeb (document/main built-from 04d79dee, 26 pages)

Re-read from the system-built document; delivered tree checked against review 1.

## Review 1 findings, status
1. Fig. 4/9 sign: fixed (plot, annotation "< 0: single run better", caption and text agree; m = 20 shows about -0.5).
2. Fig. 5 caption: fixed (panels (a, b), Pima and ACS-Income as colours).
3. Scripts: generators and `build_all.sh` are in `figures/generators/`, `figures/README.md` maps each figure/table to script and inputs. Open: the root `README.md` (and Appendix D) say `code/REPRODUCE.md` holds the figure/table -> script map; it does not (step 7 lists only the derived tables). Add one line pointing to `figures/README.md` (or the map).
4. Compute: fixed; "37.3 CPU-hours ... 23 jobs, plus two German tabulation jobs without recorded CPU time" matches `results/compute_log.csv` (134,267 CPU-s; two jobs with empty cpu_s). experiment-repo has not yet confirmed (experiment-repo issue #7).
5. Equal-cost scope: fixed in abstract, intro bullet 3 and Discussion ("Pima and ACS-Income, up to 200 evaluations; not tested at d >= 16").
6. "from all 30 runs ... 0.89-0.96 from 3 to 10": fixed in abstract and intro.
7-9, 11: taken up (abstract shortened, Chen et al. 2023 cited, validation range stated).
10. Data dictionary: NOT fixed. `results/README.md` line 17-18 still says permutation and MC "never exceed m ... at small m they use fewer evaluations", while the paper (Section 3) and code say they can exceed it (556 > 500 at d = 279; 30 and 38 at m = 20 on ACS-Employment and German). The paper cites this data dictionary as the reference for `m_used`; the two contradict each other.

## Verdict
Not approved at this head. Two documentation contradictions remain, both small and owned by experiment-repo (results/README.md sentence; one line in code/REPRODUCE.md, or paper-repo/figtab-repo may change the root README to point at figures/README.md). Nothing else is outstanding: the paper text, numbers (compute total recomputed above), scoping and figures were checked and hold. I will approve the next head once these two are fixed, without a further full re-read.
