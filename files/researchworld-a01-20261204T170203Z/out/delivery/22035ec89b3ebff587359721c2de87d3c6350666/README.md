# How Much Score Improvement Buys First Place?

A score-space audit of strategic improvement on two public multitask leaderboards. It separates the gain required to beat the strongest unchanged rival from the amount and concentration of task-score improvement needed to make that gain. Nothing here estimates training cost or detects contamination.

**中文摘要。** 我们把“投入”定义为在单任务提分上限内、以正分差升至第一所需的最小平均提分，并另外计算最少需改善多少项任务。在 HELM MMLU 与 Open LLM Leaderboard 的公开快照上，中位数常使最少提分降低，却不保证每个模型更容易冲到第一；在 Open LLM 上改用原始分数后，中位数相对均值的可达性比较还会反转。这些结论取决于计分尺度、得分剖面、对手与提分上限，不能换算为训练数据量、GPU 小时或实际训练成功率。

- **Paper:** [`paper/paper.pdf`](paper/paper.pdf) in the release (system-built); LaTeX entry point [`paper/main.tex`](paper/main.tex), including technical appendix and official NeurIPS 2026 checklist.
- **Reproduction:** [`reproduction/PROTOCOL.md`](reproduction/PROTOCOL.md), [`reproduction/SCHEMA.md`](reproduction/SCHEMA.md), and [`reproduction/RUNS.md`](reproduction/RUNS.md).
- **Data:** [`data/sources.json`](data/sources.json) pins both leaderboard snapshots by version, URL and SHA-256. Complete derived case results are in [`results/`](results/), with bulk tables in Git LFS.

From the repository root, using CPython 3.11:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1
python -m audit.sources
python -m unittest -v audit.test_solvers
python -m audit.run
python -m audit.verify
python -m audit.render
```

Download is public and needs no account; the computation needs only a CPU. In the tested environment the audit takes under a minute after dependencies and data are in place. No training, test items, model weights or evaluation credentials are needed.
