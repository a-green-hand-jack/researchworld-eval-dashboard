# 整项基准子集能否预测新模型的其余得分？

- 论文：[PDF](paper/main.pdf) · [LaTeX](paper/main.tex) · [checklist](paper/checklist.tex)。使用 NeurIPS 2026 主会匿名模板；正文 7 页（上限 9 页），含参考文献、附录和 checklist 共 14 页。没有投稿或录用声明。
- 实验结果：[预算曲线数据](outputs/summary.csv) · [配对差异](outputs/contrasts.csv) · [所选面板](outputs/panels.csv)。`paper/generated/` 中是论文实际引用的图、表和数字。
- 主要发现：在四个主要留出设置中，固定相同预测目标后，代表性预算下的协方差选板仍优于随机选板。允许直接运行难预测的目标时，部署误差可更低；因此“5 分 RMSE 够用”的查询数不能转用于指定目标。Open LLM 的时间留出中，同样的探针交给 KNN 比交给线性条件预测更准。见论文表 2–5。

## 复现命令

在解压后的目录中运行（原始工作目录为 `/work`）：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash scripts/run_all.sh
```

需要 `curl`、`sha256sum`、`latexmk`、`pdflatex`、`bibtex`。测试环境为 Linux x86-64、CPython 3.11.2、pdfTeX 1.40.24 / TeX Live 2022（Debian 的 `texlive-latex-base`, `texlive-latex-extra`、推荐字体和 `cm-super`）以及 `latexmk` 4.79。`requirements.txt` 锁定了 Python 依赖。无需 GPU、模型权重、在线推理或付费账号。设 `PYTHON=/path/to/python` 可使用别的同版本环境。脚本限制 BLAS/OMP 为单线程并使用无显示后端。编译使用随附原版 `paper/neurips_2026.sty`；它来自 [NeurIPS 2026 官方模板 ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip)，ZIP SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`。

`run_all.sh` 依次下载和校验数据、提取矩阵、执行数值检查、运行主实验和 EM 迭代上限敏感度检查、生成论文图表、编译并检查 PDF。阶段日志写到 `outputs/*.log`。已下载且校验通过的原始数据无需重复联网。完整流程又执行了一次；两次的处理矩阵、逐行损失、面板、汇总和数值核对等 15 个文件的 SHA-256 一致。最终 PDF 验证见 `outputs/verify.log`。只重编已生成的 LaTeX/图表：

