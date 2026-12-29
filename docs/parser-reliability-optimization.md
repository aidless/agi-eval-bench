# 评测解析逻辑优化说明

> 日期：2026-12-26  
> 分支：`feature/parser-reliability`（从本地 `main` 创建，保留工作区已有文档改动；未 commit、未 push）  
> 范围：本地离线 JSON/JSONL 评测输入解析、schema 校验、决策结果归类、报告诊断与专项测试。

## 1. 结论摘要

本次优化没有引入网络模型、真实跑分或自动修复逻辑，而是把“解析失败”从模糊的 `ValueError`、静默跳过或错误判负，改成可审计、可统计、可定位的结构化结果：

- 新增 `evaluators/parsing.py`，统一错误类别、文件路径、物理行号、列号、字段路径、样本 ID 和原始片段。
- 样本、运行记录、外部适配器、基准读取器、注册表读取均接入结构化解析错误；严格 API 仍抛出 `EvaluationParseError`，CLI 宽容加载时会保留问题并继续处理有效行。
- 决策块非法、候选缺失/类型错误、选项越界不再直接写成 `correct=false`，而是标记为 `status="uncertain"`、`correct=null`；准确率只按可判定样本计算，同时保留 `wrong` 与 `uncertain` 计数。
- CLI 报告新增 `parse_diagnostics`，报告 JSON 可直接看到 `parse_success`、`parse_failure`、`skipped_blank_lines`、`validation_failure` 和逐条 issue。
- 文件名/路径关键词只提供低置信度线索：`filename_keyword_clue()` 明确返回 `violation=false`、`status="uncertain"`，不能单独作为违规证据。
- 新增 12 个解析器专项测试；全量测试从基线 **285 passed** 变为 **297 passed**（该数值为 2026-12-26 优化当时的快照；2026-12-29 当前实测为 **309 passed**）。

## 2. 仓库核验与问题清单

### 2.1 工作区与提交状态

开始前检查到：

- 当前分支：`main`
- 最近本地提交：`c45df1c`
- 工作区已有未提交的 README/面试材料数字调整；另有后台任务可能产生的文档文件。

处理方式：

```bash
git switch -c feature/parser-reliability
```

未执行 `reset`、`checkout --force`、`clean`、`commit` 或 `push`，已有未提交改动随分支保留。

### 2.2 已确认问题

| # | 问题 | 修复前证据 | 影响 | 本次处理 |
|---|---|---|---|---|
| 1 | JSONL 行解析错误缺少统一上下文 | `HEAD:evaluators/loader.py:184` 在循环中直接 `json.loads(line)`；`HEAD:evaluators/runs.py:87`、`evaluators/adapters.py:165`、`evaluators/benchmark_readers.py:25`、`evaluators/registry.py:138` 也有同类直接解析 | 只能看到 JSON 异常文本，难以定位文件、行号、列号和原始片段 | 新增 `ParseIssue`、`EvaluationParseError`、`collect_jsonl_file()`、`parse_json_object()`；各读取器保留路径、物理行号、列号和截断后的原始片段 |
| 2 | schema 错误类别不稳定 | `HEAD:evaluators/loader.py:61`、`:67`、`:73` 等直接抛出通用 `ValueError`；`HEAD:evaluators/runs.py:32-64` 同样如此 | 缺字段、类型错误、枚举越界、嵌套结构错误只能靠消息字符串判断，不适合报告统计 | 显式使用 `missing_field`、`type_error`、`invalid_value`、`invalid_enum`、`invalid_structure`、`nested_structure_error`、`duplicate_id` 等类别；遗留消息通过 `classify_validation_message()` 做兼容分类 |
| 3 | 决策解析失败被压成错误判负 | `HEAD:evaluators/decision.py:112`、`:124`、`:134` 对非法块、缺失候选、未知选项均返回 `"correct": False` | 解析器/schema 失败与真正答错混在一起，会拉低准确率并造成“失败样本被计为通过/错误”的误读 | 三类契约/解析失败改为 `correct=null`、`status="uncertain"`，并带 `error_category`；真正选择错误仍为 `wrong` |
| 4 | 报告没有解析指标 | `HEAD:evaluators/report.py:46` 只有 `decision_summary`；`evaluate_offline()` 没有解析诊断参数 | 报告无法回答“多少行解析失败、多少空行跳过、多少样本 ID 不匹配” | `RunSummary` 新增 `parse_diagnostics`；`evaluate_offline(..., parse_diagnostics=...)` 透传并写入 `to_dict()`；CLI 同时写入顶层 `parse_diagnostics` |
| 5 | 运行记录样本 ID 不匹配缺少显式证据 | `HEAD:evaluators/runs.py:78` 的 `load_runs_jsonl()` 只按 `sample_id` 分组，不接收已加载样本集合 | 运行记录指向不存在样本时，只能在后续报告中表现为无样本详情，缺少明确的 mismatch 类别 | `load_runs_with_diagnostics(expected_sample_ids=...)` 检测未知 ID，生成 `sample_id_mismatch` warning，并保留 `unmatched_sample_ids`；未知记录仍分组，不静默删除 |
| 6 | 文件名关键词可能被误当成违规证据 | 当前仓库 `evaluators/` 中未发现“仅根据文件名/路径关键词判定违规”的现有规则；`audit.py` 主要检查样本内容、重复、占位、覆盖和领域平衡 | 无法在本仓库复现“文件名含绕过/漏洞等词导致误报率升至 82.8%”的具体规则；但需要防止后续新增此类硬判定 | 新增 `filename_keyword_clue()` 与专项测试，明确文件名线索只能 `uncertain` 且 `violation=false`；没有把关键词接入审计扣分或违规结论 |

