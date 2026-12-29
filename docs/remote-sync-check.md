# 远端仓库同步核对结论（GitHub 连接器只读核对）

> **状态更新（2026-12-29）**：本文结论已被 2026-12-29 的推送取代。当日已把本地 `main`（`0720009`，合并 `origin/main` 的 `a686ba1`）fast-forward 推送到远端 `main`，推送后远端 HEAD = 本地 HEAD `0720009`，CI（GitHub Actions run 52466910117）success；远端 `main` 现为 `0720009`，本文的“远端落后/文件不一致”表不再适用。

> 核对日期：2026-12-19（Asia/Shanghai）。核对方式：通过 GitHub 连接器只读工具（分支列表、提交列表、提交详情、文件/目录内容、标签列表、账号信息）逐项比对；未执行任何 shell push、force push，也未通过 HTTP 请求复刻或重写远端 API。本文只记录仓库提交与文件状态，不评价项目质量结论。

## 1. 核对对象

- 远端仓库：`https://github.com/aidless/agi-eval-bench`（owner：`aidless` / Liu Zewen）
- 本地仓库：`/home/user/Doubao/chats/38456305878270466/agi-eval-bench`
- 连接器登录账号：`aidless`，与仓库 owner 一致。

## 2. 本地状态（git 本地读取）

| 项目 | 本地值 |
| --- | --- |
| 当前分支 | `main` |
| HEAD 提交 | `88028f519cc1b60bfb15cd01bf63663930f7a644`（短 SHA `88028f5`） |
| HEAD 提交信息 | Add reserved cost fields, traceability index and runner adapter contract tests |
| 提交时间 | 2026-12-19 08:32:34 +0800 |
| 工作区状态 | 干净（`git status --porcelain` 0 条记录） |
| 上游跟踪 | 本地 `main` 未配置 upstream 跟踪分支 |
| 受跟踪文件数 | 72 |
| 本地 pytest 收集数 | 264 项（`pytest --collect-only` 求和确认） |

本地最近 5 个提交（均为 2026-12-19）：

| 短 SHA | 提交信息 |
| --- | --- |
| `88028f5` | Add reserved cost fields, traceability index and runner adapter contract tests |
| `45cbafe` | Add snapshot step-index attribution, CLI/docs parity test and thin-domain samples |
| `6ebae6d` | Add nested-state diff, run-record schema validation and report snapshot wiring |
| `a1b51fd` | Add optimization roadmap and align documentation baseline counts |
| `ae6e874` | Add state snapshot diff, minimal test Dockerfile, offline troubleshooting cases |

## 3. 远端状态（连接器返回）

| 项目 | 远端值 |
| --- | --- |
| 分支 | 仅 `main` 一个分支（未受保护） |
| 远端 HEAD 提交 | `a686ba15e6c9a0ec8c776f4ea6bdc77a16dcd307`（短 SHA `a686ba15`） |
| 远端 HEAD 提交信息 | Update interview notes: state snapshot helper, test count, container and stub boundaries |
| 作者 / 提交者 | Liu Zewen `<101927025+aidless@users.noreply.github.com>` |
| 提交时间 | 2026-12-18T23:11:40Z |
| Git 标签 | 无（标签列表为空） |
| Release | 本次未单独检查发布页；标签为空即无 tag 驱动的发布 |

## 4. 提交一致性结论

**本地与远端不在同一提交上，本地 HEAD 及其近期父提交在远端不存在。**

- 连接器查询本地 HEAD `88028f5`：返回 `No commit found for SHA: 88028f5`。
- 连接器查询本地父提交 `45cbafe`：返回 `No commit found for SHA: 45cbafe`。
- 远端 HEAD `a686ba15` 未出现在本地提交历史中；远端 HEAD 提交仅修改了 `docs/interview-notes.md`（+19 / −2）。
- 本次核对未执行 `git fetch`，也未计算 merge-base 或 ahead/behind 数量；本地分支未配置 upstream，因此“领先/落后几个提交”的数字不能从现有只读结果推断。

## 5. 文件一致性结论

本地 72 个受跟踪文件与远端 `main` 分支 blob SHA 逐项比对结果：

