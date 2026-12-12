#!/bin/bash
p="$1"; u="$2"
out="results_files/$p"
[ -s "$out" ] && exit 0
mkdir -p "$(dirname "$out")"
curl -sS -L -m 120 --retry 3 -o "$out" "$u" || echo "FAIL $p"