### 2.3 未发现的问题

- 在当前 Python 源码中未发现裸 `except:`。
- 未发现解析失败后用 `continue` 静默吞掉且不记录的路径；本次新增的 `continue` 均发生在 issue 已收集或严格异常已抛出之后。
- 当前审计逻辑没有使用文件名关键词作为违规证据。

## 3. 实现方案

### 3.1 新增结构化解析层

文件：`evaluators/parsing.py`

核心对象：

- `ParseIssue`：不可变诊断记录，字段包括 `category`、`message`、`file_path`、`line_number`、`column`、`field_path`、`sample_id`、`raw_excerpt`、`severity`。
- `EvaluationParseError(ValueError)`：携带 `issue`，同时保持 `ValueError` 兼容，旧调用方仍可 `pytest.raises(ValueError)`。
- `JsonlRow` / `JsonlParseReport`：保存成功解析行、物理行号、原始片段、空行数、失败数和 issue 列表。
- `filename_keyword_clue()`：返回低置信度文件名线索；`violation` 固定为 `False`。

错误类别：

```text
json_syntax
truncated_json
encoding_error
empty_input
not_object
missing_field
type_error
invalid_value
invalid_enum
invalid_field
invalid_structure
nested_structure_error
duplicate_id
sample_id_mismatch
schema_validation
keyword_clue_only
```

截断 JSON 的判断采用保守启发式：`Unterminated string` 直接归类为 `truncated_json`；EOF 附近缺少值、属性名、逗号、括号等也归为截断。其余 JSON 语法错误归为 `json_syntax`。

### 3.2 样本加载

文件：`evaluators/loader.py`

新增：

- `SampleLoadResult`
- `load_jsonl_with_diagnostics()`
- 结构化 `_require_string()`、`_validate_enum()`
- 严格入口 `load_jsonl()`

行为：

- 成功行转换为 `Sample`。
- JSON 语法、编码、非对象、字段缺失、类型错误、枚举越界、嵌套结构错误、重复 ID 均进入 issues。
- 宽容加载不会静默跳过：失败行保留在 `report.issues`，并增加 `validation_failure` 或 `parse_failure`。
- 严格 `load_jsonl()` 遇到 error 级 issue 时抛出第一个 `EvaluationParseError`，保持原有 fail-fast 语义。

### 3.3 运行记录加载与样本 ID 匹配

文件：`evaluators/runs.py`

新增：

