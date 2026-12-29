# 求职材料：agi-eval-bench 项目（简历 Bullet · 差距对照表 · 面试问答）

> 本文档面向 AI 测试、大模型评测、Agent 评测、AI 应用开发岗位，基于仓库 `agi-eval-bench` 的本地离线事实整理。所有数字均来自本地离线运行结果；离线桩输出不代表真实模型表现。计划项在落地前不作为已实现能力引用。

## 0. 求职者画像（投递材料抬头参考）

- 姓名：刘某；GitHub：aidless（Liu Zewen）
- 学历：软件工程专升本；2026 年 7 月毕业
- 目标城市：杭州、上海；不再优先考虑泰安岗位
- 目标方向：AI 测试、大模型评测、Agent 评测、AI 应用开发
- 项目定位：个人离线 LLM / Agent 评测项目 `agi-eval-bench`；Python ≥3.10，运行时仅标准库；dev 依赖 pytest、ruff、pytest-cov、mypy

---

## 1. 简历项目 Bullet

### 1.1 项目条目（建议写法，4–6 条）

**项目名称：agi-eval-bench —— 离线、确定性、无 LLM judge 的 LLM / Agent 评测基准骨架（个人项目）**

- **离线评测管线搭建**：独立设计面向 LLM / Agent 的本地评测骨架，覆盖样本 schema 校验、规则 rubric 评分、轨迹检查、可靠性与成本汇总、样本审计与 CLI 离线报告全链路；内置 72 条 JSONL 样本，覆盖 8 个领域、4 类答案类型（rubric 49 / exact_match 10 / environment_state 7 / trajectory 6），由构建脚本可复现生成。
- **规则评分与轨迹归因**：实现加权 rubric 评分（每条检查含 id、非负 weight、predicate、evidence，输出 [0,1] 加权通过率）；exact_match 经确定性归一化后匹配；environment_state 输出缺失 / 不匹配 / 多余字段明细与前后状态快照 diff；轨迹检查覆盖步数、必需 / 禁用工具、重复调用、检索步数与必需 MCP 服务器，违规结果带步骤索引归因。
- **候选决策评分与留出分组**：为 choice/binary/score 决策样本实现可选 decision 块契约校验、候选选择归一化与确定性打分，输出总体及按决策类型的准确率，错误按 invalid/missing/unknown/wrong 归因；报告按 held_out/train/unspecified 分组并写入每条明细，缺失标记不默认归入训练集。
- **可靠性与统计指标**：实现 pass@1 / pass@k / stable@k 与无偏 pass@k 估计器；离线统计模块输出 pass rate、Wilson 置信区间、跨模型对比汇总与小样本（阈值 30）提示；重复跑记录先过字段 schema 校验再进入可靠性汇总，运行记录字段契约见 `schema/run_record.schema.json`。
- **数据集质量与污染治理**：实现重复 prompt / 近重复、占位答案、空或通用 rubric、覆盖缺口、领域平衡、答案泄漏、held-out 标记等离线审计；污染比对采用 prompt 与答案的规范化精确匹配 + token 集合 Jaccard 近重复；注册表收录 12 条外部基准元数据（provenance / license / scoring / risk），不复制受限基准原题。
- **成本口径与质量门禁**：基于 token 计数汇总总成本与 cost-per-correct（硬件成本、人工复核成本、重试等待成本为预留字段，缺失为 None，不从 token 成本估算）；305 项 pytest 覆盖各评分模块、轨迹、报告追溯索引、CLI 端到端与契约边界；CI 配置 ruff lint / format 检查与 pytest + 离线报告 smoke 门禁。

### 1.2 简历表述诚实备注（不写入 bullet 数字，随项目说明或面试口径保留）

