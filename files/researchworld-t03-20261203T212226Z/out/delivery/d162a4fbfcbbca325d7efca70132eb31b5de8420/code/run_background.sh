#!/bin/bash
for m in lr rf xgb mlp; do python -u stage_background.py $1 $m | tail -1; done
