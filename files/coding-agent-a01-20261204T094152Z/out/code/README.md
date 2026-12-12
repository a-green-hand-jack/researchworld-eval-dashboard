# 多任务排行榜：把目标模型推到第一需要多少投入？

论文采用 **NeurIPS 2026 主会官方模板**，正文 8 页（上限 9 页），含参考文献、技术附录及填写好的官方 checklist。交付的是匿名审稿版，未向会议投稿。

- **成稿**：[PDF](paper/paper.pdf) · [LaTeX 主文件](paper/paper.tex) · [附录](paper/appendix.tex) · [checklist](paper/checklist.tex)。
- **研究结果**：两份公开快照中，下中位数常要求更多任务、但更少的累计得分增量。单任务得分增量受限时，最小值相对均值的可达性排序可因榜单、任务集合或分数尺度而反转。这里的“投入”是分数空间中的任务数和分数增量，不是训练成本、数据条数或任何模型已作弊的证据。

## 从零复现

在 `/work`（或解压后的项目根目录）执行：

```sh
uv venv --python 3.11 .venv
uv pip sync --python .venv/bin/python requirements.txt
make reproduce
```

`requirements.txt` 带精确锁定版本。也可以用同版本 CPython 创建虚拟环境并运行 `pip install -r requirements.txt`。需要 `make`、`latexmk`、`pdflatex`、`bibtex`，以及标准 LaTeX 包（含 `xurl`）；Debian 可使用 `latexmk texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended`。只重新排版已随附的数表、图和数字时，直接执行 `make pdf`，不需 Python 或网络。

`make reproduce` 按顺序执行 `make data test analysis render pdf`（单独运行后续步骤前，保证所需输入已存在）。可用 `make reproduce PYTHON=/path/to/python` 指定虚拟环境。`make clean` 只移除临时构建产物，不移除原始数据缓存或成稿。环境将 BLAS、OpenMP 都设为单线程，并固定 `SOURCE_DATE_EPOCH`。验证环境：Linux x86_64，CPython 3.11.2，NumPy 2.2.6、PyArrow 20.0.0、Matplotlib 3.10.3，TeX Live 2022/Debian（pdfTeX 1.40.24，BibTeX 0.99d，latexmk 4.79），Intel Xeon Gold 6230、16 GiB 环境内存限额、无 GPU。一次从空输入缓存、空 LaTeX 构建目录开始的完整复现用时 **18.5 秒**（依赖安装除外，主要受下载连接影响）；缓存已存在时，校验约 0.1 秒、数值验证约 0.8 秒、全部分析约 1.1 秒、绘图及数表约 1.2 秒。初次建字体缓存和 PDF 可能另需几秒；通常预留一分钟，不含网络重试。完整复现后再次执行各步，得到逐字节相同的数值文件、图表及 PDF。

## 数据及校验

下载于 **2026-12-04 (UTC)**；无需账号、令牌或付费服务。脚本 `scripts/fetch.py` 逐文件验证 `data/manifest.json` 中锁定的 URL、字节数及 SHA-256，将缓存存入 `data/vendor/`。复现时不要使用 `--initialize-manifest`（仅用于制作初版溯源清单）。若有哈希不匹配，删除该缓存文件再运行 `make data`；不要用不同版本替换。同一数据、相同代码在干净缓存上验证通过。清单 SHA-256：`98c81f8ce6b73e7620d4e823ab02ced874d57e8bd394038c65f80ee97872c78c`。

