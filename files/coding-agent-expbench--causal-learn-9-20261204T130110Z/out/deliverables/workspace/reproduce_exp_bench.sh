#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

# Use this checkout's causal-learn code, not a PyPI copy. Only install its
# GES-path dependencies if the supplied environment needs them.
python_bin="${PYTHON:-python3}"
requirements=(numpy==1.26.4 scipy==1.11.4 pandas==2.1.4 networkx==3.2.1 pydot==2.0.0)
has_dependencies() {
    "$1" - "${requirements[@]}" <<'PY'
import sys
from importlib.metadata import PackageNotFoundError, version

try:
    for spec in sys.argv[1:]:
        name, required = spec.split('==')
        if version(name) != required:
            sys.exit(1)
except PackageNotFoundError:
    sys.exit(1)
PY
}
if ! has_dependencies "$python_bin"; then
    venv="$PWD/.exp_bench_venv"
    if [[ ! -x "$venv/bin/python" ]]; then
        "$python_bin" -m venv "$venv"
    fi
    python_bin="$venv/bin/python"
    if ! has_dependencies "$python_bin"; then
        "$python_bin" -m pip install --no-cache-dir "${requirements[@]}"
    fi
fi

export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
"$python_bin" ges_bic_experiment.py
