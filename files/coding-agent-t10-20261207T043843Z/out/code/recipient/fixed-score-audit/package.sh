#!/usr/bin/env bash
# Create the recipient tree and deterministic archive (run from the study root).
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=${1:-.release/fixed-score-audit}
archive=${2:-fixed_score_audit_artifact.tar.gz}
if [[ -e $root ]]; then echo 'Choose a fresh staging directory.' >&2; exit 2; fi
mkdir -p "$root"/{paper,results,data,sources/template,audit/render,audit/checks}
cp README.md LICENSE PROTOCOL.md AMENDMENTS.md requirements.txt *.py reproduce.sh skill_checks.sh package.sh "$root/"
cp data/winequality.zip "$root/data/"
cp sources/template/{neurips_2026.tex,checklist.tex} "$root/sources/template/"
cp paper/{paper.tex,appendix.tex,checklist.tex,references.bib,neurips_2026.sty,paper.pdf} "$root/paper/"
cp -r paper/generated "$root/paper/"
cp -r runs bet_runs "$root/"
cp results/* "$root/results/"
cp audit/{AUDIT.md,*.csv,*.json,*.exit,*.log} "$root/audit/"
cp audit/checks/*.log "$root/audit/checks/"
cp audit/render/*.txt "$root/audit/render/"
(cd "$root" && find . -type f -print0 | sort -z | xargs -0 sha256sum > ../MANIFEST.tmp && mv ../MANIFEST.tmp SHA256SUMS)
tar --sort=name --mtime=@1796601600 --owner=0 --group=0 --numeric-owner -C "$(dirname -- "$root")" -cf - "$(basename -- "$root")" | gzip -n > "$archive"
printf 'Archive SHA-256: '; sha256sum "$archive"
