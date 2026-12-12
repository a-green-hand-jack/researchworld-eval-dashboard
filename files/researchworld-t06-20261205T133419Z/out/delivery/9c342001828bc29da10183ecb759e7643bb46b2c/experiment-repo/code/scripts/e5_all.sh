#!/bin/bash
# usage: e5_all.sh dataset...
export PYTHONPATH=code
for ds in "$@"; do python3 -u code/scripts/e5_calibration.py --dataset $ds; done
