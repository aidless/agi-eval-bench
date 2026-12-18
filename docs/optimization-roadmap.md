# 优化路线（离线可落地项与计划项）

本文件对照 AI 测试 / 大模型评测岗位的能力要求，列出 `agi-eval-bench` 当前已有能力、诚实边界、后续优化动作、可核对的测试或证据，以及面试表述口径。

## 落地纪律（所有优化项共同遵守）

- **离线、确定性、无 LLM judge、无网络访问**：评分与审计只使用本地样本、夹具和纯 Python 逻辑；计划接入外部模型或外部基准副本的条目，在真正接入前不写入已完成结论。
- **计划不等于已实现**：下文“优化动作”均为待落地计划；除已有能力列描述的内容外，不得在简历或面试中表述为当前功能。
- **不伪造运行结果**：不虚构 Docker 容器内测试结果、线上跑分、团队规模、外部采用量或真实模型成本数字。
- **受限基准题目不入库**：注册表只保存 provenance / license / scoring / risk 元数据；真实基准题目只有在许可允许时才以本地副本形式由调用方传入，不进入 `data/` 或 `registry/`。

## 优先级定义

| 级别 | 含义 | 前置条件 |
| --- | --- | --- |
| P0 | 纯离线、不依赖外部环境的工程质量项，可在本地先补齐 | 无外部依赖 |
| P1 | 评分与归因深化，纯离线函数与测试可实现 | 复用现有 grading / report / stats 模块 |
| P2 | 必须接入真实 runner 或许可允许的外部基准副本后才能落地 | 外部隔离环境或合规副本就绪 |
| P3 | 长期框架化与可观测性增强，属于远期规划 | 前序层级稳定后推进 |

## P0 — 本地工程质量与口径一致性

### R1 覆盖率阈值与 mypy 门禁是否进入 CI

- **已有能力**：`pyproject.toml` 配置了 coverage 运行与报告（`branch = true`、`show_missing = true`）；`mypy` 声明在 `[project.optional-dependencies] dev` 中；CI test job 通过 `pytest -q --cov=evaluators --cov-report=term` 生成离线覆盖率报告。
- **诚实边界**：当前 CI 只有 lint job（`ruff check`、`ruff format --check`）和 test job（pytest + pytest-cov）；**mypy 未配置为 CI 步骤**，本机也未安装 mypy；覆盖率目前只输出报告，没有设置硬性下限阈值。
- **优化动作（计划）**：先在本地让 `mypy evaluators` 全量通过并补齐类型标注；再评估是否把 mypy 加入 CI、是否给关键模块设置覆盖率下限阈值；阈值选取需以现有测试覆盖基线为依据，不为达标而弱化测试断言。
- **对应测试 / 证据**：`.github/workflows/ci.yml` 的 lint 与 test job；`pyproject.toml` 的 `[tool.coverage]` 与 `[tool.mypy]` 段；现有 pytest 套件（134 项）作为覆盖率统计对象。
- **面试表述**：“类型检查和覆盖率是可选 dev 门禁；当前 CI 拦截 ruff 与 pytest，mypy 是本地可选步骤，是否进 CI 是一个基于覆盖率基线和类型标注完整度的工程决策，我不会把它说成已经在 CI 中强制。”

### R2 README / CLI 演示命令与文档口径一致性

- **已有能力**：`evaluators/cli.py` 的 argparse 参数与 README 命令已核对一致：`--samples`、`--registry`、`--out`、`--audit-out`、`--external-benchmark`、`--runs`、`--demo`、`--price-input`、`--price-output`、`--price-blended`、`--prompt-threshold`、`--answer-threshold`、`--k`、`--model-version`、`--vcs-commit`；CLI 端到端 smoke 由测试与 CI 复跑。
- **诚实边界**：README 报告片段中的模型成绩、区间与成本数字是 `demo.py` 桩输出，只说明字段形状，不是评测证据；CLI 生成的是离线 JSON 报告，覆盖率报告由 `pytest --cov` 生成，二者不要混为一谈。
- **优化动作（计划）**：在新增 CLI 参数或报告字段时，同步更新 README 命令示例、报告片段与面试笔记；可增加一个离线一致性测试，校验 README 出现的主要参数名都能在 argparse 中解析（参数名从 `cli.py` 读取，不硬编码预期结果）。
- **对应测试 / 证据**：CLI 端到端测试；CI 中两条报告 smoke 命令；`docs/interview-notes.md` §6 测试与门禁小节。
- **面试表述**：“文档里的命令都对应当前 CLI 参数；演示数值明确标注为桩输出，真实指标要在接入模型输出后从本地离线运行记录读取。”

