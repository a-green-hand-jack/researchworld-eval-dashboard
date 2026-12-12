#!/bin/sh
# usage: scripts/collect_raw.sh OUTROOT  -> copies the per-experiment raw outputs (OUTROOT/{e1b,e2,e2a,e3,e4,e6,e7,e8,e8m,e8d}; e8m = coverage-matched widths of the quantile rows, e8d = label-only plug-in of the quantile gain/*.csv) into results/raw/
# (E8 quantile runs at R=4000 are OUTROOT/e8q and replace any same-named file from OUTROOT/e8; unfinished *.partial.csv files are skipped; the E1b rerun with the constant-control-variate fix and the three OLS steps is OUTROOT/e1b3 (else e1b2) and replaces e1b; set SKIP="name1.csv name2.csv" to leave out files of runs that are still computing)
set -e
for e in e1b e2 e2a e3 e4 e6 e7 e8 e8m e8d; do
  src=$e; if [ "$e" = e1b ]; then for d in e1b3 e1b2; do [ -d "$1/$d" ] && { src=$d; break; }; done; fi
  [ -d "$1/$src" ] || continue
  mkdir -p results/raw/$e
  for f in "$1/$src"/*.csv; do
    [ -e "$f" ] || continue
    case "$f" in *.partial.csv) continue;; esac
    case " $SKIP " in *" $(basename $f) "*) continue;; esac
    cp "$f" results/raw/$e/
  done
done
if [ -d "$1/e8n" ]; then       # E8 OLS n=3000 cells (census_income, N/n=1 and 3; e8_*.csv join the E8 files) and their population ceilings
  mkdir -p results/raw/e8 results/raw/e8n
  for f in "$1"/e8n/*.csv; do
    [ -e "$f" ] || continue
    case "$f" in *.partial.csv) continue;; esac
    case "$(basename $f)" in e8_*) cp "$f" results/raw/e8/;; *) cp "$f" results/raw/e8n/;; esac
  done
fi
if [ -d "$1/e8q" ]; then
  mkdir -p results/raw/e8
  for f in "$1"/e8q/*.csv; do
    [ -e "$f" ] || continue
    case "$f" in *.partial.csv) continue;; esac
    cp "$f" results/raw/e8/
  done
fi
