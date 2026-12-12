# Whole-task benchmark probes — reproduction package

**论文**：[paper.pdf](paper.pdf)；主 LaTeX 源文件：[paper/paper.tex](paper/paper.tex)。采用 NeurIPS 2026 主会官方匿名模板和填写后的官方 checklist；这是研究交付件，未向会议投稿。本文仅使用公开榜单分数，不重新运行嵌入模型或生成模型。

## 快速复核

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make PYTHON=.venv/bin/python replay     # 由已交付聚合证据再生所有图表、数值宏和 PDF
.venv/bin/python scripts/independent.py # 从逐目标预测独立重算主要效应，无需网络或科学库
sha256sum -c MANIFEST.sha256           # 归档原件完整性；应在重新生成输出之前运行
```

从本目录（不是 `paper/`）运行。需要 GNU Make、`curl`、`sha256sum`、`latexmk`、`pdflatex`、BibTeX 和常规 LaTeX 宏包（如 Debian `texlive-latex-base`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended`）。实测 Python 3.11.2、pdfTeX 3.141592653-2.6-1.40.24（TeX Live 2022 Debian）、Latexmk 4.79，科学库和传递依赖锁在 `requirements.txt`。`Makefile` 将 BLAS/OMP 设为单线程。

## 从原始公开快照复现

```sh
make PYTHON=.venv/bin/python reproduce
# 分阶段：make PYTHON=.venv/bin/python prepare experiment evidence verify replay
```

