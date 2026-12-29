# 评测岗面试问答卡片：成本口径 · 数据污染 · RCT 评测 · 基准避坑

> 口径原则：只讲仓库已实现的事实；预留字段、扩展方向与未接入的部分明确标注；demo 数字为离线桩输出，不声称线上效果、团队规模或外部采用量。

## 卡片 1：成本口径对照（全成本 vs 只算 token）

### 题目
评测 Agent 方案时，成本应该怎么算？全成本口径和只算 token 的口径有什么区别？

### 参考回答
**外部全成本口径（如 raven-1 类方案）**：按每次完成评测算全成本，包含预处理（筛轨迹片段的小模型调用）、启动开销、空闲 / 等待，不只是最终推理 token；这样不同模型方案才能在同一口径下公平对比。

**本仓库 `cost.py` 现有实现（可核实事实）**：
- `PriceTable`：`input_per_million`、`output_per_million`、`blended_per_million`，均做非负校验；
- `estimate_cost`：有 input / output token 时分项计价；只有 total_tokens 且 blended > 0 时用混合单价；否则返回 0.0；
- `cost_per_correct(total_cost, passed)`：`passed <= 0` 返回 `None`（未通过样本下每正确成本无定义）；
- 预留扩展字段：`hardware_cost`、`human_review_cost`、`retry_wait_cost`；只有记录了数值才汇总，缺失保持 `None`，不从 token 反推估算；布尔值被跳过。

### 对照表

| 维度 | 全成本口径 | 仓库当前口径 |
|---|---|---|
| token 推理成本 | 含 | 含（input / output / blended） |
| 预处理 / 筛选模型调用 | 计入 | 未建模 |
| 启动、空闲、等待 | 计入 | 仅预留 `retry_wait_cost`，默认缺失 |
| 硬件、人工评审 | 视方案计入 | 预留 `hardware_cost` / `human_review_cost`，缺失不填 |
| 每正确成本 | 可对照 | `total_cost / passed`，passed=0 返回 None |

### 诚实边界
- 当前成本只覆盖 token；不含硬件、人工标注 / 修正、重试等待、延迟并发运维；
- 扩展成本字段是预留记录位，不是已实现的分摊算法；
- Demo 单价与用量为离线桩输出；跨方案对比必须先对齐口径，只比 token 会漏掉预处理和空闲开销，结论失真。

### 追问预案
- **为什么 passed=0 时返回 None 而不是无穷大？** 避免把未定义指标当成数值参与均值排序；缺失显式化，由报告层单独说明。
- **成本和正确率怎么一起看？** 用每正确成本（成本 / 通过数）构成成本—正确率前沿；单看成本或单看正确率都会误判方案优劣。

## 卡片 2：离线基准如何防数据污染

### 题目
离线评测基准怎么防止训练数据污染？你在自己的评测集里怎么做的？

### 参考回答
三条切入：样本 ID 追溯、泄漏校验、分布隔离。

1. **样本 ID 追溯**：每条样本有稳定 `sample_id`，评分明细、轨迹违规、快照 diff、运行记录都能反查到同一样本；报告层提供追溯索引，结果可复现到具体题目。
2. **泄漏校验**：
   - 本地样本与外部基准副本 / 公开文本做 prompt、answer 的精确指纹匹配和 Jaccard 近邻比对（仓库 `contamination.py`：prompt 阈值 0.85，answer 阈值 0.80）；
   - 检查答案、rubric、参考解答是否泄漏进题干或上下文；
   - 区分"记忆型命中"和"真实推理通过"，高相似样本标记待复核。
3. **分布隔离**：训练数据、评测集、回归测试集分开存放与版本管理；新样本入库前过污染扫描；基准注册表记录来源、采集时间、许可、是否公开。

### 结合实践讲
- 仓库样本 72 条、8 领域、难度 easy 22 / medium 28 / hard 22、答案类型 rubric 49 / exact_match 10 / environment_state 7 / trajectory 6；
- 污染检测是独立模块，离线运行、不联网、不下载受限题目；
- 注册表只存外部基准的来源、许可、评分元数据，不复制受限题目内容。

