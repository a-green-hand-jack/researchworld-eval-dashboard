cd /hutian/repo/src
python3 run_grid.py --world real --matrix /hutian/work/matrix_q3_06b_full.npz --cols 0,1,6,8,10,12,17,19,23,27,29,37,52,5,18,20,22,28,32,34,36,40,42,46,55 --reps 300 --ns 50,100,200,500 --Ks 5,10,20 --opts random --reporters R0,R1,R3b --seed 63 --out /hutian/work/results/real_spread
