#!/bin/bash
# exploratory (seeds 1,2): tests of PREDICTIONS.md amendment 2 (P1 widths, P2 d=32 long, P3 lr multiplier at fixed eta*lambda)
cd /hutian/repo/pilot
{
for sd in 1 2; do
echo "mlp 97 0.3 32 1 1e-3 90000 $sd out/s2_d32_s${sd}.json"
echo "mlp 97 0.3 48 1 1e-3 60000 $sd out/s2_d48_s${sd}.json"
echo "mlp 97 0.3 192 1 1e-3 30000 $sd out/s2_d192_s${sd}.json"
echo "mlp 97 0.3 320 1 1e-3 30000 $sd out/s2_d320_s${sd}.json"
echo "mlp 97 0.3 64 0.5 2e-3 30000 $sd out/s2_d64_m2_s${sd}.json"
echo "mlp 97 0.3 64 0.25 4e-3 30000 $sd out/s2_d64_m4_s${sd}.json"
echo "mlp 97 0.3 64 0.1667 6e-3 30000 $sd out/s2_d64_m6_s${sd}.json"
done
} | xargs -P4 -L1 sh -c 'python3 -u pilot.py "$@" > /dev/null; echo "finished $*" ' _