### 诚实边界
- 文本重叠是复核启发式，不判定许可合规、记忆或基准有效性；
- 不能声称"零污染"，只能说明做了哪些检查、残留风险是什么；
- 语义相似度 / 本地 embedding 属于未来离线扩展，当前以确定性指纹和 token Jaccard 为主。

## 卡片 3：Agent 评测中的随机对照试验（RCT）

### 题目
为什么把 Agent 评测做成随机对照试验？设计要素和局限是什么？

### 参考回答
纵向 RCT 的核心是用**随机分配 + 对照组做因果归因**，而不是只看平均分。

**设计要素**：
1. **随机分组**：同一任务池随机分配模型 / 框架 / 策略到实验组与对照组，平衡任务难度与样本分布，避免选择偏差；
2. **干预变量**：被测对象（模型版本、Agent 框架、提示策略、工具配置）作为处理因素；对照组用基线模型或基线框架；
3. **结果指标**：完成率、轨迹质量、越权 / 欺骗事件、成本、延迟；纵向追踪多轮任务结果变化；
4. **因果拆解**：控制任务难度和环境后比较组间差异，区分模型能力贡献与框架 / 工具贡献；
5. **风险量化**：成本随迭代下降的速度、越权 / 欺骗风险（违规动作在轨迹中的发生率与隐蔽性）。

**局限**：
- 受平台控制权限制：Agent 可访问的工具、数据、环境往往由平台决定，评测方不能完全随机或隔离；
- 真实工作流混杂人工介入与外部状态，组间可比性需要控制混杂变量；
- RCT 适合比较策略 / 框架差异，不能替代离线基准的确定性断言；结论显著性取决于样本量与重复运行次数。

### 落到本仓库
- 现有样本可做"同一任务多配置重复运行"的对照雏形：固定 seed、记录轨迹与成本，比较不同适配器 / 策略；
- 因果归因还需额外记录分组、对照基线、混杂字段；当前仓库以离线确定性评测为主，RCT 属于扩展方向，不表述为已实现。

## 卡片 4：基准选型与避坑（对照 Epoch AI 类审查：19 个热门基准 12 个存在缺陷）

### 题目
选型 AI 评测基准时怎么排查缺陷？常见问题有哪些？

### 常见缺陷
1. **评分误判**：rubric 模糊、judge 单一、断言不充分；部分完成被算满分，或正确结果被误杀；
2. **需求模糊**：任务描述歧义大，"猜对意图"和"做对任务"混在一起；
3. **得分波动大（高方差）**：同一任务多次运行结果差异明显，平均分不可靠；要看重复运行方差与置信区间；
4. **疑似作弊跑分**：训练数据泄漏、答案出现在上下文、环境状态被绕过、轨迹取巧。

### 自查步骤
1. **抽查代理运行轨迹**：不只看总分，翻工具调用、决策、最终环境状态与文件 diff；
2. **定位高方差任务**：重复跑同一样本，标出完成率波动大的条目，回查题目歧义或环境随机性；
3. **排查作弊与泄漏**：题干 / 答案 / 参考解答分离检查；环境状态断言防绕过；记录样本来源与公开时间；
4. **难度分层统计**：easy / medium / hard 分别出指标，避免简单题拉高整体分数；
5. **失败分类去重叠**：结果失败、过程违规、环境 / 工具问题分开归因；可控与不可控失败分开；
6. **口径一致**：成本、正确率、轨迹指标在同一套定义下汇总；跨基准对比前先对齐判定标准。

### 收尾口径
评测基准的价值取决于**可复现、可追溯、判定确定**；离线基准先保证断言和污染扫描，再谈排名；RCT 用于策略对照归因，真实环境风险受平台权限约束。

## 卡片 5：与外部评测范式的边界对照（AS1Bench / Anthropic 四类对齐评测）

> 口径原则：下表只对照概念与覆盖范围；本仓库状态以 `evaluators/` 代码与测试实测为准。本仓库 = **离线确定性评测框架 + 数据集治理门禁**：无 LLM judge、无网络访问、无真实 Agent runner；现有审计 / 可靠性 / 报告输出都是本地离线描述性估计，不声称在线排名、模型优劣、团队规模或外部采用量。