| 类别 | 数量 | 说明 |
| --- | --- | --- |
| 完全一致（blob SHA 相同） | 50 | 内容哈希一致 |
| 内容不一致（blob SHA 不同） | 19 | 两侧文件内容不同；本表不判断哪一侧更新 |
| 远端缺失（本地有、远端无） | 3 | 远端目录清单中不存在该路径 |
| 远端独有（远端有、本地无） | 0 | 未发现远端多出的受跟踪文件 |

### 5.1 内容不一致的 19 个文件

| 文件路径 | 本地 blob（前 8 位） | 远端 blob（前 8 位） |
| --- | --- | --- |
| `CHANGELOG.md` | `50e7c633` | `ae5b786f` |
| `README.md` | `b0bbe0b7` | `6e83e460` |
| `data/samples.jsonl` | `9ebba968` | `2cdb8e70` |
| `docs/interview-notes.md` | `b7b00998` | `56b37a39` |
| `evaluators/cli.py` | `9bf8f23e` | `2f917f20` |
| `evaluators/cost.py` | `3bd182d2` | `e9c5c7c7` |
| `evaluators/grading.py` | `1d214729` | `2033452d` |
| `evaluators/reliability.py` | `ef1b25c9` | `03944a3a` |
| `evaluators/report.py` | `88561b96` | `b1083b42` |
| `evaluators/runs.py` | `00d2ec7d` | `23119c1d` |
| `scripts/build_samples.py` | `8be9afbe` | `f737c63e` |
| `tests/test_contract_interfaces.py` | `68b924e3` | `dd98fab2` |
| `tests/test_cost.py` | `f0b17e05` | `c23b990f` |
| `tests/test_grading.py` | `c58cb632` | `cb5569f0` |
| `tests/test_loader.py` | `de784450` | `beaab8f1` |
| `tests/test_reliability.py` | `7f11de4b` | `7962e6ff` |
| `tests/test_report.py` | `8c85287c` | `a97cc1ba` |
| `tests/test_runs.py` | `f46e16d1` | `0e98dd17` |
| `tests/test_samples_consistency.py` | `79951110` | `a33e41ae` |

### 5.2 远端缺失的 3 个文件

| 文件路径 | 说明 |
| --- | --- |
| `docs/optimization-roadmap.md` | 本地优化路线图文档 |
| `docs/runner-adapter-boundary.md` | runner 适配器边界文档 |
| `tests/test_cli_docs.py` | CLI/README 参数一致性测试 |

### 5.3 预期不在远端清单中的本地路径

`reports/`、`.pytest_cache/`、`.ruff_cache/`、`__pycache__/`、`*.pyc` 等属于 `.gitignore` 忽略项，两侧均不受跟踪；远端目录清单中不出现这些路径是正常现象，不计入缺失。

## 6. 核对边界与未覆盖项

1. **内容新旧方向未判定**：blob SHA 不同只代表两侧内容不同；本次没有逐文件 diff，不判断哪个版本更新、哪个版本应保留。
2. **ahead/behind 未计算**：未执行 fetch，本地也无 upstream 配置；不能给出“本地领先 N 个提交”之类的数字。
3. **分支范围**：本次只核对默认分支 `main`；远端无其他分支。
4. **CI 与远端测试结果未检查**：本次未读取 GitHub Actions 运行记录；远端工作流是否通过、覆盖率如何，不在本结论范围内。
5. **文件内容抽样未展开**：除 blob SHA 外，未逐行比对不一致文件的语义差异。
6. **账号公开资料未纳入结论**：连接器返回的公开主页统计信息不作为项目采用量或团队规模证据引用。

## 7. 建议的后续步骤（本次未执行任何远端写入）

1. 先在本地逐文件审阅 5.1 节的 19 个不一致文件与 5.2 节的 3 个缺失文件，确认每个文件应以哪一侧为准。
2. 确认同步方向后，再通过连接器执行远端写入；任何推送都需要显式确认，禁止 force push，禁止用 shell 命令或手写 HTTP 请求复刻远端 API。
3. 同步完成后，再次用连接器复核：远端 HEAD 是否等于本地 HEAD、5.1 / 5.2 节文件是否全部达到 blob SHA 一致。
4. 若简历或作品集页面引用 GitHub 仓库链接，应在远端同步完成并复核一致后再对外给出；当前远端快照落后于本地工作区。