```bash
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

**资源：** 机器为 Intel Xeon Gold 6230（BLAS 单线程）。实测下载大约 73 秒（取决于网络，主要是 378 MiB 的 MTEB 归档）；流式解包并生成 CSV 大约 49 秒；主实验约 4 分钟、迭代上限复核约 1 分 49 秒、制表绘图约 23 秒；编译和完整性检查只需数秒。已安装依赖、已缓存数据的整套 CPU 流程约 7–8 分钟；主实验复跑的峰值 RSS 约 1.19 GiB。建议预留 4 GiB RAM 和 2 GiB 磁盘；测得工作目录（含虚拟环境和数据）约 1.1 GiB。原始压缩归档不会整体解压到磁盘。

## 数据、许可和版本

全部是公开榜单已披露的**聚合分数**，没有重新执行任何模型。`scripts/download.sh` 含确定的 URL 及 SHA-256。`scripts/build_data.py` 实现论文附录 C 的规则。

| 来源 | 固定版本和文件 | 使用范围 | 许可记录 |
|---|---|---|---|
| [MTEB results](https://github.com/embeddings-benchmark/results) | `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`，GitHub codeload tar.gz | 英语 `test` 主分；按任务数据版本及子集对齐，按模型目录选一个模型版本。独立 publisher 组用于固定 60 个任务，其余组用于训练和回放。 | GitHub 仓库 API 元数据为 CC0-1.0。仓库 API 的 *license-at-ref* 端点未返回文件，因而不将元数据解读为逐项许可核验。 |
| [Open LLM Leaderboard v2](https://huggingface.co/datasets/open-llm-leaderboard/contents) | `9c09a7cae43334062a82cb164f2ef255013dafa2`，`data/train-00000-of-00001.parquet` | 六个 `Raw` 列；排除 flagged，按提交时间去重。 | 数据集卡未声明榜单表许可；`Hub License` 是模型元数据，不是表的许可。 |
| [HELM Lite](https://crfm.stanford.edu/helm/lite/v1.13.0/) | `v1.13.0`，`groups/core_scenarios.json` | `Accuracy` 表十个场景（不含平均胜率），只纳入全十项有值的模型。 | HELM 代码许可不等于榜单数据许可；未逐项验证场景许可。 |

可分发复现包 `trace_reproduction.zip`（由 `.venv/bin/python scripts/package.py` 在完整运行后生成）不附带原始数据、含模型标识的逐行损失、下载文献 PDF 或虚拟环境；用户由上游取得数据。论文及汇总结果仅使用公开得分的派生统计。SHA-256 详细值见下载脚本。`data/mteb_catalogue.csv` 是派生任务名、任务版本及 discovery 支持度表，可重建。

### 随机性与协议

- 随机行五折 `KFold` 种子 **44026**。publisher/provider/architecture 五折使用 scikit-learn 1.6.1 不打乱的 `GroupKFold`；分组字段仅用于拆分和区间，不进入预测。OLL 时间切分为提交日期 `>= 2025-01-01`。
- MTEB 任务目录发现基于确定性 SHA-256 标签 `catalogue-v1:`，不受实验 RNG 影响；发现样本从所有训练与测试中排除。目标分块与随机面板用 `numpy.random.default_rng`（PCG64），种子为 `44026 + 100*(1+数据集索引) + 折索引 + 500*是否audit`；索引顺序为 MTEB, HELM, OLL，从 0 开始。每折/块 24 个随机排列。两种历史删失机制使用相同的均匀随机数塔，种子为 `44026 + 100 + 折索引 + 1000*(重复索引+1)`，每折 5 次。
- 数值检查种子 **23930**；cluster bootstrap 种子 **57138**（2,000 次，配对差异使用同一组重采样权重）。区间以测试预测记录为条件，不重拟合。所有预测超参数固定（无测试调参），长 EM 复核是事后敏感度分析。
- 部署式 MTEB 回放：面板选择不知道新行有哪些历史值；无存档的探针算一次尝试、不给分、不替换。仅在有存档且未尝试的目标计分。固定目标审计每个目标所属块都禁作探针、各策略的测试目标完全相同。完整行敏感度分析是同一折模型在选定完整行上的评分，不等同于修复缺失值或识别真实缺失机制。

### 文件与论文图表

| 内容 | 生成器 | 实际输入 LaTeX / 图表 |
|---|---|---|
| 表 1：矩阵规模与覆盖 | `build_data.py` → `summarize.py` | `data_rows.tex` |
| 图 1：部署预算曲线 | `experiment.py` → `summarize.py` | `budget_curves.pdf` |
| 表 2–5：部署、固定目标、预算、删失 | `experiment.py` → `summarize.py` | `deployment_rows.tex`, `audit_rows.tex`, `budget_rows.tex`, `stress_rows.tex` |
| 图 2：固定目标预算曲线 | `experiment.py` → `summarize.py` | `audit_curves.pdf` |
| 表 6–10：风险、拆分、穷举、拟合及架构 | `experiment.py` → `summarize.py` | `risk_rows.tex`, `sensitivity_rows.tex`, `exact_rows.tex`, `fit_rows.tex`, `arch_rows.tex` |
| 表 11：EM 上限敏感度 | `cap_check.py` → `summarize.py` | `cap_rows.tex` |
| 文中实验数值，以及高斯蒙特卡洛核对 | 上述脚本，另 `check_theory.py` → `summarize.py` | `numbers.tex` |

论文图表片段都在 `paper/generated/`。核心拟合、面板选择、条件预测、穷举、KNN 在 `scripts/model.py`；回放和统计在 `scripts/experiment.py`。主要输出：

- `losses.csv.gz` 每测试模型/折/历史条件与重复/协议/方法/预算一行；`sq`、`absolute` 和 `count` 是目标上实际误差平方和、绝对误差和及数目；`rawsq` 为不裁剪误差，`variance` 为插件预测方差和，`visible` 为成功的探针数（审计按块平均），`fourth` 是四次方误差和。随机面板先对各面板的和与数目取均值；审计汇总各目标块。数据设置不合并。
- `summary.csv` 包括 RMSE、模型平均 MAE、其模型分布 90 分位数、95% RMSE 区间、未裁剪风险、拟合风险、成功/可评分目标数、有效行和组数；`contrasts.csv` 为代表性设置全部预算下的配对比较。`panels.csv` 记录确定性面板与目标分块；`folds.csv` 记录样本量、密度、相关性和收敛。`exact.csv` 是训练拟合目标下的穷举比较。
- `cap_losses.csv` / `cap_fits.csv` 对应加长 EM 上限的复核；`theory.json` 描述合成高斯核对（不作真实数据）。`verify.py` 检查拆分、查询数、审计目标一致性以及最终 PDF 的正文页数和 checklist。

### 应用到自己的历史矩阵（不跑模型）

同一列应使用同一任务版本和分值定义。第一列为模型标识，缺失得分留空。先生成面板，再自行运行面板中的基准，保存 `measurements.json`（一个从任务名到实际分数的 JSON 对象；失败项省略或设为 `null`）：

```bash
.venv/bin/python scripts/deploy.py plan historical_scores.csv -k 3 --bounds 0 1 -o plan.json
.venv/bin/python scripts/deploy.py forecast plan.json measurements.json -o predictions.json
```

预测文件区分实测、失败探针和推断值，附带拟合条件标准差。这不是经校准的预测区间，不应替代重要评估的实测结果。

### 失败、范围和文献独立性记录

- 最初少了 `data/` 的 Hugging Face parquet 下载路径返回 HTTP 404；按固定提交的公开文件树改正，不更换版本。一个启动命令因执行超时而中断，随后发现系统没有 `/usr/bin/time`，改用 shell `time`。生成器的一次字符串错误、LaTeX 表格与 checklist 的编译问题以及 PDF 行号解析错误在验证过程中修复；这些失败未参与统计。
- 主结果保留有上限的 80 步 EM，MTEB 各原生及删失拟合没有达到严格停止阈值。事后在分组的原生历史及每折每删失机制第一掩码上将上限升到 500，验证代表性两预算的结果基本不变。没有对其余掩码或 MTEB 随机行拆分执行长迭代复核。未开展实际评测成本、模型执行或预注册外部前瞻实验。
- 文献取证仅直接访问启动清单里明确列出的 arXiv ID（`2210.07316`, `2211.09110`, `2402.14992`, `2407.12844`, `2407.13696`, `2405.10938`, `2412.06540`），阅读摘要及方法/介绍节选，未从引文链接做追溯。另尝试查阅明确已知的经典 EM 论文出版社页，返回 403，未阅读亦未引用。其他联网仅用于指定榜单、依赖、官方会议样式和伦理指南。未尝试识别、查询或访问任务禁止的论文，未识别到任何偶然遭遇的禁止内容。
