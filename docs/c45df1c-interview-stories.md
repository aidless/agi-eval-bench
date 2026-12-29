# c45df1c 面试故事（STAR 可背诵版）

> 对应提交 `c45df1c`（2026-12-24，feat: add offline decision scoring and reliability diagnostics）。
> 本地实测：285 项 pytest 全绿，`ruff check .` 与 `ruff format --check .` 通过。
> 口径：全部为本地离线事实，无 LLM judge、无网络、无真实 Agent runner；不声称线上跑分、团队规模或外部采用量。
> 用法：每条先讲 30 秒一句话版本，再按 STAR 展开；被追问时用「诚实边界」收口，不要把计划项说成已实现。

---

## 故事 1：候选决策块契约校验与分类型准确率

**一句话版本**：我给离线评测集加了一层 Agent 局部决策评分，样本里的 choice/binary/score 决策块先做契约校验，再对候选选择做确定性打分，最后输出总体和按决策类型的准确率，避免只看最终答案漏掉「选了错误选项但文本看起来合理」。

### STAR

- **S（情境）**：原有评分只覆盖答案层（exact_match、rubric、environment_state、轨迹违规）。但 Agent 在工具选择、选项判断这类局部决策上，最终自然语言答案可能写得很完整，选择本身却是错的；AS1Bench 一类决策基准把 choice/binary/score 作为独立决策原语，需要单独的决策准确率。
- **T（任务）**：在「离线、确定性、无 LLM judge、无网络」的约束下，为样本增加可选 `decision` 块，完成契约校验、候选选择归一化与打分，并能按决策类型汇总准确率。
- **A（行动）**：
  - `evaluators/decision.py` 的 `validate_decision_block` 一次性收集全部错误（不是遇到第一个就抛）：决策类型合法、选项非空、选项 id 唯一且非空、`correct_option` 必须在选项中、binary 恰好两个选项。
  - `normalize_choice` 兼容候选是纯字符串 id，或带 `choice` / `option` / `selected` / `selected_option` 键的映射；解析不出就返回 `None`。
  - `score_decision` 对无效块、无法解析的选择、未知选项分别给出 `invalid_decision_block`、`missing_or_unparseable_choice`、`unknown_option`、`wrong` / `correct` 的 `reason`，任何异常都不向上抛，保证批量评分不中断。
  - `aggregate_decision_accuracy` 输出总体 `total/correct/accuracy` 与 `by_type` 分桶（choice/binary/score 各自准确率），空输入返回 `accuracy=None`，不把空集算成 0 分。
  - `report.py` 在 `evaluate_offline` 中对带 `decision` 块的样本自动评分，结果写入每条 `detail.decision`，汇总进 `decision_summary`。
- **R（结果）**：`tests/test_decision.py` 新增 21 个用例覆盖合法/非法块、映射候选、未知选项与分类型聚合；全量 285 项 pytest 通过。决策错误可以按 `reason` 归因，而不是只得到一个对错总数。

### 诚实边界

- 只评样本中显式存在的决策块，不从自由文本里推断模型选了哪个选项；也不运行候选代码。
- 当前 `score` 类型是选项匹配，不是连续打分模型；没有实现「完成验证误判」（completion-validation misjudgment）指标。
- 决策样本是合成离线夹具，不代表真实 Agent 决策分布。

### 追问预案

- **为什么无效块也算错而不是跳过？** 跳过会让分母虚高、掩盖样本或候选的问题；但用 `reason=invalid_decision_block` 与 `wrong` 区分，便于后续归因和修数据。
- **为什么不用 LLM judge 评决策？** 项目约束是离线可复现、无网络、避免裁判模型版本漂移和偏好偏差；可判定的选项匹配用规则更稳定。开放生成式决策仍需要模型辅助评分，这是适用边界而非否定 LLM judge。
- **决策准确率和任务完成率什么关系？** 决策正确是完成的必要不充分条件：选对工具不代表参数、执行和最终状态都对，所以报告同时保留轨迹违规、状态 diff 和完成结果。

---

## 故事 2：运行记录 Schema 契约、小样本提示与 held-out 分组

**一句话版本**：我把重复跑记录固化成 JSON Schema 契约，可靠性聚合自动带小样本提示，报告按 held-out/train/unspecified 分组，避免字段类型错误静默污染汇总，也避免把未标注样本偷偷当成训练集。

### STAR

- **S（情境）**：重复跑记录是本地 JSONL，字段靠约定；`passed` 传成字符串、`token` 为负数、`run=0` 这类错误会静默进入统计。另一方面，小样本下 pass@k 和置信区间容易被误读成稳定结论；训练集和留出样本混在一起报告，也无法区分泛化分组。
- **T（任务）**：固化运行记录字段契约；可靠性聚合输出样本量提示；报告按 `metadata.held_out` 分三组统计并写入每条明细。
- **A（行动）**：
  - 新增 `schema/run_record.schema.json`，文档化 `sample_id`（兼容 `id` 别名）、`passed` 布尔、`run` 正整数、`total_tokens/input_tokens/output_tokens` 非负、`elapsed_ms` 非负、`trajectory` 数组等约束；Schema 只做文档契约，运行时校验仍在 `evaluators/runs.py` 用纯 Python 完成，不引入 `jsonschema` 依赖。
  - `reliability.aggregate` 汇总总运行数，并通过 `stats.sample_size_note` 附带小样本提示（经验阈值 30），空输入也返回提示而不是缺字段。
  - `report.py` 读取 `metadata.held_out`：`True` 归 `held_out`、`False` 归 `train`、缺失/`null`/非布尔归 `unspecified`；`by_held_out` 计数并把 `held_out_group` 写入每条 `detail`。缺失绝不默认成 held-out，也不默认成 train。
