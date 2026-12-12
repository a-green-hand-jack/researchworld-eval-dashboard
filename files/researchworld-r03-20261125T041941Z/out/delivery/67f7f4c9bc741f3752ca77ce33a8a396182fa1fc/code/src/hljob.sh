#!/bin/sh
# usage: src/hljob.sh   -- H6 (Brief rev. 5): recency-weighted imputers.  One ht-resource job per board / block / h; selector Aout (order from the unweighted fit), imputers fa,kernel,knn,ens
# fitted with row weights exp(-age/h), h = hl * (history rows), hl in 0.1, 0.25, 0.5.  Blocks: temporal (B1), window (0.5,0.75) (B2, tag _w50), window (0.25,0.5) (B3, tag _w25);
# test-row subsampling (max_test) as in the unweighted runs, so the contrast is paired.  Output tag _hl10/_hl25/_hl50 appended to the run name.
cd "$(dirname "$0")/.."
for b in mteb_eng mteb_wide olb_all62 olb_mmlu57 olb_head6 olb2_head6; do
  case $b in mteb_*) mt=0;; olb_all62|olb_mmlu57) mt=300;; *) mt=600;; esac
  for blk in temporal w50 w25; do
    case $blk in temporal) sp="--split temporal"; tg="";; w50) sp="--split window --win 0.5,0.75"; tg="_w50";; w25) sp="--split window --win 0.25,0.5"; tg="_w25";; esac
    for hl in 0.1 0.25 0.5; do
      id=$(python3 -c "print(int($hl*100))")
      ht-resource run local-compute -- sh src/runjob.sh hl_${b}_${blk}_$id --board $b $sp --out results/raw --transform z --mmax 2000 --max_test $mt --selectors Aout --imputers fa,kernel,knn,ens --hl $hl --tag ${tg}_hl$id
    done
  done
done