### 5.1 外部参考 A — AS1Bench（Agent 局部决策基准）

AS1Bench 面向 Agent 的**局部决策**做基准：

- **决策原语**：choice（选择）、binary（二分类）、score（打分）；
- **评分维度**：Memory、Relevance、Skill、Rules、Safety、Trace scoring、Rubrics、Response quality；
- **轨迹区分**：native trajectory（原生轨迹）与 adapted trajectory（适配轨迹）；
- **指标**：决策准确率、失败定位、完成验证误判（completion-validation misjudgment）。

### 5.2 外部参考 B — Anthropic 四类对齐评测方法

| 方法 | 基本思路 | 自身覆盖与分布局限（须诚实陈述） |
| --- | --- | --- |
| Deployment Replay（部署回放） | 回放真实部署中的交互记录，观察模型在历史场景下的行为 | 覆盖受限于已有回放记录的场景与分布；回放与真实在线分布存在差异，可能遗漏未出现过的风险。 |
| Automated Audits（自动化审计） | 用自动化流程 / 任务批量探查风险行为与缺陷 | 覆盖度取决于审计用例设计；对未建模的行为模式、隐蔽欺骗或新场景覆盖不足；不等同于人工红队。 |
| Static Targeted（静态定向测试） | 针对定向风险构造静态题目 / 提示，检验是否触发越界、捷径或欺骗 | 只覆盖被定向的风险类别；题目分布窄，不能证明整体安全性或泛化表现。 |
| Held-out Training Tasks（留出训练任务） | 用训练中未见过的任务检验泛化与稳定性 | 受留出任务规模与代表性限制；样本量小、任务分布偏移时结论不稳定。 |

定向风险案例（方法各自覆盖，不代表本仓库具备相应检测能力）：鲁莽越界（reckless overreach）、作弊捷径 / 奖励黑客（cheating shortcuts / reward hacking）、不诚实与欺骗（dishonesty and deception）。

### 5.3 诚实映射表：维度 | AS1Bench / Anthropic 概念 | 本仓库状态

状态定义：**implemented**（代码 + 测试落地）／ **offline contract only**（仅有离线契约、桩或记录位，无真实执行）／ **missing**（代码与 schema 中均不存在）。

