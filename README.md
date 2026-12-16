# agi-eval-bench：可审计的离线评测集

面向 LLM / Agent 评测的本地样本 schema、外部基准注册表、规则 rubric、轨迹检查和 pytest 门禁。全部评分逻辑离线、确定性、无 LLM judge、无网络访问。

## 当前版本包含

- **30 条离线 JSONL 样本**（`data/samples.jsonl`），覆盖 8 个领域：推理迁移、groundedness、工具使用、长程规划、自我认知、对抗鲁棒性、事实一致性、效率资源；难度 easy / medium / hard 各 10 条。
- **外部基准注册表**（`registry/external_benchmarks.jsonl`）：MMLU-Pro、GPQA Diamond、GSM8K、MATH、HumanEval、MBPP、SWE-bench Verified、AgentBench、IFEval、TruthfulQA、本地 RAG 样本、LongBench。
- **校验与评分**：样本 schema 校验（`evaluators/loader.py`）、注册表元数据校验（`evaluators/registry.py`）、规则 rubric 加权评分（`evaluators/rubric.py`）、轨迹步骤/工具/重复调用检查、离线汇总报告（`evaluators/report.py`）。
- **归一化转换**（`transforms/normalize.py`）：文本、数字与列表规范化。
- **JSON Schema**（`schema/sample.schema.json`）描述样本结构；pytest 覆盖 loader、registry、rubric、轨迹与报告。

## 目录

```
data/samples.jsonl                 30 条评测样本
registry/external_benchmarks.jsonl 外部基准 provenance / license / scoring / risk 标签
schema/sample.schema.json          样本 JSON Schema
evaluators/
  loader.py                        样本加载与枚举/字段校验
  registry.py                      基准注册表加载与分组
  rubric.py                        加权 rubric 评分 + 轨迹检查
  report.py                        离线汇总报告
  cli.py                           命令行离线报告入口
transforms/normalize.py             答案归一化
tests/                              pytest 门禁
```

## 运行

```bash
pip install -e .
pytest -q

# 生成离线覆盖率报告（占位答案；真实模型输出接入后再评分）
python -m evaluators.cli --out reports/offline-report.json
```

## 评分口径

- **rubric / trajectory 样本**：每条检查含 `id`、非负 `weight`、`predicate` 与 `evidence`；`score_rubric` 返回 [0, 1] 加权通过率。
- **轨迹检查**：校验最少/最多步数、必需工具、禁用工具、单工具最大重复调用次数。
- **报告**：按领域、难度、任务类型汇总样本数与 rubric 平均分；`reports/offline-report.json` 为机器可读结果。

## 边界

注册表只保存来源、许可、评分口径和风险标签；受限数据集不在仓库内复制原始题目。代码执行、仓库修改和 Agent 环境任务必须放在隔离沙箱中运行。本仓库不包含真实模型权重、训练数据或在线检索。
