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
- **诚实边界**：当前 CI 只有 lint job（`ruff check`、`ruff format --check`）和 test job（pytest + pytest-cov）；**mypy 未配置为 CI 步骤**。本轮复核本机未安装 mypy，无法验证 `mypy evaluators` 全量通过，因此不强行把 mypy 加入 CI；覆盖率目前只输出报告，`pyproject.toml` 未设置 `fail_under` 硬性下限阈值。
- **优化动作（计划）**：先在本地让 `mypy evaluators` 全量通过并补齐类型标注；再评估是否把 mypy 加入 CI、是否给关键模块设置覆盖率下限阈值；阈值选取需以现有测试覆盖基线为依据，不为达标而弱化测试断言。
- **对应测试 / 证据**：`.github/workflows/ci.yml` 的 lint 与 test job；`pyproject.toml` 的 `[tool.coverage]` 与 `[tool.mypy]` 段；现有 pytest 套件（308 项）作为覆盖率统计对象。
- **面试表述**：“类型检查和覆盖率是可选 dev 门禁；当前 CI 拦截 ruff 与 pytest，mypy 是本地可选步骤，是否进 CI 是一个基于覆盖率基线和类型标注完整度的工程决策，我不会把它说成已经在 CI 中强制。”

### R2 README / CLI 演示命令与文档口径一致性

- **已有能力**：`evaluators/cli.py` 的 argparse 参数与 README 命令已核对一致：`--samples`、`--registry`、`--out`、`--audit-out`、`--external-benchmark`、`--runs`、`--demo`、`--price-input`、`--price-output`、`--price-blended`、`--prompt-threshold`、`--answer-threshold`、`--k`、`--model-version`、`--vcs-commit`；CLI 端到端 smoke 由测试与 CI 复跑。
- **诚实边界**：README 报告片段中的模型成绩、区间与成本数字是 `demo.py` 桩输出，只说明字段形状，不是评测证据；CLI 生成的是离线 JSON 报告，覆盖率报告由 `pytest --cov` 生成，二者不要混为一谈。
- **优化动作（已落地）**：离线一致性测试 `tests/test_cli_docs.py` 从 `cli.py` 解析真实 argparse 参数，与 README CLI 命令块中的参数双向核对；新增参数时只需同步 CLI 与 README 示例，不改评分行为。
- **对应测试 / 证据**：CLI 端到端测试 `tests/test_cli.py`；参数一致性测试 `tests/test_cli_docs.py`；CI 中两条报告 smoke 命令；`docs/interview-notes.md` §6 测试与门禁小节。
- **面试表述**：“文档里的命令都对应当前 CLI 参数；演示数值明确标注为桩输出，真实指标要在接入模型输出后从本地离线运行记录读取。”

### R3 样本薄领域补强与构建确定性保持

- **已有能力**：72 条离线合成样本，覆盖 8 个领域；难度 easy 22 / medium 28 / hard 22；答案类型 rubric 49、exact_match 10、environment_state 7、trajectory 6；领域平衡与覆盖缺口由 `audit.py` 离线审计；builder 有确定性测试，重新生成的 `samples.jsonl` 与已提交版本逐字节一致。本轮向 factuality、efficiency、reasoning、awareness、robustness 等偏薄领域补充了 S-066 至 S-072。
- **诚实边界**：样本是合成离线夹具，不代表真实任务分布；当前审计结果 error = 0、warning = 0 只针对本地样本集，不能外推为公开基准覆盖充分。
- **优化动作（计划）**：依据审计的覆盖缺口与领域占比，向偏薄领域补充可判定答案、具体 rubric 和 cost_profile 的确定性样本；新增样本必须通过 builder 哈希一致性、样本 id 唯一、schema 枚举校验与审计零告警测试后再提交。
- **对应测试 / 证据**：builder 确定性 / 指纹测试；`tests/` 中的 loader、registry、schema 一致性与审计测试；`data/samples.jsonl` 计数与分布可由本地脚本复核。
- **面试表述**：“样本补强走的是可复现 builder 加审计门禁的路线，先保证新增样本不破坏确定性和 schema 一致性，再谈领域覆盖扩展。”

## P1 — 评分与归因深化（纯离线）

### R4 状态快照差异接入报告 detail（可选 step_index 关联；完整长程归因仍为计划）

