#!/bin/bash
# Sensitivity runs at the headline setting (cap B, raw points, k=m): margin eps and contender-set size K.
cd "$(dirname "$0")"
for b in ollb helm; do
  for e in 0 0.5 1.0; do EPS=$e LITE=1 python3 -u -I run_main.py $b dedup 20 2 | tail -1; done
  for K in 10 50; do LITE=1 python3 -u -I run_main.py $b dedup $K 2 | tail -1; done
done