### R3 样本薄领域补强与构建确定性保持

- **已有能力**：65 条离线合成样本，覆盖 8 个领域；难度 easy 20 / medium 24 / hard 21；答案类型 rubric 45、exact_match 7、environment_state 7、trajectory 6；领域平衡与覆盖缺口由 `audit.py` 离线审计；builder 有确定性测试，重新生成的 `samples.jsonl` 与已提交版本逐字节一致。
- **诚实边界**：样本是合成离线夹具，不代表真实任务分布；当前审计结果 error = 0、warning = 0 只针对本地样本集，不能外推为公开基准覆盖充分。
- **优化动作（计划）**：依据审计的覆盖缺口与领域占比，向偏薄领域补充可判定答案、具体 rubric 和 cost_profile 的确定性样本；新增样本必须通过 builder 哈希一致性、样本 id 唯一、schema 枚举校验与审计零告警测试后再提交。
- **对应测试 / 证据**：builder 确定性 / 指纹测试；`tests/` 中的 loader、registry、schema 一致性与审计测试；`data/samples.jsonl` 计数与分布可由本地脚本复核。
- **面试表述**：“样本补强走的是可复现 builder 加审计门禁的路线，先保证新增样本不破坏确定性和 schema 一致性，再谈领域覆盖扩展。”

## P1 — 评分与归因深化（纯离线）

### R4 状态快照差异接入完整轨迹归因链路

- **已有能力**：`diff_state_snapshots(before, after)` 是纯函数离线辅助，输出 `added` / `removed` / `changed` / `unchanged`、字段前后值与 `field_diffs`；非 Mapping 输入返回固定 reason；`tests/test_grading.py` 覆盖各分支。
- **诚实边界**：当前快照对比是独立辅助函数，结果尚未挂接到报告的轨迹步骤归因段；它不替代轨迹步骤级校验，也不执行被测代码。
- **优化动作（计划）**：把快照 diff 接入 `report.py` 的轨迹归因输出，按轨迹步骤关联对应 before / after 状态，使状态变化可定位到具体步骤与字段；保持纯函数、无模型调用，新增归因关联测试覆盖匹配、缺失与无法关联三类情况。
- **对应测试 / 证据**：`evaluators/grading.py`、`evaluators/report.py`；`tests/test_grading.py` 快照用例；后续新增的轨迹归因关联测试。
- **面试表述**：“快照对比先作为可单测的纯函数落地；下一步是把字段级变化接到轨迹步骤归因上，当前阶段不会声称报告已经包含这层关联。”

### R5 嵌套状态结构递归 diff

- **已有能力**：`grade_environment_state` 对顶层字段输出 `missing` / `mismatched` / `matched` 与 `extra_fields`；嵌套结构当前按整体相等性比较，不做递归语义合并。
- **诚实边界**：嵌套 dict / list 内的字段级差异目前不会展开到叶子路径；现有比较沿用标量规范化规则，未提供层级化路径定位。
- **优化动作（计划）**：为 Mapping 与序列实现递归 diff，输出带层级路径的叶子级差异（新增 / 移除 / 变更 / 未变），保留当前顶层行为作为回退；嵌套顺序、类型不匹配与空容器边界都要有测试；不做跨结构语义猜测合并。
- **对应测试 / 证据**：`tests/test_grading.py` 现有状态断言；后续嵌套 dict / list 递归差异用例。
- **面试表述**：“递归 diff 是状态归因的细化项：先把顶层字段比较做稳，再展开到叶子路径；当前版本的边界是嵌套结构按相等性整体比较。”

