cd /hutian/repo/src
for tb in 0.03 0.12 0.24 0.48; do
python3 run_grid.py --world synth --params '{"mu": -1.1238699913372103, "sa": 1.8575540433207012, "sg": 0.47183378691508815, "tb": '$tb', "sf": 0.5777111618302667, "rho": 0.0, "M": 60, "grp_from_menu": 1}' --reps 300 --ns 50,100,200,500 --Ks 5,10,25,50 --opts random --reporters R0,R1,R3b --seed 62 --out /hutian/work/results/synth_tau_tb$tb
done
