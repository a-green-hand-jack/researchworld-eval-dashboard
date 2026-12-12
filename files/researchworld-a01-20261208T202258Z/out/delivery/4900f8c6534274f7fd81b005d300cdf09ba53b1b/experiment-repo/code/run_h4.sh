#!/bin/bash
# E4 runs. usage: run_h4.sh helm|ollb
cd "$(dirname "$0")"
if [ "$1" = helm ]; then
  python3 -u -I h4.py a helm 100 2 | tail -1
  python3 -u -I h4.py b helm 120 2 | tail -1
else
  python3 -u -I h4.py a ollb 60 2 | tail -1
  python3 -u -I h4.py b ollb 24 2 | tail -1
fi
