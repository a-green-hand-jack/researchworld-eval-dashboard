#!/bin/bash
# wrapper used for every job: sets library path for libgomp and runs a cell. usage: ./run.sh <run_cell args>
# cells listed in scripts/skip.txt ("dataset model mseed" per line) are not run: they were cut when the CPU budget was exceeded (see README)
cd "$(dirname "$0")"
ds=; mo=; ms=; a=("$@")
for ((i=0;i<${#a[@]};i++)); do case "${a[$i]}" in --dataset) ds=${a[$((i+1))]};; --model) mo=${a[$((i+1))]};; --mseed) ms=${a[$((i+1))]};; esac; done
if [ -f scripts/skip.txt ] && grep -qxF "$ds $mo $ms" scripts/skip.txt; then echo "[skip] $ds $mo $ms (cut, see scripts/skip.txt)"; exit 0; fi
exec python -W ignore src/run_cell.py "$@"
