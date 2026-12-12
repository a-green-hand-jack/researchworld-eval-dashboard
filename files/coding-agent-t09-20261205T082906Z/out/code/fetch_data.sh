#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p data
name=socfb-Stanford3.zip
hash=b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d
if [[ ! -f "data/$name" ]]; then
    tmp=$(mktemp data/.download.XXXXXX)
    trap 'rm -f "$tmp"' EXIT
    curl --fail --location --silent --show-error --retry 2 --max-time 120 "https://nrvis.com/download/data/socfb/$name" -o "$tmp"
    printf '%s  %s\n' "$hash" "$tmp" | sha256sum --check --strict
    mv "$tmp" "data/$name"
fi
printf '%s  %s\n' "$hash" "data/$name" | sha256sum --check --strict
