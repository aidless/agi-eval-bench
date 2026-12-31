# agi-eval-bench：可审计的离线评测集

面向 LLM / Agent 评测的本地样本 schema、外部基准注册表、规则 rubric、轨迹检查和 pytest 门禁。全部评分逻辑离线、确定性、无 LLM judge、无网络访问；本仓库是**离线确定性评测框架 + 数据集治理门禁**，不含真实 Agent runner、在线排名或外部基准成绩。与外部决策基准（AS1Bench）及对齐评测方法（Anthropic 四类）的边界对照见 `docs/interview-qa-pack.md`。

## 架构概览

```
data/samples.jsonl ──► loader.py（枚举/字段校验，Sample 记录）
                            │
              ┌─────────────┼──────────────┐
              ▼             ▼              ▼
        rubric.py      grading.py    sandbox.py / multimodal.py
     加权 rubric 评分  exact_match /  离线契约（stub 不执行代码；
     轨迹步骤级检查    environment_state 资源描述符只存引用）
              └─────────────┼──────────────┘
                            ▼
                       report.py（答案分数、轨迹归因、可靠性、成本汇总）
                            │
              ┌─────────────┼──────────────┐
              ▼             ▼              ▼
         audit.py    contamination.py   reliability.py / cost.py
      重复/占位/覆盖/  许可允许的本地副本  pass@k、stable@k、价格与
      领域平衡审计      token 重叠比对      每元正确成本
                            ▼
                       cli.py（离线报告与审计 JSONL 入口）
```

- `loader.py` 只做结构与枚举校验；`rubric.py` / `grading.py` 是纯函数评分；`report.py` 汇总维度、归因和可靠性；`audit.py` / `contamination.py` 在报告之外独立运行；`sandbox.py`、`multimodal.py`、`adapters.py`、`benchmark_readers.py` 只定义离线契约与格式适配，不调用模型或网络。

## 当前版本包含

- **72 条离线 JSONL 样本**（`data/samples.jsonl`，由 `scripts/build_samples.py` 可复现生成），覆盖 8 个领域：推理迁移、groundedness、工具使用、长程规划、自我认知、对抗鲁棒性、事实一致性、效率资源；难度 easy 22 / medium 28 / hard 22；答案类型 rubric 49、exact_match 10、environment_state 7、trajectory 6；每条都有可判定答案、具体 rubric 和 cost_profile。
- **外部基准注册表**（`registry/external_benchmarks.jsonl`）：MMLU-Pro、GPQA Diamond、GSM8K、MATH、HumanEval、MBPP、SWE-bench Verified、AgentBench、IFEval、TruthfulQA、本地 RAG 样本、LongBench，仅记录 provenance / license / scoring / risk 元数据。
- **校验与评分**：样本 schema 校验（`evaluators/loader.py`）、注册表元数据校验（`evaluators/registry.py`）、规则 rubric 加权评分（`evaluators/rubric.py`）、`exact_match` 与 `environment_state` 离线评分（`evaluators/grading.py`，含缺失/不匹配/多余字段明细与前后状态快照对比辅助函数）、轨迹步骤/工具/重复调用与 RAG 检索 / MCP 调用 / 多轮 turn 检查、候选决策块（choice/binary/score）契约校验与分类型准确率（`evaluators/decision.py`）、held-out 样本分组、离线汇总报告（`evaluators/report.py`）、样本审计与外部污染比对（`evaluators/audit.py`、`evaluators/contamination.py`）。
- **解析可靠性**（`evaluators/parsing.py`）：JSON/JSONL 解析错误按语法、截断、编码、非对象、缺字段、类型错误、枚举越界、嵌套结构、重复 ID、样本 ID 不匹配等类别结构化；失败行保留文件路径、行号、列号、字段、样本 ID 与原始片段，不做静默跳过。CLI 报告输出 `parse_diagnostics`，决策契约失败输出 `uncertain` 并与可判定样本分开统计；文件名/路径关键词只生成低置信度线索，不能单独作为违规证据。
- **可靠性与成本**（`evaluators/reliability.py`、`evaluators/cost.py`）：pass@1 / pass@k / stable@k、无偏 pass@k 估计器、失败恢复、重复工具调用、token/耗时汇总，以及按输入/输出单价计算的总成本与每元正确成本；重复跑记录由 `evaluators/runs.py` 从本地 JSONL 分组加载，字段契约见 `schema/run_record.schema.json`（文档化 Schema，运行时仍为纯 Python 校验）；可靠性聚合附带小样本提示。
- **离线统计**（`evaluators/stats.py`）：pass rate、Wilson 置信区间、跨模型对比汇总与样本量提示；纯 stdlib、确定性、无随机采样，区间仅作为本地离线描述性估计。
- **归一化转换**（`transforms/normalize.py`、`evaluators/textnorm.py`）：文本、数字、列表规范化与确定性 token 重叠工具。
`tests/test_runs.py` 另含 schema↔校验器双向一致性测试：正向核对 schema 属性类型与 `_NUMERIC_KEYS`，反向对每个带类型/下界/minLength 约束的 schema 属性用违规值确认 `validate_run_record` 拒绝。