- **已有能力**：`diff_state_snapshots(before, after)` 是纯函数离线辅助，输出 `added` / `removed` / `changed` / `unchanged`、字段前后值与 `field_diffs`；`report.py` 按 sample id 把快照 diff 挂到每条 detail 的 `state_snapshot_diff`；快照记录可带可选 `step_index`，索引合法且落在轨迹步骤列表范围内时，diff 同时挂到 `state_snapshot_step_attribution` 对应步骤键下；归因条目保持为完整 diff dict（样本级 `state_snapshot_diff` 与归因条目相等的契约不变），其中已携带 `nested_diffs` 嵌套叶子路径；缺少 step_index、索引越界或未知 sample id 只忽略步骤归因，样本级 diff 保持不变。
- **诚实边界**：`step_index` 只把单条快照记录关联到已记录轨迹中的某一步；它不重建完整长程轨迹的状态变化链，不构成完整长程轨迹归因；辅助函数不替代轨迹步骤级校验，也不执行被测代码。
- **优化动作（计划）**：后续把字段级变化按完整轨迹步骤序列串成前后状态链；保持纯函数、无模型调用；归因关联测试覆盖匹配、缺失、越界与未知 id 四类情况。
- **对应测试 / 证据**：`evaluators/grading.py`、`evaluators/report.py`；`tests/test_grading.py` 快照用例；`tests/test_report.py` 中按 sample id 挂载、步骤索引匹配、嵌套 dict / list 叶子路径、缺失步骤索引、越界索引与未知 id 忽略用例。
- **面试表述**：“快照 diff 先作为可单测纯函数落地，并在报告 detail 里按样本挂载；可选 step_index 能把 diff 关联到单个轨迹步骤并带出嵌套叶子路径，但完整长程归因是下一步，当前不会声称已经完成。”

### R5 嵌套状态结构递归 diff（已落地叶子路径差异并接入步骤归因）

- **已有能力**：`diff_state_snapshots` 对 Mapping 与 list 递归展开到叶子路径，`nested_diffs` 记录路径、状态（`added` / `removed` / `changed` / `type_mismatch`）与前后值；覆盖嵌套 dict 字段、列表索引顺序与长度增减、标量类型不匹配、相等空容器；顶层 `added` / `removed` / `changed` / `unchanged` 与 `field_diffs` 形状保持不变。嵌套叶子路径随 R4 的步骤级归因条目一并出现在报告 detail 中（归因条目仍是完整 diff dict）。
- **诚实边界**：递归 diff 只做结构相等性比较，不做跨结构语义合并；路径格式为 dict 段用 `.`、列表索引用 `[i]`；不引入模型判断或网络归一化。
- **优化动作（计划）**：补充更深层嵌套与混合容器边界用例；语义合并与跨结构对齐仍属后续计划；不引入模型判断或网络归一化。
- **对应测试 / 证据**：`tests/test_grading.py` 嵌套 dict、列表顺序 / 长度、类型不匹配、空容器用例；`tests/test_report.py` 步骤归因中的深 dict 路径（`state.items[0].status`）与列表索引路径（`tags[1]`）用例；`evaluators/grading.py` 的 `_leaf_diff` 递归辅助。
- **面试表述**：“递归 diff 先把 Mapping / list 展开到带路径的叶子级差异，顶层接口保持兼容；叶子路径已接入报告步骤归因，语义合并和完整长程轨迹归因仍属后续计划。”

### R6 重复跑记录 schema 校验与可靠性小样本提示

