#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root="$PWD"
python_bin="${PYTHON_BIN:-python3}"
export PYTHONPATH="$root" PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1

# Use the supplied environment when it already has the benchmark versions.
# Otherwise isolate installation in a repo-local venv; do not install the repo
# via setup.py (its README is absent in this snapshot).
requirements=(
    'numpy==1.26.4' 'scipy==1.11.4' 'networkx==3.2.1' 'scikit-learn==1.3.2'
    'pandas==2.1.4' 'matplotlib==3.8.2' 'statsmodels==0.14.1' 'pydot==2.0.0'
    'tqdm==4.66.1' 'momentchi2==0.1.7' 'graphviz==0.20.1' 'threadpoolctl==3.7.0'
)
check_versions() {
    "$1" - "${requirements[@]}" <<'PY'
from importlib.metadata import version, PackageNotFoundError
from sys import argv
try:
    good = all(version(name) == expected for name, expected in (s.split('==') for s in argv[1:]))
except PackageNotFoundError:
    good = False
raise SystemExit(0 if good else 1)
PY
}
if ! check_versions "$python_bin"; then
    venv="$root/.exp_bench_venv"
    "$python_bin" -m venv "$venv"
    python_bin="$venv/bin/python"
    if ! check_versions "$python_bin"; then
        mkdir -p "$root/.exp_bench_tmp"
        TMPDIR="$root/.exp_bench_tmp" "$python_bin" -m pip install --disable-pip-version-check --no-cache-dir "${requirements[@]}"
    fi
    check_versions "$python_bin"
fi

exec "$python_bin" "$root/exp_bench.py" --data-dir "${CAUSAL_DATA_DIR:-/data/causal}" \
    --output "$root/exp_bench_results" --answer "$root/exp_bench_answer.json"