- **JSON Schema**（`schema/sample.schema.json`）描述样本结构；`tests/` 共 **309 项 pytest**（本地实测；离线覆盖率 **97%**（branch 口径），同一套件在 ASCII 路径副本上测得），覆盖 loader、registry、rubric、grading、轨迹、报告（含追溯索引与解析诊断）、CLI 端到端与参数一致性、审计、可靠性、成本（含预留扩展字段）、离线统计、沙箱边界与适配器契约、多模态夹具、schema 一致性与解析器专项错误分类。CI 的 lint job 运行 `ruff check` 与 `ruff format --check`（本地路径含全角中文/反斜杠时ruff 的 per-file-ignores 不匹配：**本机 ruff 0.17.0（`uv tool install ruff==0.17.0` 后）在原路径复测仍报 134 个 E501/RUF001**，同一命令在纯 ASCII 路径副本上 All checks passed / 74 files already formatted，CI 结果以 ASCII 副本为准）；test job 安装 dev extras 后运行 pytest 与 pytest-cov 离线覆盖率；`mypy` 属于 dev extras 中的本地可选类型检查，未配置为 CI 步骤。

## 目录

```
data/samples.jsonl                  72 条评测样本（scripts/build_samples.py 可复现生成）
registry/external_benchmarks.jsonl  外部基准 provenance / license / scoring / risk 标签
schema/sample.schema.json           样本 JSON Schema
evaluators/
  loader.py                         样本加载与枚举/字段校验
  parsing.py                        JSON/JSONL 错误分类、原始片段与解析诊断
  registry.py                       基准注册表加载与分组
  rubric.py                         加权 rubric 评分 + 轨迹检查（含步骤级归因）
  grading.py                        exact_match / environment_state 评分 + 状态快照对比
  runs.py                           重复跑记录分组与本地 JSONL 加载
  reliability.py                    pass@1/pass@k/stable@k、无偏 pass@k、失败恢复
  stats.py                          pass rate、Wilson 区间、跨模型对比与样本量提示
  cost.py                           输入/输出单价、总成本、每元正确成本与预留扩展成本字段
  report.py                         离线汇总报告（答案分数、追溯索引、归因、可靠性、成本用量）
  demo.py                           离线桩输出，演示评分/轨迹/成本完整链路
  audit.py                          样本重复/占位/空 rubric/覆盖/泄漏/领域平衡审计
  contamination.py                  外部基准本地副本 prompt/答案污染比对
  textnorm.py                       离线确定性文本归一化与 token 重叠工具
  adapters.py                       外部基准记录到本地样本 schema 的离线格式适配
  benchmark_readers.py              GSM8K / HumanEval JSONL 本地副本解析器
  multimodal.py                     图片/音频/视频/文档资源描述符与离线校验
  sandbox.py                        代码沙箱请求、结果状态机与 runner 协议契约
  cli.py                            命令行离线报告入口
transforms/normalize.py              答案归一化
scripts/build_samples.py             样本集可复现构建脚本
docs/                                补充说明（优化路线、容器边界、runner 适配器边界、排查案例、污染边界、多模态夹具、面试/多轮笔记）
Dockerfile                           最小离线测试运行镜像（非生产部署；见 docs/container-boundary.md）
.dockerignore                         镜像构建排除缓存、报告与版本目录
tests/                               pytest 门禁与离线夹具
tests/fixtures/external_benchmark_items.jsonl  合成外部基准本地副本样例
tests/fixtures/media_resources.jsonl   多模态资源描述符夹具（无媒体字节）
```

