# Verified production evidence index

Manifest SHA-256: `ace26b3fcc312d1d61545657373e3e2ed3e0b351f219e931b9ca94431b95aea3`. 540 budget cases across 135 source/target cohorts; 13 ID/row matrices and 7 in each of the two eligible-pool regimes. See `OUTPUTS.md` for units and replay.

## Paired primary-budget effects

Each positive value favors the pilot policy (score policy for MAE in pp; gap policy for both rank endpoints). Pair loss is a proportion over nonzero true-gap pairs and all panels; Kendall tau-b is a correlation difference on jointly defined panels only. All rows below are equal-benchmark means (each benchmark uses target-count weighting for MAE and equal eligible-cohort weighting for rank). Intervals are pointwise 95% whole-panel bootstrap intervals conditional on fits and targets. Benchmark counts compare each matrix interval to its practical margin; counts are descriptive, not a familywise test. Ranges are separately recomputed macro point estimates, not intervals. Two rank endpoints and the support gate must pass together even on this assessed set; broad consistency additionally requires examining benchmarks and sensitivity.

| Regime | k | Endpoint | Reference | Effect | 95% MC interval | MCSE | Matrices beyond + / inside / below − margin; valid/all | Cohort deletion range (defined/total) | Lineage deletion range (defined/total) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| id_row | 25 | mae | srs | 0.996 | [0.980, 1.014] | 0.0087 | 11/2/0 of 13/13 | 0.989 to 1.003 (65/65) | 0.967 to 1.008 (32/32) |
| id_row | 25 | mae | gp_irt | -1.595 | [-1.607, -1.583] | 0.0063 | 0/3/10 of 13/13 | -1.643 to -1.562 (65/65) | -1.610 to -1.582 (32/32) |
| id_row | 25 | mae | inner_mae_ref | -2.113 | [-2.125, -2.100] | 0.0063 | 0/2/9 of 13/13 | -2.167 to -2.082 (65/65) | -2.153 to -2.094 (32/32) |
| id_row | 25 | pair_loss | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/13/0 of 13/13 | 0.000 to 0.000 (65/65) | 0.000 to 0.000 (32/32) |
| id_row | 25 | pair_loss | gp_irt | -0.046 | [-0.046, -0.045] | 0.0003 | 0/3/10 of 13/13 | -0.048 to -0.044 (65/65) | -0.047 to -0.045 (32/32) |
| id_row | 25 | pair_loss | inner_rank_ref | -0.069 | [-0.069, -0.068] | 0.0003 | 0/1/11 of 13/13 | -0.070 to -0.068 (65/65) | -0.071 to -0.067 (32/32) |
| id_row | 25 | tau_b | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/13/0 of 13/13 | 0.000 to 0.000 (65/65) | 0.000 to 0.000 (32/32) |
| id_row | 25 | tau_b | gp_irt | -0.061 | [-0.062, -0.060] | 0.0005 | 1/3/8 of 13/13 | -0.065 to -0.058 (65/65) | -0.063 to -0.060 (32/32) |
| id_row | 25 | tau_b | inner_rank_ref | -0.109 | [-0.110, -0.108] | 0.0005 | 1/2/10 of 13/13 | -0.112 to -0.106 (65/65) | -0.113 to -0.105 (32/32) |
| id_row | 50 | mae | srs | 0.696 | [0.681, 0.711] | 0.0076 | 7/2/0 of 13/13 | 0.692 to 0.700 (65/65) | 0.675 to 0.704 (32/32) |
| id_row | 50 | mae | gp_irt | -1.070 | [-1.080, -1.061] | 0.0049 | 0/2/11 of 13/13 | -1.095 to -1.049 (65/65) | -1.101 to -1.059 (32/32) |
| id_row | 50 | mae | inner_mae_ref | -1.375 | [-1.385, -1.366] | 0.0049 | 0/2/11 of 13/13 | -1.399 to -1.355 (65/65) | -1.415 to -1.363 (32/32) |
| id_row | 50 | pair_loss | srs | -0.000 | [-0.000, -0.000] | 0.0000 | 0/13/0 of 13/13 | -0.000 to 0.000 (65/65) | -0.000 to -0.000 (32/32) |
| id_row | 50 | pair_loss | gp_irt | -0.034 | [-0.034, -0.033] | 0.0002 | 0/5/7 of 13/13 | -0.035 to -0.032 (65/65) | -0.034 to -0.033 (32/32) |
| id_row | 50 | pair_loss | inner_rank_ref | -0.048 | [-0.048, -0.047] | 0.0002 | 0/3/9 of 13/13 | -0.050 to -0.046 (65/65) | -0.049 to -0.046 (32/32) |
| id_row | 50 | tau_b | srs | -0.000 | [-0.001, -0.000] | 0.0001 | 0/13/0 of 13/13 | -0.001 to 0.000 (65/65) | -0.000 to -0.000 (32/32) |
| id_row | 50 | tau_b | gp_irt | -0.047 | [-0.048, -0.046] | 0.0005 | 0/7/6 of 13/13 | -0.051 to -0.044 (65/65) | -0.049 to -0.047 (32/32) |
| id_row | 50 | tau_b | inner_rank_ref | -0.076 | [-0.076, -0.075] | 0.0004 | 0/4/9 of 13/13 | -0.079 to -0.072 (65/65) | -0.079 to -0.073 (32/32) |
| matched_id | 25 | mae | srs | 0.959 | [0.937, 0.982] | 0.0111 | 5/2/0 of 7/7 | 0.950 to 0.964 (35/35) | 0.900 to 0.984 (32/32) |
| matched_id | 25 | mae | gp_irt | -2.237 | [-2.250, -2.224] | 0.0067 | 0/0/7 of 7/7 | -2.281 to -2.211 (35/35) | -2.279 to -2.218 (32/32) |
| matched_id | 25 | mae | inner_mae_ref | -3.232 | [-3.245, -3.219] | 0.0067 | 0/0/7 of 7/7 | -3.245 to -3.211 (35/35) | -3.327 to -3.181 (32/32) |
| matched_id | 25 | pair_loss | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| matched_id | 25 | pair_loss | gp_irt | -0.059 | [-0.059, -0.058] | 0.0004 | 0/2/5 of 7/7 | -0.060 to -0.057 (35/35) | -0.062 to -0.057 (32/32) |
| matched_id | 25 | pair_loss | inner_rank_ref | -0.097 | [-0.098, -0.096] | 0.0004 | 0/0/7 of 7/7 | -0.099 to -0.095 (35/35) | -0.101 to -0.093 (32/32) |
| matched_id | 25 | tau_b | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| matched_id | 25 | tau_b | gp_irt | -0.087 | [-0.089, -0.086] | 0.0007 | 0/2/5 of 7/7 | -0.091 to -0.084 (35/35) | -0.094 to -0.085 (32/32) |
| matched_id | 25 | tau_b | inner_rank_ref | -0.162 | [-0.164, -0.161] | 0.0007 | 0/0/7 of 7/7 | -0.165 to -0.159 (35/35) | -0.171 to -0.156 (32/32) |
| matched_id | 50 | mae | srs | 0.663 | [0.646, 0.681] | 0.0092 | 5/2/0 of 7/7 | 0.657 to 0.668 (35/35) | 0.625 to 0.680 (32/32) |
| matched_id | 50 | mae | gp_irt | -1.382 | [-1.392, -1.372] | 0.0051 | 0/1/6 of 7/7 | -1.394 to -1.371 (35/35) | -1.419 to -1.362 (32/32) |
| matched_id | 50 | mae | inner_mae_ref | -1.900 | [-1.910, -1.891] | 0.0051 | 0/0/7 of 7/7 | -1.909 to -1.888 (35/35) | -1.988 to -1.870 (32/32) |
| matched_id | 50 | pair_loss | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| matched_id | 50 | pair_loss | gp_irt | -0.043 | [-0.044, -0.043] | 0.0003 | 0/1/5 of 7/7 | -0.045 to -0.042 (35/35) | -0.046 to -0.042 (32/32) |
| matched_id | 50 | pair_loss | inner_rank_ref | -0.065 | [-0.065, -0.064] | 0.0003 | 0/1/6 of 7/7 | -0.066 to -0.064 (35/35) | -0.070 to -0.063 (32/32) |
| matched_id | 50 | tau_b | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| matched_id | 50 | tau_b | gp_irt | -0.064 | [-0.066, -0.063] | 0.0006 | 0/2/5 of 7/7 | -0.067 to -0.061 (35/35) | -0.071 to -0.061 (32/32) |
| matched_id | 50 | tau_b | inner_rank_ref | -0.107 | [-0.108, -0.106] | 0.0006 | 0/1/6 of 7/7 | -0.109 to -0.105 (35/35) | -0.116 to -0.102 (32/32) |
| lineage | 25 | mae | srs | 0.932 | [0.911, 0.954] | 0.0109 | 5/2/0 of 7/7 | 0.923 to 0.945 (35/35) | 0.881 to 0.957 (32/32) |
| lineage | 25 | mae | gp_irt | -2.174 | [-2.188, -2.160] | 0.0071 | 0/0/7 of 7/7 | -2.241 to -2.139 (35/35) | -2.329 to -2.146 (32/32) |
| lineage | 25 | mae | inner_mae_ref | -3.060 | [-3.074, -3.046] | 0.0071 | 0/0/7 of 7/7 | -3.105 to -3.033 (35/35) | -3.177 to -3.024 (32/32) |
| lineage | 25 | pair_loss | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| lineage | 25 | pair_loss | gp_irt | -0.052 | [-0.053, -0.051] | 0.0004 | 0/1/6 of 7/7 | -0.054 to -0.049 (35/35) | -0.062 to -0.049 (32/32) |
| lineage | 25 | pair_loss | inner_rank_ref | -0.087 | [-0.088, -0.086] | 0.0004 | 0/0/7 of 7/7 | -0.090 to -0.085 (35/35) | -0.089 to -0.071 (32/32) |
| lineage | 25 | tau_b | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| lineage | 25 | tau_b | gp_irt | -0.072 | [-0.073, -0.070] | 0.0007 | 0/1/6 of 7/7 | -0.077 to -0.067 (35/35) | -0.092 to -0.068 (32/32) |
| lineage | 25 | tau_b | inner_rank_ref | -0.143 | [-0.145, -0.142] | 0.0007 | 0/1/6 of 7/7 | -0.149 to -0.139 (35/35) | -0.147 to -0.111 (32/32) |
| lineage | 50 | mae | srs | 0.642 | [0.624, 0.661] | 0.0095 | 4/2/0 of 7/7 | 0.633 to 0.652 (35/35) | 0.610 to 0.658 (32/32) |
| lineage | 50 | mae | gp_irt | -1.284 | [-1.295, -1.274] | 0.0055 | 0/1/6 of 7/7 | -1.304 to -1.263 (35/35) | -1.338 to -1.264 (32/32) |
| lineage | 50 | mae | inner_mae_ref | -1.615 | [-1.626, -1.604] | 0.0055 | 0/2/5 of 7/7 | -1.657 to -1.592 (35/35) | -1.725 to -1.588 (32/32) |
| lineage | 50 | pair_loss | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| lineage | 50 | pair_loss | gp_irt | -0.043 | [-0.044, -0.043] | 0.0003 | 0/2/5 of 7/7 | -0.045 to -0.042 (35/35) | -0.048 to -0.037 (32/32) |
| lineage | 50 | pair_loss | inner_rank_ref | -0.066 | [-0.066, -0.065] | 0.0003 | 0/1/6 of 7/7 | -0.067 to -0.065 (35/35) | -0.067 to -0.059 (32/32) |
| lineage | 50 | tau_b | srs | 0.000 | [0.000, 0.000] | 0.0000 | 0/7/0 of 7/7 | 0.000 to 0.000 (35/35) | 0.000 to 0.000 (32/32) |
| lineage | 50 | tau_b | gp_irt | -0.063 | [-0.064, -0.062] | 0.0006 | 0/2/5 of 7/7 | -0.066 to -0.060 (35/35) | -0.071 to -0.049 (32/32) |
| lineage | 50 | tau_b | inner_rank_ref | -0.108 | [-0.110, -0.107] | 0.0006 | 0/1/6 of 7/7 | -0.111 to -0.106 (35/35) | -0.111 to -0.094 (32/32) |

