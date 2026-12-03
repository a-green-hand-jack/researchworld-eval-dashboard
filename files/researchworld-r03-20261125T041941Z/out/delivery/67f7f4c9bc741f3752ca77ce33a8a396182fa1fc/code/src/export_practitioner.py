"""Popular-subset ('practitioner') order of every board (experiment-repo#13, finding 2) -> results/tables/practitioner_order.csv.
The subset at budget k is the first k tasks of the order (src/boards.py, `practitioner=`); the order is a fixed list per board, not fitted to any score, and is the same
for every split and fold.  Also checks that the selection masks recorded by the LOFO headline run of each board are exactly the first k tasks of this order.
python3 src/export_practitioner.py"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import boards as b

BOARDS = {"mteb_eng": lambda: b.mteb_board("eng"), "mteb_wide": lambda: b.mteb_board("wide"), "olb_mmlu57": lambda: b.olb_board("mmlu57"), "olb_all62": lambda: b.olb_board("all62"),
          "olb_head6": lambda: b.olb_board("head6"), "olb2_head6": b.olb2_board, "olb2_sub": b.olb2_sub_board, "helm_lite": b.helm_board,
          "bcb_complete": lambda: b.bcb_board("complete"), "bcb_instruct": lambda: b.bcb_board("instruct")}
RULE = {"mteb_eng": "tasks of MTEB(eng, v1) first, then the rest, each by decreasing number of models that report the task",
        "mteb_wide": "tasks of MTEB(eng, v1) first, then the rest, each by decreasing number of models that report the task (the v1 tasks are a subset of the 163 columns)",
        "olb_mmlu57": "round robin over the four MMLU categories (STEM, humanities, social sciences, other), subjects alphabetical within a category",
        "olb_all62": "the five other headline benchmarks (arc, hellaswag, truthfulqa, winogrande, gsm8k), then the 57 MMLU subjects alphabetically",
        "olb_head6": "hand list: mmlu, arc, hellaswag, truthfulqa, winogrande, gsm8k",
        "olb2_head6": "hand list: MMLU-PRO, IFEval, BBH, GPQA, MATH5, MUSR",
        "olb2_sub": "hand list: the six headline benchmarks, one subtask each (mmlu_pro, ifeval, bbh logical deduction 5, math algebra hard, gpqa main, musr murder mysteries)",
        "helm_lite": "hand list of eight: gsm, five MMLU subjects (abstract algebra, college chemistry, computer security, econometrics, us foreign policy), openbookqa, med_qa",
        "bcb_complete": "the six largest task groups by number of tasks", "bcb_instruct": "the six largest task groups by number of tasks"}
rows = []
for nm, f in BOARDS.items():
    B = f()
    for r, j in enumerate(B.practitioner, 1):
        rows.append(dict(board=nm, rank=r, task=B.tasks[j], rule=RULE[nm]))
    z = np.load(f"results/raw/{nm}__lofo__z.preds.npz", allow_pickle=True)
    for k in sorted({int(x.split("|")[2]) for x in z.files if x.startswith("practitioner|S|")}):
        S = z[f"practitioner|S|{k}"]; want = np.zeros(S.shape[1], bool); want[B.practitioner[:k]] = True
        assert (S == want).all(), (nm, k)
pd.DataFrame(rows).to_csv("results/tables/practitioner_order.csv", index=False)
print(pd.DataFrame(rows).groupby("board").size())