## 运行

```bash
pip install -e .
pytest -q

# 生成离线 JSON 报告（占位桩答案；真实模型输出接入后再评分）；覆盖率由 pytest --cov 生成
python -m evaluators.cli --out reports/offline-report.json

# 同时生成样本审计报告（重复题、占位答案、cost_profile、覆盖缺口、领域平衡）
python -m evaluators.cli --out reports/offline-report.json --audit-out reports/sample-audit.json

# 可选：对照许可允许的外部基准本地副本做离线污染比对
python -m evaluators.cli --out reports/offline-report.json --audit-out reports/sample-audit.json \
  --external-benchmark path/to/permitted-external-items.jsonl

# 离线桩输出演示：不接入真实模型，跑通 rubric 评分、轨迹检查、失败类别与成本汇总
python -m evaluators.cli --demo --out reports/demo-report.json
```

重复跑与定价（离线本地记录）：

```bash
python -m evaluators.cli --out reports/report.json \
  --runs path/to/repeated-runs.jsonl \
  --price-input 3.0 --price-output 15.0 --k 2 \
  --prompt-threshold 0.85 --answer-threshold 0.80
```

样本/注册表路径、混合单价与报告元数据（模型版本、代码修订号）：

```bash
python -m evaluators.cli --samples data/samples.jsonl \
  --registry registry/external_benchmarks.jsonl \
  --out reports/report.json --price-blended 6.0 \
  --model-version demo-model-1 --vcs-commit abc1234
```

### 容器内运行（可选，最小测试镜像）

`Dockerfile` 将源码与 dev 依赖装入干净 Python 环境，默认命令运行 pytest 门禁；它不是生产部署，不暴露网络服务。构建命令、运行命令、退出码含义与日志排查位置见 `docs/container-boundary.md`：

```bash
docker build -t agi-eval-bench .
docker run --rm agi-eval-bench
```

编写本仓库的环境没有 Docker daemon，镜像未在本机实际构建或运行；上述命令必须在具备 Docker 的环境中执行后，才可引用其容器内结果。

审计结果分两级：`error`（精确重复 prompt、与外部基准副本精确 prompt/答案重叠，阻断）与 `warning`（近重复、占位答案、缺 cost_profile、通用 rubric、覆盖缺口、重复答案、答案泄漏、外部近重复重叠、非法 held-out 标记、领域严重失衡）。`audit_dataset` 只做离线确定性检查，不调用模型或网络。

## 评分口径

- **rubric / trajectory 样本**：每条检查含 `id`、非负 `weight`、`predicate` 与 `evidence`；`score_rubric` 返回 [0, 1] 加权通过率。
- **exact_match 样本**：标量候选经文本/数字规范化后与期望答案比较；非标量候选或缺期望答案记为不通过。
- **environment_state 样本**：候选状态 dict 与期望 dict 逐字段比较，输出缺失字段、不匹配字段、候选多余字段与逐字段状态明细；`diff_state_snapshots` 提供前后两次状态快照的离线对比（新增 / 移除 / 变更 / 未变字段）；旧版字符串型期望答案回退到关键词 rubric 检查。
- **轨迹检查**：校验最少/最多步数、必需工具、禁用工具、单工具最大重复调用，以及必需步骤类型（`action` / `retrieval` / `mcp` / `turn`）、必需 MCP 服务器、turn 数量与检索步数；违规带步骤索引归因。
- **报告**：按领域、难度、任务类型汇总样本数与平均分；答案分数、轨迹步骤违规归因、失败类别计数、成本汇总（总成本、每元正确成本）和平均 token / 工具调用用量一并进入离线报告；`traceability` 索引把 sample_id 映射到 detail 位置、rubric 检查 id、grade_detail、违规、快照 diff 与 run 记录引用；扩展成本字段（`hardware_cost`、`human_review_cost`、`retry_wait_cost`）仅记录运行方提供的数值，缺失为 None，不从 token 成本估算；`reports/offline-report.json` 为机器可读结果。

