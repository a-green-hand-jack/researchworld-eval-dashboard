# Checklist (HMM: A=trans, B=emission, vector_a=initial)
- analysis.py numpy/scipy only, no banned imports
- candidate_summary.csv candidate,n_free_values,objective,criterion,chosen (all K, interior chosen)
- matrix_a, matrix_b (row,symbol,symbol_label,value), vector_a, fit_trace (chosen K only, run/step/objective/relative_change)
- local_weights.npy (N x K, global_index order), neighbor_summary, local_assignments, stream_diagnostics, diagnostics.png
- normalization, reproducibility (seeded, restarts agree), simulated known-truth check
- selection: BIC + held-out (leave-sequence-out) + marginal gain + occupancy + merge-loss + uncertainty + symbol/ordering differences