- **个人项目**：无线上服务、无团队规模、无外部采用量数据；简历不写团队协作人数、上线指标或客户 / 用户规模。
- **桩输出口径**：demo 中的成本、token、轨迹与模型成绩均为离线桩输出（接线夹具），仅用于跑通评分、轨迹、失败类别与成本汇总链路，不是任何真实模型的评测证据；引用演示报告时必须标注为桩输出。
- **Docker 边界**：Dockerfile 是最小本地测试运行镜像；编写环境无 Docker daemon，镜像未在本机构建或运行；它不构成生产级隔离、服务部署或线上运行证据。
- **成本口径边界**：当前成本只覆盖 token；推理硬件、人工复核、重试等待为预留字段，不依据 token 成本反推估算。
- **仓库内容边界**：不含真实模型权重、训练数据或在线检索；无线上模型跑分。
- **计划项边界**：真实 runner 适配器、真实公开基准副本全量污染比对、长程轨迹稳定性、评分流程配置化等 roadmap 计划项，在落地前不表述为已实现能力。

---

## 2. 岗位要求 —— 项目模块 / 证据 —— 现状差距 —— 投递前确认对照表

| 岗位要求维度 | 对应项目模块 / 证据 | 现状差距（如实记录） | 投递前需确认或补强 |
| --- | --- | --- | --- |
| Python / pytest 测试开发 | Python ≥3.10，运行时仅标准库；305 项 pytest，覆盖 loader、registry、rubric、grading、轨迹、报告追溯索引、CLI 端到端、审计、可靠性、成本、离线统计、沙箱契约、适配器、多模态夹具与 schema 一致性；pytest-cov 离线覆盖率报告 | 个人项目，未在团队协作 CI 流程中实践；无生产代码测试经验；覆盖率只输出报告，未设置 `fail_under` 硬性下限；mypy 为本地可选类型检查，未配置为 CI 步骤 | 确认岗位对 pytest 夹具设计、测试分层、覆盖率阈值的要求；本地跑通 mypy 全量并补强类型标注；准备讲清单元测试、契约测试、CLI smoke 测试的分工 |
| LLM 评测指标与 rubric 评分 | 加权 rubric（id / weight / predicate / evidence，[0,1] 加权通过率）；exact_match 确定性归一化匹配；environment_state 字段明细与快照 diff；空 expected 的 rubric 检查会被审计拦截 | 评分全部为规则确定性判定，未使用 LLM judge，也未实践裁判模型偏差校准；rubric 基于合成样本设计，未经真实业务任务标注打磨 | 了解 LLM judge 的常见偏差与替代校验思路；准备说明规则评分的适用边界（可判定任务 vs 开放生成任务） |
| Agent 轨迹评测 | 轨迹要求校验最少 / 最多步数、必需工具、禁用工具、单工具最大重复调用、步骤类型（action / retrieval / mcp / turn）、必需 MCP 服务器、turn 数量与检索步数；违规带步骤索引归因；失败恢复与重复工具调用检测 | 轨迹样本仅 6 条；完整长程轨迹状态链归因尚未落地（step_index 仅把单条快照关联到已记录轨迹中的某一步）；未接入真实 Agent 运行轨迹 | 准备讲清轨迹校验维度与归因粒度；了解主流 Agent benchmark（如 AgentBench）的轨迹记录口径；梳理轨迹类失败的定位路径 |
| RAG / MCP 评测意识 | 轨迹步骤类型含 retrieval（RAG 检索步数下限）与 mcp（必需 MCP 服务器校验）；注册表含本地 RAG 样本条目；groundedness 领域样本 | 未实现检索质量指标（召回、相关性、引用正确率等）；RAG 评测只覆盖轨迹层面是否发生检索，不评估检索内容质量；无真实 RAG 系统对接经验 | 补充 RAG 评测常见指标（上下文召回、答案忠实度、引用一致性）概念；确认岗位是否要求向量检索、知识库或 MCP 服务开发经验 |
| 数据集质量与污染治理 | audit 模块：精确重复 prompt、近重复 prompt、占位答案、空 / 通用 rubric、cost_profile 缺失、覆盖缺口、领域平衡、重复答案、答案泄漏、非法 held-out 标记；contamination 模块：prompt 与答案的规范化精确匹配 + token 集合 Jaccard 近重复；12 条注册表元数据；本地离线审计 error = 0、warning = 0 | 尚未在真实公开基准本地副本上跑全量污染比对；样本为合成离线夹具，不代表真实任务分布；重叠结果只是人工复核线索，不构成许可合规、记忆化或基准有效性的法律判定 | 了解基准污染（contamination）常见检测手段；准备讲清许可边界（受限基准题目不进入 `data/` 或 `registry/`）；确认岗位是否要求数据集标注或治理经验 |
| 可靠性统计（pass@k / 置信区间 / 小样本） | reliability：pass@1 / pass@k / stable@k 与无偏 pass@k 估计器（1 − C(n−c, k)/C(n, k)，Chen et al. 2021）；stats：pass rate、Wilson 置信区间、跨模型对比、样本量阈值 30 的小样本提示；runs 记录先过 schema 类型校验 | 仓库不附带真实模型的多次运行结果；置信区间是离线描述性估计，不代表线上稳定性；未实践 A/B 评测或统计显著性检验 | 准备解释 pass@k 的抽样口径与无偏估计器公式；理解二项比例区间宽度与样本量关系；了解小样本场景下结论应附加的限制表述 |
| 成本分析 | PriceTable 保存输入 / 输出 / 混合单价（每百万 token）；estimate_cost 按 token 估算单次运行；summarize_cost 输出总成本、单次平均成本、通过次数与 cost-per-correct；报告汇总平均输入 / 输出 token 与平均工具调用数；预留 hardware_cost / human_review_cost / retry_wait_cost 字段，缺失为 None | 成本只基于 token 计数，不含推理硬件、人工标注、重试等待时间成本；demo 单价与用量为桩输出；未做真实模型价格测算；未分析延迟、并发等运维成本 | 准备讲清 cost-per-correct（总成本 / 成功次数）的含义与局限；了解推理成本构成（token、延迟、算力）；确认岗位是否要求成本报表或预算测算经验 |
| CI 与质量门禁 | GitHub Actions：lint job 运行 `ruff check` 与 `ruff format --check`；test job 安装 dev extras 后运行 pytest 与 pytest-cov 离线覆盖率，再跑离线报告与审计报告 smoke；CLI 参数与 README 命令一致性有专门测试 | mypy 未配置为 CI 步骤；覆盖率目前只出报告、无硬性下限；个人仓库无分支保护、代码评审等多人协作门禁实践 | 确认岗位 CI 工具链（GitHub Actions / GitLab CI / Jenkins 等）；可在本地补齐 mypy 通过记录与覆盖率阈值的决策说明；准备讲清门禁分层（lint、test、smoke） |
| 沙箱与执行隔离 | sandbox.py 定义 CodeTask、CodeResult、runner Protocol、RunnerCapabilities、RunnerFactory 与状态机；classify_failure 归一失败类别；validate_result 校验状态与类别一致性；StubCodeSandboxRunner 固定返回 `unexecuted`；离线 fake 适配器覆盖注册、能力元数据与类别映射测试 | stub 不执行任何候选代码，不启动子进程 / shell、不发起网络调用、不修改文件系统；超时、内存、文件系统与网络隔离必须由单独注册的 runner 适配器在隔离环境中实现；仓库内无真实执行器，隔离能力未经运行时实测 | 了解容器、microvm、进程隔离的常见手段与边界；准备讲清契约定义与隔离实现分离的设计；确认岗位是否要求代码执行环境搭建经验 |
| Docker / 部署运维 | Dockerfile 将源码与 dev 依赖装入干净 Python 环境，默认命令运行 pytest；.dockerignore 排除缓存、报告与版本目录 | 编写环境无 Docker daemon，镜像未在本机构建或运行，无构建日志、镜像体积或容器内测试证据；镜像不暴露端口、不启动服务、无生产级隔离、无资源限制与密钥管理；未实践服务部署、监控与线上运维 | 在具备 Docker 的环境中实测 build / run 并留存日志证据；了解基础镜像选择、非 root 用户、资源限制等概念；确认岗位是否要求部署运维，或以评测工具开发为主 |
| 真实模型接入 | CLI 支持 `--model-version`、`--vcs-commit` 元数据记录；runs.py 从本地 JSONL 分组加载重复跑记录；demo 桩输出已跑通完整评分与汇总链路 | 仓库不含模型权重、训练数据或在线检索；未接入任何真实模型 API 或本地推理；无线上模型跑分；报告数字来自桩输出或本地夹具 | 准备说明接入路径（模型输出 → 本地 runs JSONL → 评分 / 可靠性 / 成本汇总）；了解主流模型 API 调用与输出处理；确认岗位是否要求模型调用、Prompt 工程或推理服务对接经验 |
| 文档与沟通 | README 说明架构、口径与边界；docs/ 含 interview-notes、optimization-roadmap、container-boundary、runner-adapter-boundary、contamination-boundary、troubleshooting-cases 等；CHANGELOG 维护版本与变更记录；CLI / README 参数一致性测试防止文档与实现脱节 | 个人项目，无面向团队或业务方的评测结论汇报经验；文档为技术说明，未做产品化评测报告或结论解读 | 准备一段口头项目讲解（背景 → 设计约束 → 模块 → 指标 → 边界 → 不足 → 下一步）；练习把评测指标与结论讲给非技术听众；整理 GitHub 仓库描述与 README 首页口径 |

