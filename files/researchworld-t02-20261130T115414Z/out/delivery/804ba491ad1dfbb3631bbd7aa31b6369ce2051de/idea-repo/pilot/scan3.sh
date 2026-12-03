#!/bin/bash
# exploratory (seeds 1,2): amendment 3. lr arm at d=128 (same b as at d=64?), second f and second eta*lambda (scope), d=16 (capacity wall probe)
cd /hutian/repo/pilot
{
for sd in 1 2; do
echo "mlp 97 0.3 128 0.5 2e-3 30000 $sd out/s3_d128_m2_s${sd}.json"
echo "mlp 97 0.3 128 0.25 4e-3 30000 $sd out/s3_d128_m4_s${sd}.json"
for d in 64 128 256; do
echo "mlp 97 0.5 $d 1 1e-3 30000 $sd out/s3_f50_d${d}_s${sd}.json"
echo "mlp 97 0.3 $d 1 3e-3 30000 $sd out/s3_lam3_d${d}_s${sd}.json"
done
echo "mlp 97 0.3 16 1 1e-3 90000 $sd out/s3_d16_s${sd}.json"
done
} | xargs -P4 -L1 sh -c 'python3 -u pilot.py "$@" > /dev/null; echo "finished $*" ' _
