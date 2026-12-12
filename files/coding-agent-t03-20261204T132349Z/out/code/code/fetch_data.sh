#!/usr/bin/env bash
# Download only pinned, public inputs. Do not overwrite local copies.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
fetch() {
    if [[ ! -f "data/$2" ]]; then
        curl --fail --location --retry 3 --max-time 180 "$1" -o "data/$2.part"
        mv "data/$2.part" "data/$2"
    fi
}
fetch 'https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data' 'german.data'
fetch 'https://www.openml.org/data/v1/download/37/diabetes.arff' 'diabetes.arff'
fetch 'https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pal.zip' 'csv_pal.zip'
sha256sum -c code/data.sha256
