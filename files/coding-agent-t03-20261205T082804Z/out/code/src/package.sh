#!/usr/bin/env bash
# Build the reader-facing archive from explicit paths only. Run from repository root.
set -euo pipefail
archive="${1:-shap-reliability-artifact.tar.gz}"
base="$(mktemp -d)"
trap 'rm -rf "$base"' EXIT
stage="$base/shap-reliability"
mkdir -p "$stage/paper" "$stage/results" "$stage/src" "$stage/provenance"
cp README.md Makefile requirements.txt "$stage/"
cp src/*.py src/package.sh "$stage/src/"
cp paper/*.tex paper/*.bib paper/icml2026.sty paper/icml2026.bst paper/fancyhdr.sty paper/paper.pdf "$stage/paper/"
cp -r paper/generated "$stage/paper/"
cp -r results/{confirm,summary,pilot_v2} "$stage/results/"
cp provenance/{protocol.md,notes.md,confirm.log,pilot_schema_failed.log,pilot_v2.log,test_pipeline.log,reduction.log,build.log,independent.log,replay_pima.log,download_replay.log,release_check.log} "$stage/provenance/"
(cd "$stage"; find . -type f -print0 | sort -z | xargs -0 sha256sum > ../manifest; mv ../manifest MANIFEST.sha256)
tar -C "$base" -czf "$archive" shap-reliability
printf '%s\n' "$archive"
