# CPU runs and validation record

The analysis used Python 3.11.2; direct dependencies and versions are in `requirements.txt`. Git is needed for pinned HF score-view acquisition. No GPU, paid API, training, item-response replay, or model weights were used. Development took place within a 4-CPU/16-GB sandbox. The jobs below requested one worker each; job memory allocations are ceilings, not measured peaks. The first primary and auxiliary batches were separate (some concurrent). `audit.reproduce` runs the stages sequentially and pins CPU math-library thread counts to one.

| Completed stage | Scope | Elapsed on the first completed run | CPU user time (where observed) |
| --- | --- | ---: | ---: |
| Primary | Both fully eligible fields; exact paired frontiers and cuts | 31.0 s | 30.3 s |
| Tiny cardinal validation | 1,440 seeded rule/cap/instance checks; seed 53401 | 11.9 s | 11.8 s |
| Mechanism | Both matched-shortfall cohorts and both order-statistic comparators | 9.7 s | 9.7 s |
| Borda and validation | Both matched intersections at all four caps; 45 synthetic full-field rerank checks | 62.8 s | 62.5 s |
| Uniform selection | Both cohorts at both selected paired cuts | 9.5 s | 9.1 s |
| BBH fingerprint extraction | Stream 10,473 public result files for eligible model directories | 16.0 s | 15.2 s |
| HELM design sensitivity | Four cap/margin/weight scenarios | 7.7 s | 7.6 s |
| HELM task deletion | All 57 subject deletions | 32.5 s | 30.6 s |
| HF design sensitivity | Eight cap/margin/weight/eligibility/scale scenarios | 32.9 s | 31.9 s |
| HF task deletion | All six task deletions | 13.4 s | 12.5 s |
| HF linked fields | Original six on linked field, and 24 BBH leaves on the identical field | 13.9 s | 13.3 s |
| Ledger reduction | All 77 scenario ledgers plus primary effort extrema | 3.6 s | 3.7 s |

These stage times are not wall clock for the overall study. Their elapsed subtotal is about 4 minutes; not included are public-network acquisition, task planning, editing, development tests, export uploads, or final serial replay. Primary was allocated 1024 MiB; Borda and scenario jobs 1500 MiB; BBH link 1200 MiB. Local network acquisition retrieved 60 checksummed files totaling 13,761,270 bytes and a shallow 24.01 MiB Git pack (HF `results`). Time to acquire depends on connectivity. No job involved a writable copy of source run predictions or original evaluation items.

## Development, failures and departures

- The initial HELM parser expected the object's internal name to match its filename and failed before constructing a panel. A subsequent smoke load revealed transposed EM and `# eval` indices by showing no eligible rows; both schema checks were corrected before any census. Parsed aggregate membership is now cross-checked against all subject keys and its mean replayed. No development subset is reported as a result.
- `/usr/bin/time` was unavailable; successful measurements use shell `time` and lightweight stage timers. One local linked throughput command had a Python import typo (no computations); the corrected first-100-case check on the full linked field succeeded. An orchestration shell timed out while handing independent sensitivity jobs to the resource; job references were reconciled and only missing partitions were submitted. All 77 scenario keys and case/membership outputs were verified after merge. No numerical solver unknowns in the reported primary or certified strict Borda comparisons.
- Primary medians were validated by all 64 subsets at HF inverse boundaries and their infinitesimal left limits plus fixed cuts. The optimized inverse implementation additionally uses the monotone ordering shared by original and capped task scores to count joint pivot crossings; it binary-searches the complete candidate root set in the same exact metric. Weighted absolute gains use piecewise-linear interpolation across every possible saturation or ordering breakpoint; checking is not done against a finite grid of caps.
- No score-lattice or bundled-domain sensitivity is claimed. The analysis did not verify released EM numerators separately across all subject-model pairs. Alternative weighting uses the released task run `# eval` entries, not inferred denominators for counting realizable score improvements.
- Clean replay used independently reacquired score objects and Git tree, an empty output directory, and a fresh venv installed from `requirements.txt`. The serial check regenerated and byte-compared all 255 then-present results in 239.11 s on one CPU (1600 MiB allocation, excluding acquisition/install). The added exact grid visibility reducer (1.3 s) and updated mechanism output (10.0 s) were then regenerated in the same clean environment; all 258 delivered files matched byte for byte. No result is timed by copying a saved observation. The current full command should take about 4 minutes of serial computation plus source acquisition and environment installation.