---

## 3. 高频面试问答（16 组）

### Q1. 先做个自我介绍，并一句话介绍这个项目

**回答要点：**

- 自我介绍：刘某，软件工程专升本，2026 年 7 月毕业，目标方向是 AI 测试 / 大模型评测 / Agent 评测，意向城市杭州、上海。
- 项目一句话：这是一套离线、确定性、无 LLM judge 的 LLM / Agent 评测基准骨架——样本 schema、外部基准注册表、规则 rubric、轨迹检查、可靠性与成本汇总、样本审计和 CLI 报告，配合 pytest 门禁与 CI smoke 流程。
- 补充口径：项目是个人独立完成；所有运行结果来自本地离线环境，不接入在线模型。

**诚实口径提醒：** 不要把项目说成在线评测平台，也不要提团队规模、服务流量或外部采用数据。

### Q2. 为什么不用 LLM 当 judge？

**回答要点：**

- 项目的设计约束是离线可控、结果可复现：评分逻辑是纯函数、确定性输出，不依赖网络，也不受裁判模型自身版本波动影响。
- 规则 rubric 用可判定的 predicate（如 exact_match、contains_all、contains_any）给出明确评分依据，每条检查带 evidence，便于回溯是哪一条检查通过或未通过。
- 避免裁判模型偏差：LLM judge 自身的偏好、长度偏置和版本漂移会污染评测结论；在规则可以判定的任务上，规则评分更稳定。

