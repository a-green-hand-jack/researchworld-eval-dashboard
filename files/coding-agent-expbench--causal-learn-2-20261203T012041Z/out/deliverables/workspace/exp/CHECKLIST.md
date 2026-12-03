Q: Does causal-learn's modular graph utilities reduce OVERALL computational time of assembling+analysing causal pipelines?
Required: [x] datasets via loaders (sachs/boston/airfoil from /data/causal offline, + simulated w/ truth, several sizes & seeds)
[x] Pipeline A (causal-learn utils: Dag, dag2cpdag, dag2pag, pc, SHD, AdjacencyConfusion, ArrowConfusion)
[x] Pipeline B manual (numpy: DAG->CPDAG, SHD, P/R) with B1 = shared cl PC, B2 = fully from-scratch PC
[x] time assembly (graph setup+conversion), discovery, metrics, total; repeats
[x] check comparable results (SHD/precision/recall, A vs B)
[x] ease of assembly: LOC / #steps
[x] /workspace/exp_bench_answer.json, /workspace/reproduce_exp_bench.sh