| 输入 | 固定版本、许可和来源 |
| --- | --- |
| MTEB results | [GitHub `embeddings-benchmark/results`](https://github.com/embeddings-benchmark/results)，提交 `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`，仓库 CC0-1.0（库元数据）。流式处理 tar.gz 不解包历史。仅研究标准化榜单记录的英文嵌入任务，不是生成式任务。 |
| Open LLM Leaderboard | [HF `open-llm-leaderboard/contents`](https://huggingface.co/datasets/open-llm-leaderboard/contents)，提交 `9c09a7cae43334062a82cb164f2ef255013dafa2`。数据卡未声明数据集许可证；模型许可证列并非榜单许可证。不使用榜单的归一化分数。 |
| HELM Lite | [v1.13.0](https://crfm.stanford.edu/helm/lite/v1.13.0/) 的 `groups/core_scenarios.json`，锁定内容哈希；HELM 评测代码 Apache-2.0，不表示所有场景原始数据均适用该许可。此处只使用汇总分数。 |

`scripts/fetch.sh` 给出可直接调用、无账号的固定 URL，`data/SHA256SUMS` 校验三个上游文件。ZIP 不含上游快照；现有结果为本研究计算的产物，MTEB 主结果含可追踪的 CC0 已观察目标值。`scripts/prepare.py` 重建规范化矩阵和聚类标识；详尽规则见论文附录。官方 [NeurIPS 2026 CFP](https://neurips.cc/Conferences/2026/CallForPapers) 给出[模板 ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip)，官方源副本在 `sources/neurips/`，样式未修改。正文上限九页，参考文献、附录和 checklist 不计入。新写研究代码与第三方文件不混同授权，见 `LICENSE`。

主实验实际约四个单线程 CPU 分钟（Xeon Gold 6230，约 350 MiB 峰值，见 `runs/metadata.json` 和论文附录）；端到端预计约 7–12 分钟（含下载及解析，依网络、CPU 和环境安装而变）。380 MiB 左右的主要下载可复用。新环境完整复现保守预留 2 GB 存储，小于任务限制。PDF 显示复核无需下载数据。计时字段取决于环境，完全重跑时允许这些字段和 PDF 内对应计时文本不同；审计使用固定 ID、数值误差 $10^{-8}$ 分及无随机元数据的派生图表检查一致性。

随机性以 `20261207` 为主种子（预算嵌套排列、任务块、稀疏化和分组散列，子命名空间见 `scripts/run.py`、`scripts/complement.py`）。4000 次成组重加权使用 `19427`，已知答案的合成验证使用 `84571`。没有将任务重复、均匀 panel draws 或重叠训练 folds 当作独立样本。运行间保证配对，推断目标为已发布分数条件下的模型面板，不是对未发布分数或未来模型组的外推。

主运行按 20 个板块×fold 原子分片；每个分片含元数据、文件哈希、实际序列、成员和损失。可重跑单分片或完整运行：

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/run.py shard --dataset mteb --regime thin --fold 0
.venv/bin/python scripts/run.py reduce
```

两者均需要先执行 `scripts/run.py plan`；`reduce` 需要完整已验证分片。如果一个分片损坏，先将其整个目录移到其他位置保存证据，再用同一 fingerprint 重跑。完整重跑会产生 `runs/shards/`（ZIP 中保留的是合并数据及 fold 元数据，不重复打包中间分片）。显式失败退出，不把缺失项补成零。`audit/protocol.md` 是主要锁定设计，`audit/complement.md` 是在主任务运行时、读取主评估结果前锁定的完成 scorecard 辅助设计。`audit/run-notes.md` 记录故障、修订、文献范围及复核边界。

## 使用自己的矩阵

`scripts/predict.py` 接受宽表 CSV：第一列是唯一模型 ID；之后每列是一个唯一任务，分数在 [0,1]，缺失用空格子，每列至少有两个已知分数。矩阵只放历史模型，不包含要预测的模型。先选任务，再实测后用同一参数提交 JSON。`--targets` 可预先锁定要推断的任务（不允许作为探针）；`--allow` 指定可运行集合。不指定时，以整张 scorecard 的剩余风险为目标。`--shrinkage` 应从独立历史验证组校准，默认值仅为运行示例。

```sh
.venv/bin/python scripts/predict.py example.csv --budget 2
# 在上一条命令返回的任务上测量，再将实测值作为 JSON 映射传给 --observations。
```

预测是条件点估计，不是实测值或校准不确定性。达到预算阈值不保证任何单个模型；有重大影响的指标应实测并清楚标注推断值。

## 证据、展品和复核

| 展品 | 聚合记录 | 生成脚本 |
| --- | --- | --- |
| Fig. 1 误差–预算曲线 | `results/curve.csv` | `scripts/render.py` (`curve`) |
| Fig. 2 成对选测效应与历史稀疏化 | `results/paired.csv`; `results/stress.csv` | `scripts/render.py` (`contrast`) |
| Fig. 3 方差目标核对 | `results/curve.csv`（未经裁剪的 RMSE 与拟合的均方根风险） | `scripts/render.py` (`calibrate`) |
| Table 1 数据/样本覆盖 | `data/parse.json`, `runs/design_support.csv`, `results/fit_summary.csv`, `results/curve.csv` | `scripts/render.py` (`tables`) |
| Table 2 对照/消融 | `results/curve.csv` | 同上 |
| Table 3 预算与尾部 | `results/thresholds.csv`, `results/curve.csv` | 同上 |
| Table 4 全表剩余任务 | `results/complement.csv`，由 `scripts/complement.py` 汇总 | 同上 |
| Table 5 小面板枚举 | `runs/exact.csv`, `results/exact.csv` | 同上 |
| Table 6 成对点差 | `results/paired.csv` | 同上 |

`runs/expected.json` 是预期运行清单；`runs/terminal.csv` 是实到清单；`runs/membership.csv` 与 `runs/access.csv` 分别记录计划角色及实际阶段访问。`runs/loss.csv.gz` 逐模型、轮换、预算和方法记录损失，`runs/atomic.csv.gz` 在主要比较记录逐任务真值与预测（多次均匀抽样分开），`runs/complement.csv.gz` 保存运营式补集检验。`audit/independent.json` 用另一实现从原子记录复核效应及分母。`scripts/run_audits.sh` 调用研究 harness 的审计脚本（需该脚本组，本 ZIP 中不复制；相关结果在 `audit/checks/`），并保留每一检查的真实退出码。`audit/review.json` 的 limited 结论仅批准有证据的历史重放用途，并明确前瞻与许可的缺口；不宣称独立人工审核。