- `RunLoadResult`
- `load_runs_with_diagnostics()`
- 结构化 `validate_run_fields()`、`validate_run_record()`
- 严格入口 `load_runs_jsonl()`

行为：

- `passed`、`run`、token、耗时、`trajectory` 等字段类型错误均有字段路径和行号。
- 缺少 `sample_id` 或 `id` 时归类为 `missing_field`。
- 传入 `expected_sample_ids` 后，不在样本集合中的运行记录生成 `sample_id_mismatch` warning；记录仍保留在分组结果中，避免丢数据。

### 3.4 决策结果从“错误判负”改为“可判定/不确定”

文件：`evaluators/decision.py`

`score_decision()` 现在返回：

- 合法 choice 且候选可解析：`status="correct"` 或 `status="wrong"`，`correct` 为布尔值。
- 非法决策块：`status="uncertain"`、`correct=null`、`error_category="invalid_structure"`。
- 候选缺失或类型错误：`status="uncertain"`、`correct=null`，类别为 `missing_field` 或 `type_error`。
- 候选不在枚举中：`status="uncertain"`、`correct=null`、`error_category="invalid_enum"`。

`aggregate_decision_accuracy()` 新增：

```json
{
  "total": 3,
  "decidable": 1,
  "correct": 1,
  "wrong": 0,
  "uncertain": 2,
  "accuracy": 1.0
}
```

`accuracy` 的分母改为 `decidable = correct + wrong`。旧记录若没有 `status` 但有布尔 `correct`，聚合函数仍按旧语义推断为 `correct` 或 `wrong`，避免历史报告数据完全失效。

### 3.5 报告与 CLI 接入

文件：

- `evaluators/report.py`
- `evaluators/cli.py`

`RunSummary` 新增：

```python
parse_diagnostics: dict[str, Any] | None = None
```

`evaluate_offline()` 新增同名参数，并写入报告 JSON。CLI 改为使用：

- `load_jsonl_with_diagnostics()`
- `load_runs_with_diagnostics(expected_sample_ids=...)`

因此 CLI 遇到个别坏行时仍可生成报告，但报告中必须包含失败证据；不再静默丢弃。CLI 顶层和 `summary.parse_diagnostics` 都会输出样本与运行记录解析统计。

### 3.6 其他读取器

- `evaluators/adapters.py`：`load_external_jsonl()` 使用 `parse_jsonl_file()`。
- `evaluators/benchmark_readers.py`：GSM8K/HumanEval/通用外部记录读取使用统一 JSON 解析，并把记录级 schema 错误包装为带路径、行号、字段和片段的 `EvaluationParseError`。
- `evaluators/registry.py`：注册表 JSONL 使用统一解析；字段、枚举、重复 key 错误带行号和原始片段。
- `evaluators/__init__.py`：导出 `EvaluationParseError`、`ParseIssue`、`collect_jsonl_file()`、`filename_keyword_clue()`。

## 4. 测试与真实结果

### 4.1 新增专项测试

文件：`tests/test_parser_diagnostics.py`，共 12 个用例，覆盖：

1. 畸形 JSONL：类别、物理行号、文件路径、原始片段。
2. 截断 JSON：`truncated_json`。
3. 非法 UTF-8：`encoding_error`。
4. 空文件与纯空行：`empty_input`、`skipped_blank_lines`。
5. 非对象 JSON 行：`not_object`。
6. 缺字段：`missing_field`、字段路径、严格异常。
7. 类型错误：`type_error`。
8. 枚举越界：`invalid_enum`。
9. 嵌套结构错误：`invalid_structure`。
10. 重复 ID：`duplicate_id`。
11. 运行记录缺字段与样本 ID 不匹配。
12. 文件名关键词线索不得作为违规证据。
13. 报告 JSON 透传 `parse_diagnostics`。
14. 不确定决策不计入错误分母。

同时更新了 `tests/test_decision.py`，把旧的“非法/缺失/未知选项 `correct is False`”断言改为新的 `uncertain` 契约，并补充不确定样本不进入准确率分母的测试。

### 4.2 命令与结果

