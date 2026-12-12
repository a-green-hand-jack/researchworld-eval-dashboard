# C7: budget split. Total budget n fixed; share f of the questions held out for the report set (R1), the rest searched.
# The default f = 0.3 is the main run (seed 1 / 11). R3b uses all n questions for the search and needs no hold-out.
cd /hutian/repo/src
W=${1:-synth}
for f in 0.1 0.2 0.5; do
if [ "$W" = synth ]; then
python3 run_grid.py --world synth --params "$(cat /hutian/work/cal_params.json)" --reps 300 --ns 100,200,500 --Ks 10,50 --opts random --reporters R0,R1,R3b --m_frac $f --seed 8${f/./} --out /hutian/work/results/synth_split_f$f
else
python3 run_grid.py --world real --matrix /hutian/work/matrix_q3_06b_main.npz --menu_cols 0:60 --reps 300 --ns 100,200,500 --Ks 10,50 --opts random --reporters R0,R1,R3b --m_frac $f --seed 9${f/./} --out /hutian/work/results/real_split_f$f
fi
done