### R6 重复跑可靠性指标与小样本提示强化

- **已有能力**：`reliability.py` 汇总 pass@1、pass@k、stable@k 与无偏 pass@k 估计器；`stats.py` 输出 pass rate、Wilson 置信区间、跨模型对比汇总与样本量提示；样本量阈值为 30，低于阈值附小样本说明；`runs.py` 从本地 JSONL 分组加载重复跑记录。
- **诚实边界**：置信区间是离线描述性估计，不代表线上稳定性；重复跑记录依赖调用方提供本地 JSONL，仓库内不附带真实模型的多次运行结果。
- **优化动作（计划）**：校验重复跑记录 schema（样本 id、run 序号、成绩、失败类别齐全）；小样本场景在报告中固定输出样本量与阈值提示；补充不同 run 数下稳定性指标的离线测试；区间宽度解读规则写入报告元数据说明。
- **对应测试 / 证据**：`tests/test_stats.py`、`tests/test_reliability.py`（或对应可靠性测试文件）、`tests/` 中 runs 加载用例；`evaluators/stats.py`、`evaluators/reliability.py`。
- **面试表述**：“可靠性指标建立在本地重复跑记录上；小样本时必须伴随样本量提示，Wilson 区间只是离线参考，不被解读为生产稳定性结论。”

## P2 — 接入外部真实对象后落地（当前仅计划）

### R7 真实 runner 适配器边界与隔离契约

- **已有能力**：`sandbox.py` 定义 `CodeTask`、`CodeResult`、runner `Protocol`、`RunnerFactory` 与状态机；`StubCodeSandboxRunner` 固定返回 `unexecuted`，不启动子进程、shell、网络或文件变更；失败类别由 `classify_failure` 归一。
- **诚实边界**：stub 不执行任何候选代码；超时、内存、文件系统与网络隔离必须由单独注册的 runner 适配器在隔离环境中实现，仓库内目前没有真实执行器。
- **优化动作（计划）**：为后续真实容器 / microvm 适配器约定注册接口与失败类别映射测试；适配器接入后，契约测试覆盖超时、内存超限、网络拒绝、环境缺失与正常执行结果；隔离能力由适配器运行环境保证，不在离线模块内模拟。
- **对应测试 / 证据**：`tests/test_sandbox_boundary.py` stub 边界用例；`evaluators/sandbox.py` 协议与分类器；后续适配器注册与隔离失败类别测试。
- **面试表述**：“离线模块只定义契约和状态机，执行隔离留给外部 runner 适配器；stub 的 `unexecuted` 结果不能被统计成候选代码的运行时错误或超时失败。”

### R8 污染比对对接真实许可基准副本的流程

- **已有能力**：`contamination.py` 使用规范化 prompt 指纹（精确匹配）与 token 集合 Jaccard 近重复，分别对 prompt 与期望答案计算；`tests/fixtures/external_benchmark_items.jsonl` 是合成外部副本样例，覆盖精确重叠、近重复重叠与无关记录；注册表只保存元数据。
- **诚实边界**：尚未在真实公开基准本地副本上跑全量污染比对；重叠结果只是人工复核线索，不构成许可合规、记忆化或基准有效性的法律判定。
- **优化动作（计划）**：形成可复用流程：确认副本许可与来源 → 记录 provenance / license 元数据 → 通过 `--external-benchmark` 传入本地 JSONL → 输出精确 / 近重复重叠清单供人工复核；受限题目不得进入 `data/` 或 `registry/`；流程步骤与边界写入 `docs/contamination-boundary.md`。
- **对应测试 / 证据**：污染比对测试与合成夹具；`registry/external_benchmarks.jsonl` 元数据字段；`docs/contamination-boundary.md`。
- **面试表述**：“污染比对当前是离线算法加合成夹具验证；真实副本流程的前提是许可允许和来源可追溯，比对结果用于复核线索，不替代合规判断。”