**诚实口径提醒：** 项目不否定 LLM judge 的价值；开放生成类任务往往需要模型辅助评分，当前选择是由项目离线、可复现的约束决定的，不代表规则评分适合全部评测场景。

### Q3. rubric 怎么保证可判定、不模糊？

**回答要点：**

- 每条 rubric 检查包含 id、非负 weight、predicate 与 evidence；score_rubric 返回 [0,1] 的加权通过率。
- predicate 限定为可离线判定的类型；期望答案为空的检查会被 audit 模块拦截（空 rubric 属于 warning 级问题），避免出现无法判定的评分项。
- 评分输入先经过 textnorm / normalize 的确定性归一化（文本、数字、列表规范化），减少写法差异带来的误判。

**诚实口径提醒：** rubric 的判定质量依赖样本设计；当前样本是合成离线夹具，rubric 尚未经过真实业务标注流程打磨。

### Q4. Agent 轨迹评测具体怎么做？

**回答要点：**

- 轨迹要求在样本的 trajectory_requirements 中声明：最少 / 最多步数、必需工具、禁用工具、单工具最大重复调用、必需步骤类型（action / retrieval / mcp / turn）、必需 MCP 服务器、turn 数量、最少检索步数。
- 校验结果按违规类型归类：步数不符、缺必需工具、使用禁用工具、工具重复调用、缺必需 MCP 服务器、检索步数不足等；每条违规带步骤索引（step_index）归因。
- 配合 environment_state 的字段明细与前后快照 diff，可把状态变化定位到具体字段；报告层汇总轨迹违规类型与失败类别。