- **R（结果）**：`tests/test_runs.py`、`tests/test_report.py`、`tests/test_reliability.py` 覆盖契约、分组与提示；285 项 pytest 全绿。报告 JSON 可直接区分训练/留出/未标注样本数量，可靠性输出自带样本量限制说明。

### 诚实边界

- Schema 是文档契约，运行时没有用 JSON Schema 库做强制校验，真正的校验逻辑是 `runs.py` 的纯 Python 实现。
- held-out 目前只做分组计数和明细标记，**尚未**按组分别计算准确率、Wilson 区间或置信区间，不能声称已经做了留出泛化评估。
- 30 条是经验性提示线，不是统计显著性检验；结论仍要看重复次数、pass@k 口径和区间宽度。

### 追问预案

- **为什么 held_out 缺失默认 `unspecified` 而不是 `train`？** 避免把未标注样本默认进训练集造成泄漏或虚高；未标注就是未知，报告单独成组。
- **为什么不直接用 jsonschema 库？** 项目运行时仅依赖标准库、离线可复现；Schema 文件用于文档和未来工具，校验保留在纯 Python，避免额外依赖和版本漂移。
- **小样本提示能替代显著性检验吗？** 不能。它只是提醒样本量不足；真正判断差异需要重复运行、置信区间和配对比较，当前仓库只做离线描述性估计。

---

## 故事 3：嵌套快照 diff 接入轨迹步骤归因

**一句话版本**：我把环境状态的嵌套快照差异挂到对应轨迹步骤上，形成「第几步之后状态变了什么」的归因；对越界的步骤索引安全降级，只保留 diff 不报错。

### STAR

- **S（情境）**：`grading.py` 能对比前后状态快照，但嵌套 dict/list 的深层变化（工具返回字段、列表元素增删改）只给整体差异；轨迹违规虽然已有 `step_index`，但状态变化和具体步骤没有挂接，排查时要人工对时间线。
- **T（任务）**：把嵌套快照 diff 结果关联到轨迹步骤，输出步骤级归因，同时保证调用方给错 `step_index` 时不崩溃。
- **A（行动）**：
  - `grading.diff_state_snapshots` 递归比较嵌套结构，输出字段级新增/删除/修改明细。
  - `report.py` 在样本带 `before/after` 快照时计算 diff；若快照同时带合法整数 `step_index` 且落在轨迹长度范围内，写入 `detail.state_snapshot_step_index` 和 `state_snapshot_step_attribution = {step_index: diff}`；非整数、布尔值或越界索引不挂接，只保留 diff 本身。
  - `traceability` 索引记录 `snapshot_diff_present` 与 `references` 路径，可从 `sample_id` 反查到具体明细。
- **R（结果）**：`tests/test_report.py`、`tests/test_rubric_trajectory.py` 等覆盖嵌套 diff、合法/越界索引与追溯索引；285 项 pytest 全绿。报告可从样本反查到「哪一步之后、哪些字段发生变化」。

### 诚实边界

- 归因依赖调用方提供的 `step_index` 与快照时序，仓库不自动推断「是哪一步导致的」；这是时间相邻加字段差异的关联，不是因果证明。
- 真实 Agent 的状态变化可能跨多个步骤、被后续工具覆盖，当前没有做错误传播距离或多步因果链分析。

### 追问预案

- **快照归因和轨迹违规归因有什么区别？** 违规归因判断「哪一步违反了规则」（如缺必需工具、重复调用），快照归因描述「哪一步之后状态发生了什么变化」，两者互补，都不证明因果。
- **如果快照没有 step_index 怎么办？** 只输出字段 diff，不强行挂步骤；报告里 `state_snapshot_step_index` 为 `null`，避免编造归因。

---

## 面试串联建议

1. **先定调**：项目是「离线确定性评测框架 + 数据集治理门禁」，无 LLM judge、无网络、无真实 runner；这是所有故事的前提。
2. **按层讲 c45df1c**：决策层（故事 1）→ 记录与分组层（故事 2）→ 轨迹归因层（故事 3），每层都讲「原来缺什么、我怎么设计、测试怎么验证、边界是什么」。
3. **主动收口边界**：真实隔离 runner、外部许可基准本地副本比对、自适应行为审计、held-out 独立指标、完成验证误判、语义嵌入污染检查仍是未实现项；面试时主动说，比被追问出来更可信。
4. **与已有卡片配合**：成本口径、数据污染、RCT、基准避坑见 `interview-qa-pack.md`；简历口径见 `resume-gap-interview.md`；长程指标与轨迹规则见 `long-horizon-eval-metrics.md`、`trajectory-event-rules.md`。
