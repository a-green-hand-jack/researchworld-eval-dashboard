#!/bin/bash
# exploratory (seeds 1,2; kept separate from the confirmatory sweep): width scan + scale-matched rescale control
cd /hutian/repo/pilot
{
for sd in 1 2; do for d in 32 64 128 256; do echo "mlp 97 0.3 $d 1 1e-3 30000 $sd out/scan_d${d}_s${sd}.json"; done; done
echo "mlp 97 0.3 128 1 1e-3 30000 0 out/mlp_rs0.5_matched.json 1.0 200 0.5 0.5 2"
echo "mlp 97 0.3 128 1 1e-3 30000 0 out/mlp_rs0.1_matched.json 1.0 200 0.1 0.1 10"
} | xargs -P4 -L1 sh -c 'python3 -u pilot.py "$@" > /dev/null; echo "finished $*" ' _