```bash
pytest -q
```

结果：

```text
........................................................................ [100%]
297 passed   # 2026-12-26 快照；2026-12-29 当前全量 309 passed
```

```bash
ruff check .
ruff format --check .
```

结果：

```text
All checks passed!
72 files already formatted
```

### 4.3 CLI 手工 smoke

使用一个有效样本和一个畸形 JSON 行运行 CLI，报告中得到：

```json
{
  "status": "completed_with_errors",
  "total_lines": 2,
  "parse_success": 1,
  "parse_failure": 1,
  "skipped_blank_lines": 0,
  "issues": [
    {
      "category": "json_syntax",
      "line_number": 2,
      "file_path": "<临时目录>/samples.jsonl",
      "raw_excerpt": "{bad json",
      "severity": "error"
    }
  ]
}
```

这证明 CLI 没有把坏行静默跳过，也没有把它计为有效样本。

## 5. 仍未实现的边界

1. **没有自动修复或模糊推断**：缺字段、类型错误、枚举越界仍需人工修正；本次只保证证据完整和统计可见。
2. **宽容模式仅接入 CLI 的样本/运行记录主链路**：注册表、基准读取器、外部适配器的严格 API 仍 fail-fast；它们的错误已结构化，但尚未在 CLI 中收集为“部分成功”报告。
3. **`parse_diagnostics` 尚未形成独立 JSON Schema**：当前结构由 Python dataclass/字典约定和报告输出保证；如后续要跨语言消费，可再补 `schema/parse_diagnostics.schema.json`。
4. **样本 ID 不匹配默认是 warning**：只有传入 `expected_sample_ids` 时才检测；未知运行记录仍保留，不自动删除或改写。
5. **文件名关键词规则未在审计评分中落地**：当前仓库没有该硬规则，因此本次只提供防回归线索工具和测试；不能声称已修复外部审计中“82.8% 误报率”的具体规则，除非后续在其他分支或历史提交中定位到对应实现。
6. **编码检测仅支持 UTF-8**：未做 GBK/UTF-16/BOM 等自动探测；非 UTF-8 文件会明确报 `encoding_error`。
7. **决策准确率语义发生变化**：`accuracy` 现在只按可判定样本计算；若下游旧脚本仍把 `correct=null` 当 `false`，需要同步改为读取 `status`、`uncertain` 和 `decidable`。
8. **未 commit/push**：按要求保留工作区改动；提交需另行获得明确授权。

## 6. 建议提交信息

```text
Improve parser diagnostics and uncertain decision handling

Add structured ParseIssue categories and evidence for JSON/JSONL,
schema, encoding, truncation, duplicate-id and sample-id mismatch
failures. Preserve raw excerpts, file paths, line/column and field
context in strict errors and CLI parse reports.

Mark invalid decision blocks, missing/type-invalid choices and
out-of-enum choices as uncertain instead of scoring them as wrong.
Compute decision accuracy over decidable records while retaining
wrong and uncertain counts.

Add parser-specific tests, wire parse diagnostics into CLI/report
output, and document the filename-keyword clue boundary.
```

## 7. 文件列表

### 新增

- `evaluators/parsing.py`
- `tests/test_parser_diagnostics.py`
- `docs/parser-reliability-optimization.md`

### 修改

- `evaluators/__init__.py`
- `evaluators/adapters.py`
- `evaluators/benchmark_readers.py`
- `evaluators/cli.py`
- `evaluators/decision.py`
- `evaluators/loader.py`
- `evaluators/registry.py`
- `evaluators/report.py`
- `evaluators/runs.py`
- `tests/test_decision.py`
- `README.md`
- `CHANGELOG.md`
- `docs/content-plan.md`
- `docs/interview-notes.md`
- `docs/interview-qa-pack.md`
- `docs/optimization-roadmap.md`
- `docs/resume-gap-interview.md`

### 未纳入本次代码改动判断的既有工作区文件

- `docs/c45df1c-interview-stories.md`：开始后出现在工作区中的未跟踪文档，疑似后台任务产物；本次未修改、未删除。