- **已有能力**：`runs.py` 的 `validate_run_record` / `validate_run_fields` 校验 sample id（含 `id` 别名）、`passed` 布尔、`run` 正整数序号、token 与 `elapsed_ms` 非负数值、`trajectory` 列表类型；`reliability.py` 汇总 pass@1、pass@k、stable@k 与无偏 pass@k 估计器，并在 `aggregate` 输出中附加确定性的 `sample_size_note`（`runs` / `small_sample` / `threshold` / `note`，阈值 30；空数据集同样返回 runs = 0 的提示）与 `runs_per_sample_range`（min/max 每个样本的重复次数）；`stats.py` 输出 pass rate、Wilson 置信区间、跨模型对比汇总与样本量提示；报告 `metadata.interval_reading`（`INTERVAL_READING_RULE`）固定写入区间解读规则：离线描述性估计、不是生产稳定性、需与样本量提示一起读、小样本/区间重叠时不下对比结论。`schema/run_record.schema.json`（JSON Schema draft 2020-12）作为纯契约文档描述同一套字段规则；运行时校验仍为 `runs.py` 内的纯 Python 逻辑，仓库不引入 jsonschema 或任何第三方校验依赖。
- **诚实边界**：置信区间是离线描述性估计，不代表线上稳定性；重复跑记录依赖调用方提供本地 JSONL，仓库内不附带真实模型的多次运行结果；schema 文件只做字段形状契约说明，不参与运行时校验；schema 校验只检查字段类型与存在性，不校验业务语义完备性。
- **优化动作（已落地/计划）**：不同 run 数下稳定性指标的离线测试（含每样本重复次数范围）已补；区间宽度解读规则已写入报告元数据 `interval_reading`；下一步是 schema 文档与 Python 校验规则的双向一致性核对；不把 schema 文件接入运行时校验器。
- **对应测试 / 证据**：`tests/test_runs.py` schema 属性键与 `_NUMERIC_KEYS` 一致性、布尔 `passed`、`run` minimum 1、`trajectory` 数组及字段类型拒绝用例，以及反向一致性用例 `test_run_record_schema_property_types_cover_validator_rules`（每个 schema 属性用违规值验证校验器拒绝；无拒绝用例的 schema 属性直接失败）；`tests/test_reliability.py` 空 runs、低于 30、达到 / 超过 30 的样本量提示、每样本重复次数范围与既有指标不变用例；`tests/test_metadata.py` interval_reading 规则用例；`tests/test_stats.py`；`evaluators/runs.py`、`evaluators/reliability.py`、`evaluators/stats.py`、`schema/run_record.schema.json`。
- **面试表述**：“可靠性指标建立在本地重复跑记录上；记录先过类型 schema 校验，汇总结果固定附带样本量提示，Wilson 区间只是离线参考，不被解读为生产稳定性结论；schema 文件是契约文档，运行时仍是纯 Python 校验。”

### R12 离线 held-out 分组报告（已落地；模拟器与行为审计仍为计划）

- **已有能力**：`schema/sample.schema.json` 的 `metadata.properties` 增加可选布尔 `held_out`；loader 对 metadata 保持透传，现有 72 条样本无需填充该字段。`report.py` 把每条样本分为三组：`metadata["held_out"] is True` → `held_out`；`is False` → `train`；缺失、`None` 或任意非布尔值 → `unspecified`；缺失样本绝不默认归入 held_out 或 train。每条 detail 带 `held_out_group`，汇总计数器 `by_held_out` 固定包含三组（缺省时计数为 0）。
- **诚实边界**：分组只是离线描述性切分标签，不构成泛化能力评测、独立留出指标或线上排名；报告不运行候选代码、不调用模型、不访问网络。
- **明确未实现（NOT implemented，不得在简历或面试中表述为现有功能）**：
  - prefill / rollout 模拟器（提示预填充与 rollout 过程仿真）；
  - 对运行中 Agent 的自适应行为审计（adaptive behavior audit of a running Agent）。

  注：候选决策选项 schema 已在 R13 落地，不再属于未实现项。
- **优化动作（计划）**：在真实运行记录接入后再评估留出子集独立指标与泛化报告；上述三项未实现能力保持计划状态，不在离线模块内模拟。
- **对应测试 / 证据**：`tests/test_loader.py` metadata `held_out` 透传用例；`tests/test_report.py` 三组计数拆分、缺失 / None / 非布尔归入 `unspecified`、默认样本不计入 held_out 用例；`evaluators/report.py`、`evaluators/loader.py`、`schema/sample.schema.json`。
- **面试表述**：“报告只做离线 held-out / train / unspecified 标签分组；模拟器和运行中 Agent 的行为审计仍未实现，候选决策 schema 已在 R13 落地，当前不提供在线评测或自适应行为结论。”

### R13 候选决策样本契约与离线决策准确率（已落地）