### 离线报告片段（示意桩数据，非评测证据）

下面是 `evaluators/stats.py` 跨模型汇总的字段形状；数值为占位桩输出，仅说明报告结构，不代表任何真实模型跑分：

```json
{
  "comparison": [
    {
      "model": "stub-model-a",
      "runs": 30,
      "passed": 21,
      "pass_rate": 0.7,
      "score_mean": 0.72,
      "ci_lower": 0.521,
      "ci_upper": 0.839
    },
    {
      "model": "stub-model-b",
      "runs": 30,
      "passed": 15,
      "pass_rate": 0.5,
      "score_mean": 0.55,
      "ci_lower": 0.327,
      "ci_upper": 0.673
    }
  ],
  "sample_size": {
    "runs": 30,
    "small_sample": false,
    "threshold": 30,
    "note": "Sample size at or above 30 runs; report the Wilson interval alongside the point estimate when comparing models."
  }
}
```

置信区间是离线描述性估计；样本量低于 30 时报告必须附带小样本提示，不得把区间宽度解读为线上稳定性结论。

## 边界与限制

- **注册表只保存元数据**：来源、许可、评分口径和风险标签；受限数据集不在仓库内复制原始题目。
- **沙箱 stub 不执行代码**：`sandbox.py` 定义请求、结果与状态机契约；超时、内存、文件系统与网络隔离必须由单独注册的 runner 适配器在隔离环境中强制实现。stub 结果固定为 `unexecuted`。
- **容器镜像只是测试运行环境**：`Dockerfile` 用于在干净 Python 环境复现 pytest / ruff 门禁，不提供服务端口、认证或生产级隔离；代码执行隔离仍依赖独立注册的 runner 适配器。镜像未在编写环境中构建或运行，边界与未验证状态见 `docs/container-boundary.md`。离线排查案例见 `docs/troubleshooting-cases.md`。
- **无模型、无在线数据**：本仓库不包含真实模型权重、训练数据或在线检索；报告中不出现线上模型跑分、团队名称或采用量。所有数字来自本地离线运行。
- **demo 数字是桩输出**：`evaluators/demo.py` 的价格、成绩和轨迹是接线夹具，用于跑通链路，不是评测证据；引用演示报告时必须标注为桩输出。
- **多模态只存描述符**：媒体字节不入库；`ref` 为本地路径、URI 或内容哈希，校验器不读取像素、音频或文档文本。

## 发布材料（本地可完成部分）

- 版本号与变更记录维护在 `CHANGELOG.md`；本地不生成 Git tag，tag 与 GitHub topics、仓库描述属于远端仓库设置，需在 GitHub 页面上配置，仓库文件内不记录线上采用量或团队信息。
- 污染比对的边界、夹具形状与复用方式见 `docs/contamination-boundary.md`。
- 后续优化项的优先级分层、已有能力、诚实边界与测试证据见 `docs/optimization-roadmap.md`；计划项在落地前不作为已实现功能引用。

## 污染比对算法与扩展备注

当前 `contamination.py` 使用离线确定性信号：prompt 指纹（规范化后精确匹配）与 token 集合 Jaccard 近重复，分别对 prompt 与期望答案计算；阈值由审计参数传入。

后续可在保持离线、无模型 judge 的前提下扩展：

- **词法/检索增强**：本地 BM25 或本地嵌入向量召回作为候选，再回到确定性重叠打分；嵌入模型若使用须本地运行，不得调用外部推理服务。
- **答案规范化层级**：数值单位、日期、同义写法的归一化扩充，复用 `textnorm.py`，避免新相似度绕过现有规范化。
- **信号边界**：重叠结果只是人工复核线索，不构成许可合规、记忆化或基准有效性的法律判定；受限基准题目不得进入 `data/` 或 `registry/`。
