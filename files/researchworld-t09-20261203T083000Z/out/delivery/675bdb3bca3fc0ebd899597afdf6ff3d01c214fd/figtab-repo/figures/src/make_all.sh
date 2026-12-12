#!/bin/sh
# Regenerate every figure and table from the delivered results (default ../../results, or GATE_RESULTS=<dir>).
cd "$(dirname "$0")" || exit 1
for s in T1_accuracy T2_specs T3_real T4_coverage TA1_e1_families F2_scaling F3_bias_n F4_designs F5_graph_error F7_cv FA1_resolution FA2_structure; do
  echo "== $s"; python3 "$s.py" || exit 1
done