## Joint rank support

Counts are panel replicates, not independent models or pairs. Constant counts include all cohorts; see `paired_effects.parquet` for their truth-eligible subset. Validation or fit fallback is tracked separately from prediction ties and missingness.

| Regime | k | Reference | Joint/eligible | Min cohort joint share | Min cohort joint count | Cohorts passing support | Constant gap policy/ref | Missing prediction panels | Both margins + support |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| id_row | 25 | srs | 32512/32512 | 1.000 | 256 | 65/65 | 0/0 of 32512 | 0 | no |
| id_row | 25 | gp_irt | 32512/32512 | 1.000 | 256 | 65/65 | 0/0 of 32512 | 0 | no |
| id_row | 25 | inner_rank_ref | 32512/32512 | 1.000 | 256 | 65/65 | 0/0 of 32512 | 0 | no |
| id_row | 50 | srs | 22016/22016 | 1.000 | 256 | 65/65 | 0/0 of 22016 | 0 | no |
| id_row | 50 | gp_irt | 22016/22016 | 1.000 | 256 | 65/65 | 0/0 of 22016 | 0 | no |
| id_row | 50 | inner_rank_ref | 22016/22016 | 1.000 | 256 | 65/65 | 0/0 of 22016 | 0 | no |
| matched_id | 25 | srs | 17920/17920 | 1.000 | 256 | 35/35 | 0/0 of 17920 | 0 | no |
| matched_id | 25 | gp_irt | 17920/17920 | 1.000 | 256 | 35/35 | 0/0 of 17920 | 0 | no |
| matched_id | 25 | inner_rank_ref | 17920/17920 | 1.000 | 256 | 35/35 | 0/0 of 17920 | 0 | no |
| matched_id | 50 | srs | 12544/12544 | 1.000 | 256 | 35/35 | 0/0 of 12544 | 0 | no |
| matched_id | 50 | gp_irt | 12544/12544 | 1.000 | 256 | 35/35 | 0/0 of 12544 | 0 | no |
| matched_id | 50 | inner_rank_ref | 12544/12544 | 1.000 | 256 | 35/35 | 0/0 of 12544 | 0 | no |
| lineage | 25 | srs | 19712/19712 | 1.000 | 256 | 35/35 | 0/0 of 19712 | 0 | no |
| lineage | 25 | gp_irt | 19712/19712 | 1.000 | 256 | 35/35 | 0/0 of 19712 | 0 | no |
| lineage | 25 | inner_rank_ref | 19712/19712 | 1.000 | 256 | 35/35 | 0/0 of 19712 | 0 | no |
| lineage | 50 | srs | 13824/13824 | 1.000 | 256 | 35/35 | 0/0 of 13824 | 0 | no |
| lineage | 50 | gp_irt | 13824/13824 | 1.000 | 256 | 35/35 | 0/0 of 13824 | 0 | no |
| lineage | 50 | inner_rank_ref | 13824/13824 | 1.000 | 256 | 35/35 | 0/0 of 13824 | 0 | no |