- **已有能力**：`schema/sample.schema.json` 新增可选 `decision` 块（`decision_type` 为 choice / binary / score，`options` 带 id/text，`correct_option`，可选 `decision_domain`）；`evaluators/decision.py` 提供纯函数 `validate_decision_block`（选项唯一、binary 恰好两项、correct_option 在选项内）、`score_decision`（接受字符串或 `{choice/option/selected}` 映射，区分 correct / wrong / unknown_option / missing_or_unparseable_choice / invalid_decision_block）与 `aggregate_decision_accuracy`（总体、按 decision_type 与按 decision_domain 的准确率；domain 缺失/空白归 `unspecified` 桶，只做离线标签分组，不做自动归类）；`loader.py` 在加载时对畸形 decision 块直接报错（含空白/非字符串 `decision_domain`）；`report.py` 对带 decision 块的样本逐题评分并在 `decision_summary` 输出总体、分类型与分领域准确率，detail 挂 `decision` 字段（含 `decision_domain`）。
- **诚实边界**：这是对显式候选选项的离线选择评分，不做自由文本决策推断，不调用模型，不运行候选代码；当前 72 条样本均未填充 decision 块，`decision_summary` 仅在传入带 decision 的样本时出现，不代表真实 Agent 决策能力。
- **明确未实现（NOT implemented）**：决策领域标签的自动归类（当前只按 `decision_domain` 标签分组）、决策错误的失败步骤定位命中、完成验证误接受/误拒绝统计，仍为后续计划；不把 choice 准确率表述为真实任务决策正确率。
- **优化动作（已落地/计划）**：decision_domain 分组统计已落地（`by_domain`，`unspecified` 桶显式计数）；下一步仍为决策错误归因（失败步骤定位命中、完成验证误判）；新增决策样本必须通过 loader 校验与 schema 枚举。
- **对应测试 / 证据**：`tests/test_decision.py`（校验、字符串/映射选择、未知选项、缺选项、非法块、按类型聚合、decision_domain 记录/非法值拒绝/按领域聚合与 report 集成、loader 畸形拒绝、report 集成）；`evaluators/decision.py`、`evaluators/loader.py`、`evaluators/report.py`、`schema/sample.schema.json`。
- **面试表述**：“决策样本先把候选选项、标准答案和决策类型固化成离线契约，评分只比对选中的选项 id，可统计总体、分类型与按 decision_domain 标签分组的准确率（空白/缺失进 unspecified 桶，不确定不计入准确率分母）；它不推断自由文本决策，也不代表真实 Agent 决策水平。”

## P2 — 接入外部真实对象后落地（当前仅计划）

### R7 真实 runner 适配器边界与隔离契约

- **已有能力**：`sandbox.py` 定义 `CodeTask`、`CodeResult`、runner `Protocol`、`RunnerCapabilities`、`RunnerFactory` 与状态机；`StubCodeSandboxRunner` 固定返回 `unexecuted`，不启动子进程、shell、网络或文件变更；失败类别由 `classify_failure` 归一，`validate_result` 校验状态与类别一致性；离线 fake 适配器测试覆盖注册、能力元数据与失败类别映射。
- **诚实边界**：stub 不执行任何候选代码；fake 适配器只返回固定结果，不证明运行时隔离；超时、内存、文件系统与网络隔离必须由单独注册的 runner 适配器在隔离环境中实现，仓库内目前没有真实执行器。
- **优化动作（计划）**：离线注册、能力元数据与类别映射契约已由 fake-runner 测试覆盖；后续真实容器 / microvm 适配器接入后，契约测试再覆盖超时、内存超限、网络拒绝、环境缺失与正常执行结果；隔离能力由适配器运行环境保证，不在离线模块内模拟。
- **对应测试 / 证据**：`tests/test_sandbox_boundary.py` stub 边界用例；`tests/test_contract_interfaces.py` fake 适配器注册、能力元数据与失败类别映射用例；`docs/runner-adapter-boundary.md` 契约边界说明；`evaluators/sandbox.py` 协议、工厂与分类器。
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

- 样本：72 条；难度 easy 22、medium 28、hard 22；答案类型 rubric 49、exact_match 10、environment_state 7、trajectory 6。
- 测试：308 项 pytest（本地离线覆盖率 97%（branch 口径，当前套件实测））；门禁另含 `ruff check .` 与 `ruff format --check .`。
- CI：lint job 运行 ruff lint / format；test job 安装 dev extras 后运行 pytest 与 pytest-cov 离线覆盖率；mypy 为 dev extras 中的本地可选类型检查，未进入 CI 步骤。
- 上述数字以本地仓库当前提交的实测结果为准；路线条目在落地后应回到本节更新对应基线。