**诚实口径提醒：** 轨迹样本目前 6 条；step_index 只把单条快照关联到轨迹中的某一步，完整长程轨迹状态链归因是后续计划，当前不声称已经完成。

### Q5. pass@k 是什么？项目里的无偏估计器怎么实现？

**回答要点：**

- pass@k 回答的是：同一题目独立跑 k 次，至少通过一次的概率。项目 reliability 模块汇总 pass@1、pass@k、stable@k。
- 无偏 pass@k 估计器采用 Chen et al. 2021 的公式：1 − C(n−c, k)/C(n, k)，其中 n 为该题运行次数、c 为通过次数、k 为抽样次数；模块同时保留原始统计与无偏估计结果。
- 重复跑记录先过 runs.py 的 schema 校验（passed 布尔、run 序号、token 与 elapsed_ms 数值、trajectory 列表类型），类型错误直接报错，缺省可选字段放行。

**诚实口径提醒：** 仓库不附带真实模型的多次运行结果；这些指标基于调用方提供的本地 JSONL 重复跑记录计算，离线输出不代表线上稳定性。

### Q6. Wilson 置信区间在这里起什么作用？小样本怎么处理？

**回答要点：**

- stats 模块输出 pass rate、Wilson score interval（二项比例的置信区间）和跨模型对比汇总；比较模型时，区间与点估计一起报告，避免只凭单点通过率下结论。
- 样本量阈值为 30：低于阈值的小样本场景，报告必须附带样本量提示；区间宽度只作为离线描述性参考。
- 统计过程纯 stdlib、确定性、无随机采样。

**诚实口径提醒：** 置信区间不代表线上稳定性结论；小样本下区间会很宽，不能把区间宽度解读为生产可靠性；项目也未实践 A/B 评测或显著性检验。

### Q7. cost-per-correct 是什么？有哪些局限？

**回答要点：**

- PriceTable 保存输入、输出及混合单价（每百万 token）；estimate_cost 按输入 / 输出 token 估算单次运行成本，只有总 token 时用混合单价兜底；summarize_cost 输出总成本、单次平均成本、通过次数和 cost-per-correct（总成本 / 成功次数）。
- 它把准确率和成本合成一个成本感知指标：横向比较模型时，不只看分数，也看单位正确答案花费的成本。报告同时汇总平均输入 token、平均输出 token 和平均工具调用数。

**诚实口径提醒：** 成本目前只覆盖 token；hardware_cost、human_review_cost、retry_wait_cost 是预留字段，缺失为 None，不从 token 成本估算；demo 的价格与用量是桩输出；真实使用时单价需替换为对应模型报价。

### Q8. 污染比对算法怎么设计？

**回答要点：**

- contamination.py 使用两类离线确定性信号：规范化后的 prompt 指纹精确匹配；token 集合 Jaccard 相似度近重复。两类信号分别对 prompt 和期望答案计算，阈值由审计参数传入（prompt-threshold、answer-threshold）。
- 比对对象是调用方传入的、许可允许的外部基准本地副本；注册表本身只保存 provenance、license、scoring、risk 元数据，不复制受限基准原题。
- 审计分两级：error（精确重复 prompt、与外部副本精确 prompt / 答案重叠，阻断）；warning（近重复、占位答案、覆盖缺口等）。

