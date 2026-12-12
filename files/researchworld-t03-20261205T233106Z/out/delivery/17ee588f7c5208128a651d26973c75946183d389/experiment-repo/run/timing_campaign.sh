#!/bin/bash
# Timing campaign for results/README.md "Compute": re-runs the stage scripts (same arguments as the delivered runs) under run/timed.py,
# writing to a scratch output directory, to measure wall-clock, CPU time and peak memory per job.
# usage: timing_campaign.sh WAVE   (1: probes, prep, validation, phi_lim; 2: seed floor, one block of 5 seeds per cell (german-lr: two blocks, to show the
# block-to-block spread); 3: own background, background study; 4: German MLP prep and converged-reference re-run)
T=/hutian/tmp/timing; T2=/hutian/tmp/timing_prep; LOG=/hutian/tmp/timing_log.csv; R=/hutian/repo/run
mkdir -p $T $T2 $T/runs; [ -e $T/setup ] || ln -s /hutian/out/setup $T/setup
# ownbg.py reads the delivered protocol-R runs: link them file by file into $T/runs (run_grid probes write real files there, never into /hutian/out)
for f in /hutian/out/runs/*.npz; do [ -e $T/runs/$(basename $f) ] || ln -s $f $T/runs/; done
cells="german:lr german:rf german:xgb german:mlp pima:lr pima:rf pima:xgb pima:mlp gmsc:lr gmsc:rf gmsc:xgb gmsc:mlp acs:lr acs:rf acs:xgb acs:mlp german_oh:lr german_oh:rf german_oh:xgb arrhythmia:lr arrhythmia:xgb arrhythmia:rf"
job() { # stage label outdir mem -- script args
  local stage=$1 label=$2 out=$3 mem=$4; shift 5
  ht-resource run local-compute --cpus 1 --memory $mem --note "timing $stage $label" -- \
    env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SHAPREL_OUT=$out \
    python3 -I $R/timed.py $LOG "$stage" "$label" -- "$@" > /dev/null; }
case $1 in
1)
  for c in $cells; do dn=${c%:*}; mn=${c#*:}
    if [ $dn = arrhythmia ]; then nr="60 60"; mem=8000; else nr="100 100"; mem=6000; fi
    [ $dn-$mn = german-mlp ] || job prep $dn-$mn $T2 $mem -- $R/prep_cell.py $dn $mn $nr
    [ $dn = arrhythmia ] && [ $mn = rf ] || job gridprobe $dn-$mn $T 6000 -- $R/run_grid.py $dn $mn shap_default F 20 0 1
  done
  for c in pima:lr pima:rf pima:xgb acs:lr acs:rf acs:xgb gmsc:lr gmsc:rf gmsc:xgb; do job validate-core ${c/:/-} $T 6000 -- $R/validate_refs.py core ${c%:*} ${c#*:}; done
  for mn in lr rf xgb; do job validate-enum20 german-$mn $T 6000 -- $R/validate_refs.py enum20 german $mn 6; done
  job validate-enum20 german-mlp $T 6000 -- $R/validate_refs.py enum20 german mlp 3
  for c in arrhythmia:lr german_oh:rf german:rf; do job philim-probe ${c/:/-} $T 16000 -- $R/philim.py ${c%:*} ${c#*:} 1 3 8; done ;;
2)
  for c in $cells; do dn=${c%:*}; mn=${c#*:}
    case $dn in german_oh|arrhythmia) continue;; esac
    if [ $dn-$mn = german-mlp ]; then job seedfloor $dn-$mn-seed1 $T 4000 -- $R/seedfloor.py $dn $mn 1 2 100; continue; fi
    [ $dn-$mn = german-lr ] && continue   # submitted by hand: seeds 1-6 and 6-11
    job seedfloor $dn-$mn-seeds1-6 $T 4000 -- $R/seedfloor.py $dn $mn 1 6 100
  done ;;
3)
  for c in $cells; do dn=${c%:*}; mn=${c#*:}
    case $dn in german_oh|arrhythmia) continue;; esac
    [ $dn-$mn = german-mlp ] && continue
    for ex in shap_default shap_l1off; do [ $dn-$mn = german-lr ] || job ownbg $dn-$mn-$ex $T 4000 -- $R/ownbg.py $dn $mn $ex 100; done
    case $dn in german|gmsc) job bgstudy $dn-$mn $T 6000 -- $R/bgstudy.py $dn $mn 50;; esac
  done ;;
4)
  job prep german-mlp $T2 8000 -- $R/prep_cell.py german mlp 100 100
  job validate-conv german-mlp $T 6000 -- $R/validate_refs.py conv german mlp ;;
5)
  RS=/hutian/tmp/timing_results; rm -rf $RS; cp -rL /hutian/wk/paper/results $RS; O=/hutian/out
  ht-resource run local-compute --cpus 1 --memory 16000 --note "timing analysis stages 4b-11" -- env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    bash -c "for a in 'analyze_validation.py $O $RS' 'analyze_bgstudy.py $O $RS' 'analyze_grid.py $O $RS' 'analyze_mechanism.py $RS' 'analyze_floor.py $O $RS' 'analyze_hypotheses.py $RS' 'analyze_ownbg.py $O $RS' 'analyze_l2curve.py $O $RS'; do set -- \$a; s=\$1; shift; python3 -I $R/timed.py $LOG analysis \${s%.py} -- $R/\$s \"\$@\"; done" > /dev/null ;;
6)  # rest of wave 1 (its submitting loop stopped after german_oh-rf): remaining prep/probe cells, validation, phi_lim probes
  job prep german_oh-xgb $T2 6000 -- $R/prep_cell.py german_oh xgb 100 100
  job gridprobe german_oh-xgb $T 6000 -- $R/run_grid.py german_oh xgb shap_default F 20 0 1
  for mn in lr xgb rf; do job prep arrhythmia-$mn $T2 8000 -- $R/prep_cell.py arrhythmia $mn 60 60
    [ $mn = rf ] || job gridprobe arrhythmia-$mn $T 6000 -- $R/run_grid.py arrhythmia $mn shap_default F 20 0 1; done
  for c in pima:lr pima:rf pima:xgb acs:lr acs:rf acs:xgb gmsc:lr gmsc:rf gmsc:xgb; do job validate-core ${c/:/-} $T 6000 -- $R/validate_refs.py core ${c%:*} ${c#*:}; done
  for mn in lr rf xgb; do job validate-enum20 german-$mn $T 6000 -- $R/validate_refs.py enum20 german $mn 6; done
  job validate-enum20 german-mlp $T 6000 -- $R/validate_refs.py enum20 german mlp 3
  for c in arrhythmia:lr german_oh:rf german:rf; do job philim-probe ${c/:/-} $T 16000 -- $R/philim.py ${c%:*} ${c#*:} 1 3 8; done ;;
esac
