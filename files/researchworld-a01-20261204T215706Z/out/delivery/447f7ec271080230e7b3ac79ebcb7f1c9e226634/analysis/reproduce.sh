#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
cache="${1:-cache}"
out="${2:-reproduced}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 ARROW_NUM_THREADS=1
python3 -VV
python3 -c 'import numpy, scipy, pyarrow; print(numpy.__version__, scipy.__version__, pyarrow.__version__)'
mkdir -p "$out"
for board in helm open; do
  python3 -m audit.run --cache "$cache" --board "$board" --out "$out/$board-primary"
  python3 -m audit.run --cache "$cache" --board "$board" --phase sensitivity --out "$out/$board-sensitivity"
done
python3 -m audit.run --cache "$cache" --phase targeting --out "$out/targeting"
python3 -m audit.incumbent --cache "$cache" --out "$out/fixed-rival"
python3 -m audit.validate --cache "$cache" --root "$out"
python3 -m audit.metrics --root "$out"
python3 -m audit.scope --cache "$cache" --root "$out"