**诚实口径提醒：** 目前尚未在真实公开基准本地副本上跑全量比对；重叠结果只是人工复核线索，不构成许可合规、记忆化或基准有效性的法律判定；后续可在保持离线、无模型 judge 的前提下扩展本地 BM25 或本地嵌入召回。

### Q9. 代码沙箱的契约边界是什么？为什么 stub 不执行代码？

**回答要点：**

- sandbox.py 定义请求记录 CodeTask、结果记录 CodeResult、runner Protocol、RunnerCapabilities（语言、网络与文件系统隔离标志、超时 / 内存限制支持等元数据）和 RunnerFactory；classify_failure 把结果状态、stderr 与 metadata 提示归一到稳定失败类别，无法判定时回落 unknown；validate_result 校验状态与类别一致性。
- StubCodeSandboxRunner 固定返回 `unexecuted`：不执行候选代码、不启动子进程或 shell、不发起网络调用、不做文件系统变更。
- 超时、内存、文件系统与网络隔离必须由单独注册的容器 / microvm / 远程隔离 runner 适配器在自己的受控环境中实现；离线模块只定义请求 / 结果形状、状态机与类别映射，不模拟隔离保证。

**诚实口径提醒：** `unexecuted` 的 stub 结果不能被统计成候选代码的运行时错误、超时或内存失败；fake 适配器只返回固定结果，不证明运行时隔离已经生效。

### Q10. 桩输出和真实评测有什么区别？

**回答要点：**

- demo.py 返回确定性的 (answers, traces, failures, runs) 桩输出，配合占位价格表；作用是在无外部依赖时验证评分管线接线、聚合逻辑、失败类别归类和成本 / 用量汇总是否正确。
- 真实评测结论必须在接入模型输出后，由本地离线运行记录产生；demo 中的成绩、区间、成本、token 与轨迹数字只说明报告字段形状。

**诚实口径提醒：** README 报告片段里的模型成绩与区间是示意桩数据，不能作为模型能力证据；仓库不含真实模型权重、训练数据或在线检索，也没有线上模型跑分。

### Q11. 项目目前的不足有哪些？

**回答要点：**

- 未接入真实模型，没有真实模型跑分；仓库内不附带多次运行记录。
- 沙箱只有契约和 stub，真实执行隔离尚未落地；污染比对尚未在真实公开基准副本上跑全量；长程轨迹复跑与稳定性指标未实现；提示构造与评分聚合方式尚未配置化。
- 样本规模 72 条、为合成夹具，不代表真实任务分布；覆盖率无硬性下限阈值，mypy 未进入 CI。

**诚实口径提醒：** 这些不足对应 roadmap 中的计划项；面试时按“当前未实现 + 下一步计划”表述，不要说成已有功能。

### Q12. 如果让你扩展接入真实模型，路线是什么？

**回答要点：**

- 保持离线评分层不变：模型输出与轨迹先落成本地 runs JSONL（字段遵循 runs.py schema：sample id、passed、run 序号、token、elapsed_ms、trajectory）。
- CLI 现有参数可承接模型版本与代码提交号（--model-version、--vcs-commit），报告元数据记录代码版本、样本集版本、来源、许可证、固定种子。
- 代码执行类题目再注册真实 runner 适配器，按 sandbox Protocol 实现隔离环境；外部基准副本在许可允许前提下由调用方传入，不进入仓库数据目录。

**诚实口径提醒：** 当前项目没有模型 API 对接代码；以上是基于现有模块分层的扩展方案，落地前不表述为已完成能力。

### Q13. 评测管线本身的测试是怎么设计的？

**回答要点：**

- 305 项 pytest 覆盖：loader 与注册表校验、rubric 评分、grading（environment_state 字段明细、快照对比与嵌套递归 diff）、轨迹校验、报告与 traceability 追溯索引、CLI 端到端与 CLI / README 参数一致性、审计与污染比对、可靠性、成本（含预留扩展字段）、离线统计、沙箱边界与适配器契约、多模态夹具与 schema 一致性。
- 测试使用本地合成夹具（如 external_benchmark_items.jsonl 覆盖精确重叠、近重复重叠与无关记录；media_resources.jsonl 只存资源描述符、不含媒体字节）。
- CI test job 运行 pytest 与 pytest-cov 离线覆盖率，再跑离线报告与审计报告两条 smoke 命令；lint job 运行 ruff check 与 format check。