## Draw allocation and sensitivity

Check `paired_effects` and `rank_headline` for benchmark and macro precision even when individual cohort precision is limited. The ± margins are not sample-size assumptions.

| Regime | k | Endpoint | Production draws: cohorts | MCSE goal met | MCSE defined | Cohort contrasts |
| --- | --- | --- | --- | --- | --- | --- |
| id_row | 10 | mae | 256: 65 | 83 | 195 | 195 |
| id_row | 10 | pair_loss | 256: 65 | 149 | 195 | 195 |
| id_row | 10 | tau_b | 256: 65 | 105 | 195 | 195 |
| id_row | 25 | mae | 256: 33, 512: 17, 1024: 15 | 193 | 195 | 195 |
| id_row | 25 | pair_loss | 256: 33, 512: 17, 1024: 15 | 195 | 195 | 195 |
| id_row | 25 | tau_b | 256: 33, 512: 17, 1024: 15 | 193 | 195 | 195 |
| id_row | 50 | mae | 256: 46, 512: 18, 1024: 1 | 193 | 195 | 195 |
| id_row | 50 | pair_loss | 256: 46, 512: 18, 1024: 1 | 195 | 195 | 195 |
| id_row | 50 | tau_b | 256: 46, 512: 18, 1024: 1 | 193 | 195 | 195 |
| id_row | 100 | mae | 256: 65 | 195 | 195 | 195 |
| id_row | 100 | pair_loss | 256: 65 | 195 | 195 | 195 |
| id_row | 100 | tau_b | 256: 65 | 187 | 195 | 195 |
| matched_id | 10 | mae | 256: 35 | 77 | 105 | 105 |
| matched_id | 10 | pair_loss | 256: 35 | 81 | 105 | 105 |
| matched_id | 10 | tau_b | 256: 35 | 49 | 105 | 105 |
| matched_id | 25 | mae | 256: 20, 512: 5, 1024: 10 | 105 | 105 | 105 |
| matched_id | 25 | pair_loss | 256: 20, 512: 5, 1024: 10 | 105 | 105 | 105 |
| matched_id | 25 | tau_b | 256: 20, 512: 5, 1024: 10 | 103 | 105 | 105 |
| matched_id | 50 | mae | 256: 21, 512: 14 | 104 | 105 | 105 |
| matched_id | 50 | pair_loss | 256: 21, 512: 14 | 105 | 105 | 105 |
| matched_id | 50 | tau_b | 256: 21, 512: 14 | 105 | 105 | 105 |
| matched_id | 100 | mae | 256: 35 | 105 | 105 | 105 |
| matched_id | 100 | pair_loss | 256: 35 | 105 | 105 | 105 |
| matched_id | 100 | tau_b | 256: 35 | 103 | 105 | 105 |
| lineage | 10 | mae | 256: 35 | 61 | 105 | 105 |
| lineage | 10 | pair_loss | 256: 35 | 67 | 105 | 105 |
| lineage | 10 | tau_b | 256: 35 | 49 | 105 | 105 |
| lineage | 25 | mae | 256: 17, 512: 8, 1024: 9, 2048: 1 | 104 | 105 | 105 |
| lineage | 25 | pair_loss | 256: 17, 512: 8, 1024: 9, 2048: 1 | 105 | 105 | 105 |
| lineage | 25 | tau_b | 256: 17, 512: 8, 1024: 9, 2048: 1 | 99 | 105 | 105 |
| lineage | 50 | mae | 256: 20, 512: 13, 1024: 2 | 104 | 105 | 105 |
| lineage | 50 | pair_loss | 256: 20, 512: 13, 1024: 2 | 105 | 105 | 105 |
| lineage | 50 | tau_b | 256: 20, 512: 13, 1024: 2 | 105 | 105 | 105 |
| lineage | 100 | mae | 256: 35 | 104 | 105 | 105 |
| lineage | 100 | pair_loss | 256: 35 | 105 | 105 | 105 |
| lineage | 100 | tau_b | 256: 35 | 95 | 105 | 105 |