### R9 成本口径扩展：硬件、人工标注与重试等待字段预留

- **已有能力**：`cost.py` 提供输入 / 输出 / 混合单价、总成本、单次平均成本、通过次数与 cost-per-correct；报告汇总平均输入 token、输出 token 与工具调用数；单价由可配置 `PriceTable` 给出。
- **诚实边界**：当前成本只基于 token 计数，不含推理硬件成本、人工标注成本与重试 / 等待时间成本；demo 价格与用量是桩输出；扩展字段在真实记录接入前不填估算数字。
- **优化动作（计划）**：在成本 schema 中预留硬件、人工标注、重试等待等字段作为占位（字段名与口径定义先行，数值留空）；接入真实运行记录后再汇总对应成本项；扩展不改变现有 token 成本与 cost-per-correct 的既有口径。
- **对应测试 / 证据**：`tests/` 成本测试；`evaluators/cost.py` 价格表与汇总函数；报告成本字段说明。
- **面试表述**：“成本指标当前是 token 口径；硬件、人工和重试等待属于未来扩展字段，先定义口径位置，不预填未经测量的成本数字。”

## P3 — 长期框架化与可观测性（远期规划）

### R10 CLI / 报告可观测性与字段级可追溯性

- **已有能力**：`report.py` 输出机器可读 JSON，含逐样本 details、领域 / 任务类型 / 难度分组、轨迹违规归因、失败类别计数与成本用量；报告元数据记录代码版本、样本集版本、来源、许可证、固定种子及可选模型版本与提交号。
- **诚实边界**：仓库没有在线 dashboard、日志服务或运行历史存储；可观测性范围限于本地离线 JSON 报告与测试夹具。
- **优化动作（计划）**：为报告补充字段级追溯索引（样本 id → 评分依据 → 轨迹违规 → 成本记录）；增加报告元数据完整性校验（版本、种子、样本指纹存在性）；可选本地文本 / HTML 汇总视图；所有输出仍离线生成，不接入在线监控平台。
- **对应测试 / 证据**：报告生成与 CLI smoke 测试；元数据 / 指纹测试；`evaluators/report.py`、`evaluators/metadata.py`。
- **面试表述**：“可观测性先保证本地报告可追溯到样本、评分依据和归因分组；可视化与在线监控属于远期规划，当前不提供服务端日志或看板。”

### R11 配置化框架与长程轨迹稳定性（远期）

- **已有能力**：rubric 评分、轨迹检查、成本模块与报告汇总分层清晰；轨迹要求支持必需 / 禁用工具、步骤类型、MCP 服务器、turn 数与检索步数；重复调用与失败恢复已有基础检测。
- **诚实边界**：提示构造与评分聚合方式尚未配置化；长程轨迹复跑与稳定性指标未实现；不把规划中的扩展描述成现有架构能力。
- **优化动作（计划）**：在评分管线稳定后评估提示构造、阈值与聚合规则的外部配置；补充长程轨迹复跑记录格式与稳定性指标；配置文件与新指标先有离线测试再纳入报告。
- **对应测试 / 证据**：现有 rubric / 轨迹检查测试；`evaluators/rubric.py`、`evaluators/reliability.py` 分层结构作为后续扩展基础。
- **面试表述**：“模块分层为配置化和长程稳定性留了接口；这是后续方向，当前完成度以现有测试覆盖的功能为准。”

## 现状核对基线（本地离线运行）

- 样本：65 条；难度 easy 20、medium 24、hard 21；答案类型 rubric 45、exact_match 7、environment_state 7、trajectory 6。
- 测试：134 项 pytest；门禁另含 `ruff check .` 与 `ruff format --check .`。
- CI：lint job 运行 ruff lint / format；test job 安装 dev extras 后运行 pytest 与 pytest-cov 离线覆盖率；mypy 为 dev extras 中的本地可选类型检查，未进入 CI 步骤。
- 上述数字以本地仓库当前提交的实测结果为准；路线条目在落地后应回到本节更新对应基线。