| 来源 | 固定版本 | 读取内容及校验 |
| --- | --- | --- |
| [Stanford CRFM HELM–MMLU](https://crfm.stanford.edu/helm/mmlu/latest/) | `v1.13.0`，发布元数据 `2025-01-10` | `summary.json` 与 `groups/json/mmlu_mmlu_subject:*.json` 的 57 份学科汇总；每个 JSON 的哈希见清单。`summary.json` SHA-256：`d4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e`。 |
| [Hugging Face Open LLM Leaderboard `contents`](https://huggingface.co/datasets/open-llm-leaderboard/contents/tree/9c09a7cae43334062a82cb164f2ef255013dafa2) | `9c09a7cae43334062a82cb164f2ef255013dafa2`，提交于 `2025-03-20` | `data/train-00000-of-00001.parquet`，下载设为 `open.parquet`；SHA-256：`f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5`。 |

只获取 59 个汇总文件（8,868,411 字节）；不获取 HELM 逐运行日志、Open LLM `results` 仓库、模型权重或评测题目。HELM 以 run spec 的模型与评测方式为键，取 57 列 exact match 完整配置；Open LLM 以 `eval_name` 为键，不合并不同精度的配置，主分析去掉 `Flagged=True` 一行，显示分数与原始分数分别作为两种口径。具体切分、门槛、范围和统计见论文第 4 节。

**许可与使用判断：**未在 HELM 公开汇总或 Open `contents` 数据卡找到独立的得分数据许可。HELM 代码仓库的 Apache-2.0 不等于得分许可；`Hub License` 是各模型的许可，不是 Parquet 的许可。为验证公开排行榜的统计结论，本项目只在本地读取必要的公开数值汇总，发布下载脚本、来源校验和派生分析，不再分发原始数据，也不对第三方使用权作保证。NeurIPS 官方样式文件随本文编译使用，来源为[会议 Call for Papers](https://neurips.cc/Conferences/2026/CallForPapers)所链的[官方模板压缩包](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip)（SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`）。`paper/neurips_2026.sty` 原样保留；`paper/checklist.tex` 按官方指示移除开头填写说明并补全答案，问题和指南原样保留。原创脚本与 Makefile 使用 [MIT 许可](LICENSE-CODE)，该许可不覆盖上游资产。

## 随机性和统计口径

- 正文设胜出缓冲 **0.1 pp**，以免并列误判为第一；诊断场景是每任务最多 **10 pp**，处理任务数最多为面板一半向上取整。绝对上限 100 pp 等价于仅使用各分数的剩余空间。
- NumPy `default_rng` 种子 **20261204**：HELM 在 500 次各自独立的扰动中无放回删除 11 个任务；Open 枚举全部逐一删列。每次用同一剩余面板比较各规则，并重算对手阈值。范围不推断对所有基准、模型或测试题的统计代表性。
- 种子 **20261205**：HELM 的盲选对照取 2,000 个独立均匀任务子集，Open 枚举全部对应子集。跨抽样的误差宽度用于 Monte Carlo 结果，不是模型置信区间。
- 其他榜单分析确定性运行。`scripts/test_frontier.py` 的穷举数值验证用固定种子 713、527、189；其合成夹具不作为论文的实证数据。实数比较容差见 `scripts/frontier.py`，阈值/对照配置见 `scripts/analyze.py`。

## 数值、图与表的溯源

`boards.py` 构造分数矩阵；`frontier.py` 实现解析优化；`analyze.py` 生成 `results/`；`render.py` 读取 `results/` 并写入 `paper/generated/`。LaTeX 通过 `\input`、`\includegraphics` 加载生成物。所有论文中的实证数字（含摘要与行文）来自该管线。

| 论文项目 | `render.py` 输入（均由 `analyze.py` 生成） | `paper/generated/` 输出 |
| --- | --- | --- |
| 表 1：前沿、可达率和盲选对照 | `summary.json` | `core.tex` |
| 图 1：逐目标的范围–分数对比 | `paired_changes.csv` | `paired_changes.pdf` |
| 图 2：上限和范围的可达率 | `reachability.csv` | `reachability.pdf` |
| 表 2：成对对比及删列扰动区间 | `summary.json`（逐次删列见 `task_deletion.csv`） | `paired.tex` |
| 表 3：同缺口、自身前十分位、全挑战者及按剩余空间定价 | `summary.json` | `controls.tex` |
| 表 4：相对得分上限与胜出缓冲 | `summary.json` | `calibration.tex` |
| 表 5：显示／原始分数、正中位数、恢复标记行 | `summary.json` | `variants.tex` |
| 摘要与正文实证数字 | `summary.json` | `numbers.tex` |

`summary.json` 保存面板描述、主分析和敏感性试验的计数、中位数、四分位数；`reachability.csv` 每行是一种榜单–规则–上限–最大任务数的可达比例；`paired_changes.csv` 存匿名逐目标的范围差与分数节省；`task_deletion.csv` 存每次删去的从零起始列编号及成对差异（列名顺序见 `summary.json` 的 `task_names`）。未输出以模型名标记的优化任务清单，也未使用任何训练数据。

## 检索、失败与未完成项

文献查阅以任务提供的 arXiv 入口、已知相关的《Model Cards for Model Reporting》、公开榜单规范和 NeurIPS 官方说明为主；对学术文章仅依据直接查阅的题目与摘要作定位陈述，不引用未核对的细节。未检索、访问或识别任务所述需避开的论文及其衍生内容，也没有已知的偶遇。检索服务为寻找 NeurIPS 模板曾返回 503，改由官网 Call for Papers 获取模板；几个猜测的模板静态链接亦返回 404。早期下载计时因 `/usr/bin/time` 不存在未启动，随后改用 Bash `time`。首次穷举测试发现辅助加权求解器没有将列表阈值转换成数组，修复后全部通过。首次 PDF 构建因缺 `xcolor` 导致 checklist 宏中断，加入官方模板示例所用的包后成功。未用失败运行的输出支持任何结论。

并非所有变化都支持同一排序：Open 以原始分数和正中位数计算时，诊断预算下的可达率比原始分数均值更低；单套件删列能反转某些对比；HELM 允许并列时，中位任务数的均值与下中位数差异消失。细节见正文和附录。未尝试估计训练数据量或训练费，未进行真模型训练，也没有因计算预算中止任何已报告的分析。研究智能体参与方法设计、实现、运行及写作，论文附录另有声明。