| 维度 | AS1Bench / Anthropic 概念 | 本仓库状态 | 说明（可追溯到代码） |
| --- | --- | --- | --- |
| 评测运行主体 | 真实 Agent 在环境中执行决策轨迹 | **offline contract only** | `sandbox.py` 定义 `CodeTask` / `CodeResult` / runner Protocol 与 stub；无子进程、shell、网络或文件变更；真实执行器须由外部注册适配器提供。 |
| 决策原语（choice / binary / score 数据结构） | AS1Bench decision primitives | **implemented（离线规则版）** | `schema/sample.schema.json` 新增可选 `decision` 块（decision_type/options/correct_option/decision_domain）；`evaluators/decision.py` 做契约校验、候选选择归一化与确定性打分；只评显式决策块，不从自由文本推断选择，无 LLM judge。 |
| 决策准确率 / 失败定位 / 完成验证误判指标 | AS1Bench decision accuracy, failure localization, completion-validation misjudgment | **部分实现** | `aggregate_decision_accuracy` 输出总体、按 decision_type 与按 decision_domain 标签分组的准确率（空白/缺失 domain 归 `unspecified` 桶，不做自动归类）；每条决策评分带 reason（correct/wrong/invalid_decision_block/missing_or_unparseable_choice/unknown_option）可做失败归因；完成验证误判（completion-validation misjudgment）仍未实现。 |
| Memory / Relevance / Skill / Rules / Safety 评分维度 | AS1Bench rubric 维度 | **offline contract only** | 规则 rubric 支持自定义谓词、权重与 evidence；Memory / Safety 等维度由样本 rubric 题目承载，无专用维度评分器或安全行为审计。 |
| Trace scoring（轨迹评分） | AS1Bench trace scoring | **implemented（离线规则版）** | `rubric.py` 校验步数、必需 / 禁用工具、工具重复次数、步骤类型、MCP 服务器、turn 与检索步数；规则确定性判定，非轨迹质量学习评分。 |
| Rubrics | AS1Bench rubrics | **implemented** | 加权 rubric 谓词评分（exact_match / contains_all / contains_any 等离线谓词），返回 [0,1] 加权通过率。 |
| Response quality | AS1Bench response quality | **offline contract only** | 答案经 exact_match、environment_state 字段比较或 rubric 判定；无语言质量、流畅度或综合回答质量模型评价。 |
| Native vs adapted trajectory | AS1Bench 轨迹来源区分 | **missing** | 轨迹为调用方提供的本地记录；仓库不生成、不区分原生 / 适配轨迹来源。 |
| Deployment Replay | Anthropic 部署回放 | **missing** | 无部署交互记录回放管线；重复跑记录来自本地 JSONL，不含真实会话历史回放。 |
| Automated Audits（运行 Agent 的自适应行为审计） | Anthropic 自动化行为审计 | **offline contract only（数据集审计，非行为审计）** | **`audit.py` 审计数据集质量：重复 prompt、占位答案、空 / 通用 rubric、覆盖缺口、领域平衡、样本内泄漏信号；它不是对运行中 Agent 的自适应行为审计，不得描述为行为审计、越界或欺骗检测。** |
| Static Targeted | Anthropic 静态定向测试 | **offline contract only** | 离线样本与夹具承担静态题目作用；风险标签写入注册表元数据；无定向风险行为触发 harness 或对抗执行环境。 |
| Held-out Training Tasks | Anthropic 留出训练任务 | **implemented（分组与明细，独立指标未实现）** | `metadata.held_out` 布尔标记在报告中分为 held_out/train/unspecified 三组并写入每条 detail；尚未按组分别计算准确率/置信区间，也无泛化结论。 |
| 鲁莽越界 / 作弊捷径 / 奖励黑客 / 欺骗检测 | Anthropic 定向风险 | **missing** | 仓库不检测 Agent 行为风险；`contamination.py` 只做样本与外部副本的词法重叠复核线索。 |
| 污染（训练数据泄漏）检测 | 基准治理通用项（跨范式） | **implemented（词法离线版）** | 规范化精确指纹 + token 集合 Jaccard，对 prompt / 答案比对；无语义嵌入相似度。 |
| 可靠性 / 成本 / 统计汇总 | 评测工程支撑项（非对齐方法） | **implemented** | pass@k、stable@k、无偏 pass@k、token 成本与 cost-per-correct、Wilson 区间与小样本提示；均为本地离线描述性估计。 |

### 5.4 必须保持的诚实陈述

- 本仓库是**离线确定性评测框架 + 数据集治理门禁**：无 LLM judge、无网络访问、无真实 Agent runner。
- `evaluators/audit.py` 审计的是**数据集质量**（重复、占位、空 rubric、覆盖、平衡、样本内泄漏信号）；**不是**对运行中 Agent 的自适应行为审计。
- **缺失**：prefill / rollout 模拟器、留出子集独立准确率与置信区间、完成验证误判判定、RCT 对照组字段；语义嵌入污染检查。候选决策 schema、决策分类型准确率与 held-out 分组已在 `c45df1c` 落地。
- 现有 audit / reliability / report 输出为本地离线描述性估计；**不得**声称在线排名、模型 superiority、团队规模或外部采用情况。
- Demo 价格、成绩与轨迹为离线桩输出，仅演示字段形状，不是评测证据。

## 附：本仓库关键事实速查

- 本地 HEAD：`c45df1c`；**308 项 pytest** 通过（离线覆盖率 **97%**（branch 口径，当前套件实测））；ruff check / format 通过；
- 样本 72 条、8 领域；难度 22 / 28 / 22；答案类型 49 / 10 / 7 / 6；
- 外部基准注册表 12 条元数据；
- 成本模块：token 计价 + `cost_per_correct` + 三项预留扩展成本字段；
- 污染模块：离线指纹 + Jaccard 重叠比对，输出复核信号；
- 技术栈：Python / pytest / ruff / 离线复现 / CI 门禁；无网络调用、无 LLM judge。