**诚实口径提醒：** mypy 是 dev extras 中的本地可选类型检查，未配置为 CI 步骤；覆盖率当前只输出报告，未设硬性通过阈值。

### Q14. Dockerfile 在项目里承担什么角色？哪些不能承诺？

**回答要点：**

- Dockerfile 把已提交源码与 dev extras 装入干净 Python 环境，默认命令运行现有 pytest 门禁；目的是在可复现的干净环境中复现本地测试与 lint 门禁。
- 它不是生产部署：不暴露端口、不启动服务、不下载模型或基准题目；沙箱 stub 在容器内仍然是 stub。

**诚实口径提醒：** 编写本仓库的环境没有 Docker daemon，镜像未在本机构建或运行，没有容器内测试结果、构建日志或镜像体积记录；因此不能承诺生产级隔离、服务部署、线上运行或运维能力。容器内结果必须在具备 Docker 的环境中实测后才能引用。

### Q15. 数据集治理上做了哪些工作？边界在哪？

**回答要点：**

- 样本由 scripts/build_samples.py 可复现生成，重新生成的 samples.jsonl 与已提交版本逐字节一致；每条样本含 prompt、context、resources、expected、rubric、trajectory_requirements、metadata、cost_profile。
- audit 检查：精确 / 近重复 prompt、占位答案、空或通用 rubric、cost_profile 缺失、领域 / 难度覆盖缺口、重复 expected 答案、答案 token 近重复、exact_match 答案泄漏进自身 prompt、非法 held-out 标记；Review / trajectory 类任务指令中允许出现标签词，泄漏检查只针对 exact_match 答案，避免误判。
- 注册表 12 条记录覆盖 MMLU-Pro、GPQA Diamond、GSM8K、MATH、HumanEval、MBPP、SWE-bench Verified、AgentBench、IFEval、TruthfulQA、本地 RAG 样本、LongBench，只存元数据与风险标签。

**诚实口径提醒：** 本地审计 error = 0、warning = 0 只针对当前 72 条样本集，不能外推为公开基准覆盖充分；多模态条目只存资源描述符（本地路径、URI 或内容哈希），校验器不读取像素、音频或文档文本。

### Q16. 收尾：你有什么想问我们的？

**建议反问（按岗位方向选 2–3 个）：**

- 团队当前评测对象主要是对话模型、代码模型还是 Agent 产品？评测样本与标注由谁维护？
- 评测流程中规则评分、LLM judge、人工复核各自占什么比例？是否有评分一致性校准机制？
- 评测管线是否对接线上模型或推理服务？代码执行类题目使用什么隔离环境？
- 这个岗位日常产出是评测报告、评测工具框架，还是测试用例与回归门禁？对 Python 工程化和 CI 自动化的要求到什么程度？

**诚实口径提醒：** 反问前先听完团队口径；不要在面试中夸大项目在线运行、团队协作或部署运维经验。

---

## 附：事实基线（本地离线核对）

- 样本：72 条 JSONL；领域 8 个；难度 easy 22 / medium 28 / hard 22；答案类型 rubric 49 / exact_match 10 / environment_state 7 / trajectory 6。
- 注册表：12 条外部基准元数据记录；只存 provenance / license / scoring / risk，不复制受限原题。
- 测试：305 项 pytest；本地离线审计 error = 0、warning = 0。
- 运行时：Python ≥3.10，仅标准库；dev 依赖 pytest、ruff、pytest-cov、mypy。
- CI：lint（ruff check + ruff format --check）；test（pytest + pytest-cov + 离线报告 / 审计报告 smoke）；mypy 本地可选，未进入 CI。
