#!/bin/bash
# Rebuild every file in results/ from the aggregate/summary directories (AGG=/hutian/data/agg, SUM=/hutian/data/sum, made by scripts/summarize_run.sh).
# usage: bash scripts/build_results.sh [OUT=results]. Specs whose summary directory does not exist are skipped (and listed in results/README.md as not run).
set -e
OUT=${1:-results}; A=${AGG:-/hutian/data/agg}; S=${SUM:-/hutian/data/sum}; G=${GAP:-/hutian/data/gap}; SY=${SYNTH:-/hutian/data/synth2}
PY="python3 -W ignore"; mkdir -p $OUT
EXP=(); COND=(); TAB=(); CL=()
# name | matrix | split | has categories
for row in "helm_family helm_mmlu family 1" "helm_model helm_mmlu random_lomo 1" "block60_family block60 family 1" "block60_temporal block60 temporal 1" \
           "block60_model block60 random_lomo 0" "block60_org block60 org 0" "block40_family block40 family 0" "eng_v2_family eng_v2 family 0"; do
  set -- $row; [ -d $S/$1 ] || { echo "skip $1"; continue; }
  EXP+=(--spec "$2|$3|random20|$A/$1|$S/$1"); COND+=(--spec "split|$3|$2|$S/$1"); TAB+=("$2|$3|$S/$1"); CL+=("$2|$3|$A/$1|$S/$1")
  if [ $4 = 1 ]; then for c in $S/$1__cat:*; do n=${c##*__cat:}; EXP+=(--spec "$2|$3|category:$n|$A/$1|$c"); done; fi
done
# negative controls: column-permuted history and rank-1 + noise history (HELM and block60); run name, matrix, control
for row in "perm_helm_mmlu_family helm_mmlu permuted_columns" "rank1_helm_mmlu_family helm_mmlu rank1_noise" "perm_block60_family block60 permuted_columns" "rank1_block60_family block60 rank1_noise"; do
  set -- $row; [ -d $S/$1 ] || { echo "skip $1"; continue; }
  EXP+=(--spec "$2_$3|family|random20|$A/$1|$S/$1"); COND+=(--spec "control|$3|$2|$S/$1"); done
# overlap / missingness sweeps (history cells masked; mode random|score)
for d in $S/helm_mask_* $S/block60_mask_*; do [ -d $d ] || continue; n=$(basename $d); m=helm_mmlu; case $n in block60*) m=block60;; esac
  lvl=${n#*_mask_}; COND+=(--spec "overlap|$lvl|$m|$d"); done
for d in $S/eng_v2_* $S/block40_*; do [ -d $d ] || continue; n=$(basename $d); m=block40; case $n in eng_v2*) m=eng_v2;; esac
  lv=${n#${m}_}; lv=${lv/family__cat:/category:}; lv=${lv/family/random20_all_columns}; COND+=(--spec "granularity|$lv|$m|$d"); done
for d in $S/block60_family__cat:*; do COND+=(--spec "granularity|category:${d##*cat:}|block60|$d"); done
for d in $S/helm_family__cat:*; do COND+=(--spec "granularity|category:${d##*cat:}|helm_mmlu|$d"); done
COND+=(--spec "overlap|random_0.0|helm_mmlu|$S/helm_family" --spec "overlap|random_0.0|block60|$S/block60_family")
COND+=(--spec "granularity|random20_all_columns|block60|$S/block60_family" --spec "granularity|random20_all_columns|helm_mmlu|$S/helm_family")
$PY -m src.export $OUT "${EXP[@]}"
$PY -m src.export_law_ratio $OUT
$PY -m src.export_synth $SY $OUT
[ -f $OUT/data_profile.json ] || cp results/data_profile.json $OUT/
$PY -m src.export_profile $OUT block60=$A/block60_family helm_mmlu=$A/helm_family
$PY -m src.export_conditions $OUT "${COND[@]}" --synth $OUT
$PY -m src.export_tables $OUT "${TAB[@]}"
$PY -m src.claims $OUT/claims.csv "${CL[@]}"
$PY -m src.export_gap $OUT/gap_attribution.csv $G/*.json
for r in "helm_mmlu_family helm_family helm_mmlu family" "block60_family block60_family block60 family" "block60_temporal block60_temporal block60 temporal"; do set -- $r
  $PY -m src.stopping /hutian/data/runs/$1 $S/$2 $OUT/_stop_$2.csv $3 $4 > /dev/null; done
$PY -c "
import pandas as pd, glob
pd.concat([pd.read_csv(f) for f in sorted(glob.glob('$OUT/_stop_*.csv'))]).to_csv('$OUT/stopping_rule.csv', index=False)"; rm -f $OUT/_stop_*.csv
# post-hoc extra inference arms (knn, reduced IterativeImputer, rank-gaussianised PPCA) on the stored selections; shards in /hutian/data/extra
EX=/hutian/data/extra; mkdir -p $OUT/_ex
for row in "helm_mmlu helm_family" "block60 block60_family"; do set -- $row
  ls $EX/$2.shard*.parquet >/dev/null 2>&1 || continue
  pre=$EX/$2; ls $EX/nscore_$2.shard*.parquet >/dev/null 2>&1 && pre=$pre,$EX/nscore_$2
  ls $EX/logit_$2.shard*.parquet >/dev/null 2>&1 && pre=$pre,$EX/logit_$2
  $PY -m src.extra_summary $1 family $A/$2 $pre $OUT/_ex --B 1000 > /dev/null; done
$PY -c "
import pandas as pd, glob
for pre, out in (('extra_arms_[hb]', 'extra_arms'), ('extra_arms_paired_', 'extra_arms_paired')):
    fs = sorted(f for f in glob.glob('$OUT/_ex/' + pre + '*.csv') if (pre != 'extra_arms_[hb]' or 'paired' not in f))
    if fs: pd.concat([pd.read_csv(f) for f in fs]).to_csv('$OUT/' + out + '.csv', index=False)"; rm -rf $OUT/_ex
# empirical adaptivity (query-by-committee) and cost-aware selection; shards in /hutian/data/extra
mkdir -p $OUT/_ad
for row in "helm_mmlu helm_family" "block60 block60_family"; do set -- $row
  ls $EX/adaptive_$2.shard*.parquet >/dev/null 2>&1 && $PY -m src.adaptive_summary $1 family $A/$2 $EX/adaptive_$2 $OUT/_ad/adaptivity_$2.csv > /dev/null
  ls $EX/costaware_$2.shard*.parquet >/dev/null 2>&1 && $PY -m src.costaware_summary $1 family $EX/costaware_$2 $OUT/_ad/cost_aware_$2.csv > /dev/null; done
$PY -c "
import pandas as pd, glob
for pre in ('adaptivity', 'cost_aware'):
    fs = sorted(glob.glob('$OUT/_ad/' + pre + '_*.csv'))
    if fs: pd.concat([pd.read_csv(f) for f in fs]).to_csv('$OUT/' + pre + '.csv', index=False)"; rm -rf $OUT/_ad
# H6 flags and stability of S (jobs write to /hutian/data/flags and /hutian/data/stab; concatenated here)
FL=/hutian/data/flags; ST=/hutian/data/stab
$PY -c "
import pandas as pd, glob
for pre, out in (('$FL/flags_summary_', 'flags_summary'), ('$FL/flags_columns_', 'flags_columns'), ('$ST/stability_columns_', 'stability_columns')):
    fs = sorted(glob.glob(pre + '*.csv'))
    if fs: pd.concat([pd.read_csv(f) for f in fs]).to_csv('$OUT/' + out + '.csv', index=False)
fs = sorted(f for f in glob.glob('$ST/stability_*.csv') if 'columns' not in f)
if fs: pd.concat([pd.read_csv(f) for f in fs]).to_csv('$OUT/stability.csv', index=False)"
# post hoc (experiment-repo#5): four-term attribution, learning curve, F_cv; fold pickles in /hutian/data/ft (src.fourterm via scripts/run_fourterm.sh) and /hutian/data/ft_fcv
FT=${FT:-/hutian/data/ft}
[ -d $FT ] && $PY -m src.fourterm_summary $FT $OUT --B 1000 --fcv-root ${FTCV:-/hutian/data/ft_fcv} > /dev/null
$PY -m src.export_runinfo $OUT
