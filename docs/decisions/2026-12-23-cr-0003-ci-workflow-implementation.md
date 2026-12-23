# 决策记录：CR-0003 CI 测试工作流实施授权与实测证据（2026-12-23）

| 字段 | 值 |
|---|---|
| 状态 | 实施完成，两平台 CI 全绿，**待用户复审** |
| 日期 | 2026-12-23 |
| 决策人 | 用户 |
| 关联 | [CR-0003](../changes/CR-0003-ci-test-workflow.md)、[issue #7](https://github.com/ai-project-hub-sg/author-drift-guard/issues/7)、[CR-0002](../changes/CR-0002-deployment-reliability.md)、[CR-0002 Slice D 实施决策记录](2026-12-23-cr-0002-slice-d-implementation.md) |
| 授权边界 | 授权在 `feat/cr-0003-ci-test-workflow` 分支实现、push 并开 PR、以 PR 为测试床迭代修复 CI 暴露的问题；**不授权** merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook |

## 0. 一分钟速览

CR-0003 已实施完成，第二轮 CI 两平台全绿（windows 161 ok/2 skip、ubuntu 156 ok/7 skip）。首轮 CI 如静态预测捕获两处预存产品缺陷（ubuntu 的 payload x 位、windows 的 PSModulePath 干涉），均已按「修产品不删用例」修复并新增回归测试。C3-D1（ubuntu matrix 取舍）定案方案 (a) 双平台，理由与证据见 §6。

过程回放：用户开立 issue #7 指示引入 CI 工作流，并在会话中明确「本机没有 WSL 也不使用本机 WSL，你可以直接开一个 PR 来进行 CI 测试」。据此 ubuntu matrix 取舍以 PR 首轮 CI 为实测证据来源——这正是 issue「需实测后定案并记录理由」的落地方式；静态分析先验记录的缺陷预测（§3）被首轮红色逐字证实，修复后第二轮转绿。用户复审前不 merge。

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

## 4. 首轮 CI 实测证据（2026-12-23，run [51256878167](https://github.com/ai-project-hub-sg/author-drift-guard/actions/runs/51256878167)）

两平台基础设施全部正常：checkout、setup-python 3.12、LF 验证步骤均绿，矩阵、权限、并发配置工作正常。失败全部集中在测试步骤：

| 平台 | 结果 | 失败签名 |
|---|---|---|
| ubuntu-latest | 151 ok / 3 FAIL / 7 skipped（14.2 秒） | 3 个 e2e push 用例，全部同一根因：`exec: .../author-drift-guard/pre-push: Permission denied` |
| windows-latest | 160 ok / 1 FAIL（134.7 秒） | `test_ps_uninstall_removes_exact_legacy_payload_copy`：`Get-FileHash is not recognized`（install.ps1:74） |

### 4.1 P1 预测证实（exec 位缺陷）【已核实-动态】

ubuntu 失败签名与 §3 静态预测逐字吻合：chain entry `exec` payload `pre-push` 时 EACCES。三个失败用例的分类：

- `test_e2e_clean_push_passes_and_guard_runs`、`test_e2e_migrated_third_party_hook_receives_args_and_stdin`：期望 push 成功，被缺陷阻断——产品缺陷直接证据；
- `test_e2e_python_missing_chain_fail_closed_blocks_push`：push 确实被阻断（测试断言的前半成立），但阻断原因是 x 位而非 python 缺失 fail-closed，断言的 `fail-closed` 字样缺失——同一根因的连带失败，非独立缺陷。

**这是真实产品缺陷而非测试噪音**：Linux/macOS 上经 installer 部署的守卫会 fail-closed 阻断一切 push。Windows 本机 161/161 全绿覆盖不到的原因如 §3 所述（MSYS x 位语义是模拟的）。顺带佐证：ubuntu 上 dispatcher 机制、迁移、LF/CRLF、中文/空格路径、worktree 等其余 151 个用例全绿，包括全部 bash 重依赖用例——证明套件与 dispatcher 的 POSIX 语义在真 Linux 上基本健康；7 个 skip 全部为 PS 安装器用例按既存 gate 语义跳过（`os.name != "nt"`）。

### 4.2 windows 意外失败：pwsh→powershell 模块路径干涉【已核实】

**根因**：GitHub Actions windows runner 的默认 shell 是 pwsh 7。pwsh 启动时把 PS7 模块路径 prepend 进自己的 `PSModulePath` 并导出给子进程（本机实测：cmd 子进程可见污染后的值）；链条 pwsh → python → `powershell.exe` 5.1 继承被污染的 `PSModulePath`，5.1 自动加载按序命中不兼容的 PS7 模块清单，`Get-FileHash`（Microsoft.PowerShell.Utility）报 not recognized。该干涉已被独立记录（PowerShell/PowerShell discussion #24630、actions/runner-images#225）。本机（Win11 5.1.26100）未复现——本机构建的 powershell.exe 启动时会重建模块路径，runner 镜像（Server）行为不同；这正说明该缺陷只能在 CI 环境暴露。

**这是真实产品缺陷而非测试噪音**：真实用户完全可能在 pwsh 7 终端里调用 `powershell -File install.ps1`（README 指示用 Windows PowerShell 5.1），同样命中。`Get-Command` 等引擎内建 cmdlet 不受影响（其余 PS 用例全绿），失败的只有 manifest 导出型 Utility cmdlet 哈希路径。

## 5. 顺带修复清单（首轮证据驱动，修产品不删用例）

| # | 修复 | 证据 | 内容 |
|---|---|---|---|
| F1 | `hooks/deploy.py` payload shell 文件补 x 位 | §4.1 ubuntu 红 | install 与 update staging 两条 payload 写入路径对 `SHELL_PAYLOAD_NAMES` 成员传 `executable=True`；内容哈希不变，Windows/MSYS 无语义变化 |
| F2 | `install.ps1` PSModulePath 自保 | §4.2 windows 红 | 脚本入口（PS<7 时）剥除组件名为 `PowerShell` 的 PS7 模块路径项、确保 `$PSHOME\Modules` 在场；仅进程内生效；本地验证：语法解析通过、剥除逻辑单测正确（3 条 PS7 项全剥、3 条 WindowsPowerShell 项全留）、污染环境端到端哈希路径 rc=0 |
| F3 | `tests/test_deploy.py` 新增 POSIX x 位回归测试 | 防回归 | `PosixExecutableBitTests`：`os.name == "posix"` gate，断言 install 后/update 后 dispatcher、chain entry、payload pre-push 均带 x 位；Windows 上按 skipUnless 语义跳过——是平台分流而非删用例 |

未删除、未弱化任何既有用例；三处修复均不改变 Windows 既有语义（本地全套件复跑证据见提交前验证）。

## 6. C3-D1（ubuntu matrix 取舍）定案：方案 (a) 双平台

第二轮 CI（run [51261547366](https://github.com/ai-project-hub-sg/author-drift-guard/actions/runs/51261547366)，commit `9c51800`）两平台全绿【已核实】：

| 平台 | 结果 | skip 明细 | 测试步骤时长 |
|---|---|---|---|
| windows-latest | 161 ok / 0 FAIL / 2 skipped（共 163） | 2 个 POSIX x 位回归用例按 `os.name` gate 跳过，原因日志可见 | 约 2.5 分钟 |
| ubuntu-latest | 156 ok / 0 FAIL / 7 skipped（共 163） | 7 个 PS 安装器用例按 `powershell + os.name == "nt"` 既有 gate 跳过，原因日志可见；2 个 POSIX x 位回归用例**实跑通过** | 约 13 秒 |

定案 **(a) 双平台 matrix**，理由：

1. ubuntu 覆盖在首轮即捕获一处 windows 全绿无法发现的预存产品缺陷（§4.1）——正是 issue 第 2 条预言的「最有价值」验证，实证成立；
2. 修复后 ubuntu 仅剩 7 个 skip，全部是既存 gate 的正当平台分流（Windows PowerShell 不存在于 Linux），无一是为绿而删/弱化；
3. 成本可忽略：ubuntu 全程约 1.5 分钟，远低于 10 分钟预算；fail-fast: false 保证两平台证据互不取消。

方案 (b)（仅 windows）被否：会让 §4.1 类 POSIX 部署缺陷重新失去任何保障；方案 (c)（ubuntu 核心子集）被否：实测证明 ubuntu 可以跑全集，无需缩减。

## 7. 后续决策点（本 CR 不开工，仅登记）

- Python 版本矩阵（地板 3.8 与最新版双端覆盖）；
- macOS matrix（dispatcher 的 macOS bash 3.2 语义）；
- required status check（仓库设置变更，issue 明确排除，用户另行操作）；
- CI 绿后是否以此为基础做 release readiness（未授权话题）；
- install.sh 的 symlink 分支在 macOS 上的实际行为（同 macOS matrix 一并考虑）。
