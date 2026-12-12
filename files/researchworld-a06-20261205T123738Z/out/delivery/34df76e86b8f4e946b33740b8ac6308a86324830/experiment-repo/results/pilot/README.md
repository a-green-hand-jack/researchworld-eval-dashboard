# Label-free technical pilot evidence

The five CSVs retain permitted next-token logits and argmax letters (not correctness or answer keys) for the first three frozen validation IDs and all 32 prompt variants. `inference/collect.py compare` matches `(question_id, template_id)` and valid option counts, then compares logits and labels. `reproduce.sh cached` verifies the three archived comparisons and `reproduce.sh pilot` reruns the accepted scorer and its cross-thread check from pinned assets. The rejected exploratory scorer was used only for validation; it did not enter the real outcome matrix, search, or power analysis.

| Archived file(s) | Source run and scope |
|---|---|
| `segmented_four_thread.csv`, `segmented_singleton_reference.csv` | Accepted canonical scorer: per-question fixed prefix and separate suffixes, checked against one prompt at a time with the same cut. 96/96 identical. The successful four-thread telemetry for these runs and the original 14-row batch is in `../../frozen/pilot_checks.json`. |
| `segmented_one_thread.csv` | Same accepted scorer and inputs at one thread: 96/96 identical vs `segmented_four_thread.csv`. Native process counters: 62.038071 s wall, 61.670283 s user, 0.200939 s system, 954,188 KiB peak RSS, 28,484 logical prompt tokens, 3,250 evaluated prompt tokens. |
| `rejected_multisequence.csv`, `unsegmented_singleton_reference.csv` | Early exploratory multi-sequence path compared with independent singleton full prompts. Six of 96 argmax letters differed; hence the path was rejected, not scored against labels. The early scorer source is in experiment history at `98ca5b9` (`inference/{score.c,prompt.py}`); the labeled test experiment only used the canonical source. |

Two preliminary resource launches and one sandbox invocation failed to load a backend and wrote no scores (logs ended `llama_model_load_from_file_impl: no backends are loaded. hint: use ggml_backend_load() or ggml_backend_load_all() to load a backend before calling this function` and `score: model load failed`). These startup failures preceded the timed accepted pilot counters. No withheld material was encountered.
