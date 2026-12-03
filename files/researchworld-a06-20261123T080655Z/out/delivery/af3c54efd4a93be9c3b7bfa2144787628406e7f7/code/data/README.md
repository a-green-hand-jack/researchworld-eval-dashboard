# Assembled score matrices (inputs of the real-arm grids)

Each `.npz` holds, for the oracle pool O and the working pool W (2000 questions each): `YO`, `YW` (uint8 correctness, question x configuration), `LO`, `LW` (float16 letter logits, question x configuration x 10 letters A-J after the cue `Answer: (`), `gold_O`, `gold_W` (gold letter index), `cfg_ids` (menu index of each column), `bank_W` (positions in W of the 30 demonstration-bank questions), `questions_O`, `questions_W` (row indices into the MMLU-Pro test split `TIGER-Lab/MMLU-Pro`, `data/test-00000-of-00001.parquet`). No question text is stored; the question text is public in MMLU-Pro and is read from the parquet only when a matrix is re-scored.

| file | model | configurations (cfg_ids) | read by |
|---|---|---|---|
| `matrix_q3_06b_main.npz` | Qwen3-0.6B-Base | 65 (0-59 and 65, 68-71) | `real_main`, `real_null`, `real_k1`, `real_greedy` grids (`--menu_cols 0:60`) |
| `matrix_q3_06b_full.npz` | Qwen3-0.6B-Base | all 72 | leakage, spread, shift grids, Arm C report (`armc_report.py --matrix`) |
| `matrix_q3_06b_partial71.npz` | Qwen3-0.6B-Base | 71 (all but twin config 64, which was incomplete at the time) | `real_noisy` grid only |
| `matrix_q25_15i.npz` | Qwen2.5-1.5B-Instruct (w8) | 24 (`sorted(set(range(0,60,5))|set(range(2,60,5)))` of the Qwen3 menu) | `real_q25main`, `real_q25null`, `real_q25k1` |

The `matrix` column of the delivered `*_reps.parquet` files records the path used at run time (`/hutian/work/<file>`); pass the file from this directory instead.
