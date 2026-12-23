# 决策记录：CR-0003 CI 测试工作流实施授权与实测证据（2026-12-23）

| 字段 | 值 |
|---|---|
| 状态 | 实施中——首轮 CI 实测证据收集后补全，**待用户复审** |
| 日期 | 2026-12-23 |
| 决策人 | 用户 |
| 关联 | [CR-0003](../changes/CR-0003-ci-test-workflow.md)、[issue #7](https://github.com/ai-project-hub-sg/author-drift-guard/issues/7)、[CR-0002](../changes/CR-0002-deployment-reliability.md)、[CR-0002 Slice D 实施决策记录](2026-12-23-cr-0002-slice-d-implementation.md) |
| 授权边界 | 授权在 `feat/cr-0003-ci-test-workflow` 分支实现、push 并开 PR、以 PR 为测试床迭代修复 CI 暴露的问题；**不授权** merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook |

## 0. 一分钟速览

用户开立 issue #7 指示为仓库引入 GitHub Actions 测试工作流，并在会话中明确「本机没有 WSL 也不使用本机 WSL，你可以直接开一个 PR 来进行 CI 测试」。据此：

1. ubuntu matrix 取舍（C3-D1）无法本机预验，**以 PR 首轮 CI 为实测证据来源**，这正是 issue「需实测后定案并记录理由」的落地方式；
2. 静态分析已预测一处 ubuntu 必现的**预存产品缺陷**（payload `pre-push` 缺可执行位，见 §3），首轮 ubuntu 预期红——红色本身是工作流价值的首次证据；确认后按「修产品不删用例」修复并复跑；
3. 本记录随证据到达持续更新，用户复审前不 merge。

## 1. 授权来源

| 来源 | 内容 | 范围 |
|---|---|---|
| issue #7 实施提示 | 「同步 main → 通读参考文件 → 在分支上实现 → 本地跑绿后 push 开 PR（走仓库既有审核流程）」 | 实现 + push + 开 PR |
| 用户会话指示（2026-12-23） | 「阅读 issue#7 实现这个 issue 提到的 ci 功能」「本机没有 wsl 也不使用本机 wsl，你可以直接开一个 pr 来进行 ci 测试」 | 以 PR 为 CI 测试床迭代 |

未授权事项沿用仓库既有边界：merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook。

## 2. 实施前基线【已核实】

- main 已同步至 `6136986`（PR #6 squash merge 后），本地与 origin/main 一致。
- `python -m unittest discover -s tests`（Windows + Python 3.14.7）：**161/161 通过，122.9 秒**。
- 工作流 YAML 本地解析校验通过；LF 验证步骤按 Actions 执行方式（临时脚本 + bash）预跑通过。
- 提交身份：仓库本地 `git config` 为 `notebook <ai-project-hub@outlook.com>`，与 AGENTS.md「push 前必须统一作者」约定兼容；提交不附任何 AI 署名（AGENTS.md「push 前必须剥离署名」约定）。

## 3. 静态分析预测的预存缺陷（先验记录，待 CI 证实/证伪）

**P1（payload 入口缺可执行位）**【已核实-静态】【未验证-动态】

`hooks/deploy.py` 的 install 与 update 两条路径写 payload 文件时均使用 `atomic_write(...)` 默认参数（`executable=False`）。`atomic_write` 底层是 `tempfile.mkstemp`，POSIX 上创建模式为 0600 且不再 chmod。chain entry 以 `exec "$target" "$@"` 直接执行 payload `pre-push`——POSIX 要求 x 位，缺位即 EACCES，链入口 fail-closed，**ubuntu 上每次 push 都会被阻断**。

Windows 上不可见的原因：MSYS/Cygwin 的 x 位语义是模拟的，shebang 文件不按 POSIX x 位拒绝执行，故本机 161/161 全绿也覆盖不到。

这属于真实产品缺陷而非测试噪音（issue 设计约束第 1 条预言的情形）：Linux/macOS 上经 installer 部署的守卫会 fail-closed 阻断一切 push。处置：首轮 CI 证实后，在 install/update 写 payload 时对 shell payload（`SHELL_PAYLOAD_NAMES` 成员）加 `executable=True`，作为本 PR 内的顺带修复记录（沿用 CR-0002 §6 顺带修复惯例）；若证伪（ubuntu 首轮绿），则撤回该分析并记录意外。

## 4. C3-D1（ubuntu matrix 取舍）实测证据

（首轮 CI 运行后填写：运行链接、ubuntu/windows 各自通过/失败/skip 计数、失败签名与分类——产品缺陷 or 测试平台分流缺失；最终定案与理由。）

## 5. 顺带修复清单

（随迭代填写：每项注明证据、修复内容、为何不删用例。）

## 6. 后续决策点（本 CR 不开工，仅登记）

- Python 版本矩阵（地板 3.8 与最新版双端覆盖）；
- macOS matrix（dispatcher 的 macOS bash 3.2 语义）；
- required status check（仓库设置变更，issue 明确排除，用户另行操作）；
- CI 绿后是否以此为基础做 release  readiness（未授权话题）。
