# agi-eval-bench：可审计的离线评测集骨架

面向 LLM/Agent 评测的本地样本 schema、外部基准注册表、规则 rubric、轨迹检查和 pytest 门禁。

## 当前版本包含

- 30 条离线 JSONL 样本，覆盖推理迁移、groundedness、工具使用、自我认知、对抗鲁棒性、事实一致性、效率资源、长程规划。
- 外部基准注册表：MMLU-Pro、GPQA Diamond、GSM8K、MATH、HumanEval、MBPP、SWE-bench Verified、AgentBench、IFEval、TruthfulQA、本地 RAG 样本、LongBench。
- 注册表元数据校验、外部记录标准化、rubric 汇总、轨迹循环/工具检查和离线报告。
- GitHub Actions CI 运行 pytest。

## 运行

```bash
pip install -e .
pytest -q
```

## 边界

注册表只保存来源、许可、评分口径和风险标签；受限数据集不在仓库内复制原始题目。代码执行、仓库修改和 Agent 环境任务必须放在隔离沙箱中运行。