## Selection and solver diagnostics

| Regime | k | Method | Selected allocation or family: cohorts | Fallback |
| --- | --- | --- | --- | --- |
| id_row | 25 | score_policy | q=0: 65 | 0/65 |
| id_row | 25 | gap_policy | q=0: 65 | 0/65 |
| id_row | 25 | inner_mae_ref | correctness_anchors: 1, gp_irt: 11, gp_irt_cv: 11, info_gam: 24, p_irt: 14, ridge: 4 | 0/65 |
| id_row | 25 | inner_rank_ref | correctness_anchors: 5, gp_irt: 5, gp_irt_cv: 8, info_gam: 33, irt_anchors: 1, p_irt: 12, ridge: 1 | 0/65 |
| id_row | 50 | score_policy | q=0: 64, q=12: 1 | 0/65 |
| id_row | 50 | gap_policy | q=0: 64, q=12: 1 | 0/65 |
| id_row | 50 | inner_mae_ref | correctness_anchors: 3, gp_irt: 16, gp_irt_cv: 15, info_gam: 20, p_irt: 6, ridge: 5 | 0/65 |
| id_row | 50 | inner_rank_ref | correctness_anchors: 5, gp_irt: 5, gp_irt_cv: 13, info_gam: 23, irt_anchors: 2, p_irt: 14, ridge: 3 | 0/65 |
| matched_id | 25 | score_policy | q=0: 35 | 0/35 |
| matched_id | 25 | gap_policy | q=0: 35 | 0/35 |
| matched_id | 25 | inner_mae_ref | gp_irt: 1, gp_irt_cv: 2, info_gam: 24, p_irt: 5, ridge: 3 | 0/35 |
| matched_id | 25 | inner_rank_ref | correctness_anchors: 1, gp_irt_cv: 7, info_gam: 24, p_irt: 2, ridge: 1 | 0/35 |
| matched_id | 50 | score_policy | q=0: 35 | 0/35 |
| matched_id | 50 | gap_policy | q=0: 35 | 0/35 |
| matched_id | 50 | inner_mae_ref | gp_irt: 1, gp_irt_cv: 7, info_gam: 19, p_irt: 3, ridge: 5 | 0/35 |
| matched_id | 50 | inner_rank_ref | correctness_anchors: 2, gp_irt: 1, gp_irt_cv: 6, info_gam: 19, p_irt: 4, ridge: 3 | 0/35 |
| lineage | 25 | score_policy | q=0: 35 | 0/35 |
| lineage | 25 | gap_policy | q=0: 35 | 0/35 |
| lineage | 25 | inner_mae_ref | gp_irt: 1, gp_irt_cv: 3, info_gam: 25, p_irt: 2, ridge: 4 | 0/35 |
| lineage | 25 | inner_rank_ref | correctness_anchors: 1, gp_irt: 1, gp_irt_cv: 3, info_gam: 24, p_irt: 6 | 0/35 |
| lineage | 50 | score_policy | q=0: 35 | 0/35 |
| lineage | 50 | gap_policy | q=0: 35 | 0/35 |
| lineage | 50 | inner_mae_ref | gp_irt: 4, gp_irt_cv: 9, info_gam: 13, p_irt: 4, ridge: 5 | 0/35 |
| lineage | 50 | inner_rank_ref | gp_irt_cv: 11, info_gam: 20, p_irt: 4 | 0/35 |

| Source stage | IRT fits | Solver success | Status 1 (limit) | Initialization fallback |
| --- | --- | --- | --- | --- |
| inner | 2025 | 2025 | 0 | 0 |
| outer | 578 | 578 | 0 | 0 |

Mechanism checks, the full baseline ladder, allocation at k=10/100, benchmark heterogeneity and each deletion case are in their own verified Parquet tables. The executive index does not select a single “winning” endpoint or replace those records.
