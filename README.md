# agi-eval-bench：可审计的离线评测集

面向 LLM / Agent 评测的本地样本 schema、外部基准注册表、规则 rubric、轨迹检查和 pytest 门禁。全部评分逻辑离线、确定性、无 LLM judge、无网络访问。

## 当前版本包含

- **57 条离线 JSONL 样本**（`data/samples.jsonl`，由 `scripts/build_samples.py` 可复现生成），覆盖 8 个领域：推理迁移、groundedness、工具使用、长程规划、自我认知、对抗鲁棒性、事实一致性、效率资源；难度 easy / medium / hard 各 19 条，每条都有可判定答案、具体 rubric 和 cost_profile。
- **外部基准注册表**（`registry/external_benchmarks.jsonl`）：MMLU-Pro、GPQA Diamond、GSM8K、MATH、HumanEval、MBPP、SWE-bench Verified、AgentBench、IFEval、TruthfulQA、本地 RAG 样本、LongBench。
- **校验与评分**：样本 schema 校验（`evaluators/loader.py`）、注册表元数据校验（`evaluators/registry.py`）、规则 rubric 加权评分（`evaluators/rubric.py`）、轨迹步骤/工具/重复调用检查、离线汇总报告（`evaluators/report.py`）、样本审计与外部污染比对（`evaluators/audit.py`、`evaluators/contamination.py`：精确/近重复 prompt、占位答案、空 rubric、cost_profile、通用 rubric、覆盖缺口、重复 expected 答案、prompt 答案泄漏、许可允许的外部基准本地副本重叠、held-out 标记校验）。
- **可靠性与成本**（`evaluators/reliability.py`、`evaluators/cost.py`）：pass@1 / pass@k / stable@k、无偏 pass@k 估计器（Chen et al. 2021）、失败恢复、重复工具调用、token/耗时汇总，以及按输入/输出单价计算的总成本与每元正确成本（cost-per-correct）；报告层汇总成本与平均 token、工具调用用量。
- **归一化转换**（`transforms/normalize.py`）：文本、数字与列表规范化。
- **JSON Schema**（`schema/sample.schema.json`）描述样本结构；pytest 覆盖 loader、registry、rubric、轨迹、报告、审计、可靠性、成本与适配器。

## 目录

```
data/samples.jsonl                 57 条评测样本（scripts/build_samples.py 可复现生成）
registry/external_benchmarks.jsonl 外部基准 provenance / license / scoring / risk 标签
schema/sample.schema.json          样本 JSON Schema
evaluators/
  loader.py                        样本加载与枚举/字段校验
  registry.py                      基准注册表加载与分组
  rubric.py                        加权 rubric 评分 + 轨迹检查
  reliability.py                   pass@1/pass@k/stable@k、无偏 pass@k、失败恢复
  cost.py                          输入/输出单价、总成本与每元正确成本
  report.py                        离线汇总报告（失败类别、成本与用量汇总）
  demo.py                          离线桩输出，演示评分/轨迹/成本完整链路
  audit.py                         样本重复/占位/空 rubric/覆盖/泄漏审计
  contamination.py                 外部基准本地副本 prompt/答案污染比对
  textnorm.py                      离线确定性文本归一化与 token 重叠工具
  adapters.py                      外部基准记录到本地样本 schema 的离线格式适配
  benchmark_readers.py              GSM8K / HumanEval JSONL 本地副本解析器
  multimodal.py                    图片/音频/视频/文档资源描述符与离线校验
  sandbox.py                       代码沙箱请求、结果状态机与 runner 协议契约
  cli.py                           命令行离线报告入口
transforms/normalize.py             答案归一化
scripts/build_samples.py           样本集可复现构建脚本
tests/                              pytest 门禁
tests/test_cli.py                   CLI 报告与外部污染审计端到端测试
tests/fixtures/external_benchmark_items.jsonl  合成外部基准本地副本样例
```

## 运行

```bash
pip install -e .
pytest -q

# 生成离线覆盖率报告（占位答案；真实模型输出接入后再评分）
python -m evaluators.cli --out reports/offline-report.json

# 同时生成样本审计报告（重复题、占位答案、cost_profile、覆盖缺口）
python -m evaluators.cli --out reports/offline-report.json --audit-out reports/sample-audit.json

# 可选：对照许可允许的外部基准本地副本做离线污染比对
python -m evaluators.cli --out reports/offline-report.json --audit-out reports/sample-audit.json \
  --external-benchmark path/to/permitted-external-items.jsonl

# 离线桩输出演示：不接入真实模型，跑通 rubric 评分、轨迹检查、失败类别与成本汇总
python -m evaluators.cli --demo --out reports/demo-report.json
```

审计结果分两级：`error`（精确重复 prompt、与外部基准副本精确 prompt/答案重叠，阻断）与 `warning`（近重复、占位答案、缺 cost_profile、通用 rubric、覆盖缺口、重复答案、答案泄漏、外部近重复重叠、非法 held-out 标记）。`audit_dataset` 只做离线确定性检查，不调用模型或网络。

## 评分口径

- **rubric / trajectory 样本**：每条检查含 `id`、非负 `weight`、`predicate` 与 `evidence`；`score_rubric` 返回 [0, 1] 加权通过率。
- **轨迹检查**：校验最少/最多步数、必需工具、禁用工具、单工具最大重复调用次数。
- **报告**：按领域、难度、任务类型汇总样本数与 rubric 平均分；失败类别计数与占比、成本汇总（总成本、每元正确成本）和平均 token / 工具调用用量一并进入离线报告；`reports/offline-report.json` 为机器可读结果。

## 边界

注册表只保存来源、许可、评分口径和风险标签；受限数据集不在仓库内复制原始题目。代码执行、仓库修改和 Agent 环境任务必须放在隔离沙箱中运行。本仓库不包含真实模型权重、训练数据或在线检索。
