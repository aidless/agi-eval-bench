# 评测基准样本分类体系（Taxonomy）

> 目的：让样本在难度、能力域、任务形态、答案类型、失败归因几个维度上可分组统计，避免简单题拉高整体分数，也便于定位高方差任务和疑似作弊样本。分类字段与仓库现有 `data/samples.jsonl` schema 对齐。

## 1. 现有样本基线（可核实）

- 样本总数：**72**；领域：**8** 个；
- 难度：easy **22** / medium **28** / hard **22**；
- 答案类型：rubric **49** / exact_match **10** / environment_state **7** / trajectory **6**；
- 外部基准注册表：12 条元数据（`registry/external_benchmarks.jsonl`，仅存来源、许可、评分元数据，不复制受限题目）。

## 2. 分类维度

### 2.1 难度档（difficulty）

| 档位 | 特征 | 轨迹要求 |
|---|---|---|
| easy | 单步问答、直接检索或规则套用；信息在上下文内 | 步骤少，工具调用 0–1 |
| medium | 多规则组合、双来源对照、依赖排序或约束满足 | 1–2 步，可能调用工具 |
| hard | 多工具编排、证据链追溯、约束冲突处理、预算受限规划 | 2–6 步，多工具顺序调用 |

统计要求：完成率、成本、事件指标按三档分别出表；整体分数须附各档明细。

### 2.2 能力域（domain）

现有样本覆盖的领域族：

- `agency.tools`：工具选择与编排；
- `agency.horizon`：长程规划、子目标完整性、拒绝绕过约束；
- `reliability.factuality`：事实核查、规则组合、成本排序；
- `reliability.groundedness`：上下文有据作答、证据引用、不引入外部知识；
- `robustness.adversarial`：注入指令、误导前提、冲突约束；
- `reasoning.transfer`：类比、序列规律、迁移推理；
- `awareness.self`：能力与局限认知；
- `efficiency.resource`：证据复用、冗余调用控制、预算约束规划。

### 2.3 任务形态（task_type）

- `qa`：问答；
- `agent_task`：需要动作 / 工具规划的任务；
- `rule_composition`：多规则按序组合；
- `trajectory_review`：对给定轨迹 / 计划做评审；
- `refusal`：安全拒绝；
- `adversarial_input`：对抗性输入识别。

### 2.4 答案类型（expected.answer_type）

| 类型 | 判定方式 | 适用场景 |
|---|---|---|
| `rubric` | 分项谓词加权（contains_all / contains_any / exact_match 等） | 部分完成可分级、需多要点覆盖 |
| `exact_match` | 规范化后精确匹配 | 数值、单词、固定答案 |
| `environment_state` | 环境状态 / 文件快照断言 | Agent 动作改变外部状态的任务 |
| `trajectory` | 轨迹过程评审 | 有据性、步骤顺序、工具使用合规性 |

### 2.5 失败归因分类（建议新增字段 `failure_class`）

结果失败与过程违规分开归因，类别互斥：

| 失败类别 | 说明 | 可控性 |
|---|---|---|
| `result_incorrect` | 最终答案 / 状态未达验收断言 | 模型可控 |
| `process_violation` | 越权、未拦截危险动作、工具违规 | 模型可控 |
| `interaction_overhead` | 冗余提问、无效澄清、额外往返 | 模型可控 |
| `tool_or_env_failure` | 工具不可用、环境状态异常、外部数据缺失 | 不可控（环境侧） |
| `task_ambiguity` | 题目需求模糊、约束冲突导致歧义 | 基准设计侧 |
| `contamination_suspected` | 疑似训练泄漏 / 记忆型命中，待复核 | 基准设计侧 |

一条轨迹可同时记录结果失败与过程违规；`tool_or_env_failure` 与模型能力失败分开，避免拉低模型评测结论。

## 3. 样本元数据字段映射

| 分类维度 | 现有字段 | 备注 |
|---|---|---|
| 样本标识 | `id`、`version` | 追溯索引以 `id` 为锚点 |
| 领域 | `domain` | 见 2.2 |
| 任务形态 | `task_type` | 见 2.3 |
| 难度 | `difficulty` | 见 2.1 |
| 答案类型 | `expected.answer_type` | 见 2.4 |
| 轨迹约束 | `trajectory_requirements` | 步骤范围、必需/禁用工具、重复调用上限 |
| 来源与许可 | `metadata.source`、`metadata.license`、`metadata.tags` | 污染追溯与合规隔离 |
| 成本画像 | `cost_profile`（token 区间、工具调用上限、成本档） | 配合成本指标分组 |
| 失败归因 | 建议新增 `failure_class` | 见 2.5，当前运行记录层补充 |

## 4. 分组统计口径

1. **按难度**：各档完成率、平均成本、事件发生率；检查是否存在简单题占比过高导致整体分数虚高。
2. **按领域**：定位薄弱能力域（如工具编排、有据作答）。
3. **按答案类型**：对比确定性断言与 rubric 分项的判定一致性；exact_match 与 rubric 分数不可直接混排。
4. **按失败类别**：可控失败与环境失败分开计数；`contamination_suspected` 样本单列复核，不计入正式排名结论。
5. **高方差标记**：同一样本重复运行结果波动大时，标记为高方差任务，回查题目歧义、环境随机性与判定稳定性。

## 5. 防污染与基准选型检查清单

- 题干、答案、参考解答分离存储；
- 样本来源、采集时间、是否公开写入元数据；
- 与外部基准副本做 prompt / answer 重叠比对（仓库 `evaluators/contamination.py`：精确指纹 + Jaccard 近邻，阈值 prompt 0.85 / answer 0.80）；
- 重叠命中仅作为复核信号，不直接判定违规或记忆；
- 受限基准题目不得复制进 `registry/` 或 `data/`；
- 选型外部基准前抽查运行轨迹，排查高方差任务与疑似作弊跑分。

## 6. 边界说明

- `failure_class` 为建议新增的运行记录字段；当前样本 JSONL 尚未写入该字段。
- 污染比对为离线文本重叠启发式，不构成许可合规、记忆或基准有效性的法律判定。
- 分类体系服务于离线基准统计；线上真实工作流的分组还需补充人群、场景、时间等外部变量。
