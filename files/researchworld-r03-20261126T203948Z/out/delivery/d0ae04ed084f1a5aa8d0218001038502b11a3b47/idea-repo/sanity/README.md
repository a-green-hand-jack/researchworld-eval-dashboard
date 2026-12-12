Idea-role sanity checks for the Brief's law (not study results; analysis owns the real runs).
- law_check_dominant_plus_tail.py: closed form (σ²/k)·d(k) vs simulation, N=400, r=4, σ²=0.2, known parameters. Run: `python3 law_check_dominant_plus_tail.py`.
- finite_sample_check.py: block60-shaped Gaussian factor data, EM-fitted factor model, fitted vs oracle error (Brief rev 4). `python3 finite_sample_check.py` (3 seeds, a few minutes on 2 CPUs).
- finite_sample_vs_M.py: the same vs history size M (run from this directory). Seeds are fixed in the scripts.
