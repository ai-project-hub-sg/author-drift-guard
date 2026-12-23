# CR-0002：pre-push 部署可靠性与 installer 安全

| 字段 | 值 |
|---|---|
| 状态 | Slice H hotfix 已合入 main（PR #5）/ **Slice D 已在 `feat/cr-0002-deployment-reliability` 分支实现完毕，待用户复审** |
| 日期 | 2026-12-22（Slice D 实施定案 2026-12-23） |
| 来源 | 从 [CR-0001](CR-0001-contract-v2-conformance.md) 拆出；依据 [CR-0001 审计意见](../audits/CR-0001-audit-opinion.md) §3.6/§4.1 与 [2026-12-22 用户裁决](../decisions/2026-12-22-contract-v2-route.md) |
| 变更类型 | 安装、更新、卸载、多 hook 共存、部署可靠性 |
| 审核门 | hotfix/dispatcher 边界与 Slice H 窄范围 hotfix 已通过；Slice D 由用户 2026-12-23 直接授权实施（见下），**实施结果复审门待用户打开** |
| 当前授权 | [2026-12-23 Slice D 实施授权与定案](../decisions/2026-12-23-cr-0002-slice-d-implementation.md)：授权在分支上直接实现完整 Slice D，C2-D2~D5 按推荐值、C2-D6 测试比较后定案；**不授权 push、开 PR、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook** |

## 0. 一分钟速览

本 CR 解决“装得上、装得新、卸得掉、能和别的 pre-push hook 共存”的问题。它不从属于 §6 conformance 的核心语义；按 [V2-X1](../decisions/2026-12-22-v2-independent-conformance-decisions.md)，Slice D 不阻塞本轮 v2 mechanism conformance，但仍影响真实部署可靠性、运维信心和端到端 dogfooding。

用户已裁决/确认：

1. **先做窄范围 installer 安全 hotfix**：只修危险删除、第三方 hook 覆盖、卸载假成功、worktree hook 路径等止血项。
2. **完整 dispatcher / versioned installer 放入本 CR**：不在 CR-0001 中夹杂实现。
3. **hotfix/dispatcher 边界已确认**：Slice H 可作为独立窄范围安全 hotfix 先行；Slice D 详细设计和实施仍未批准。

关键边界：hotfix 是“别再危险”的最小修复；本 CR 是“以后正确安装/共存/更新/卸载”的完整设计。两者不能混成一个大而模糊的 installer 重写。用户已确认该边界，并授权 Slice H 窄范围 hotfix 可先行；完整 Slice D 仍需另行审核与授权。

## 1. 当前事实

截至 2026-12-22 本地核查：

- `install.sh` 的 `link_dir` 对含 `SKILL.md` 的既有真实目录可能直接 `rm -rf`。
- `install.sh -u` 对多个目标路径无条件 `rm -rf`。
- `install.ps1` 会覆盖已有 `.git/hooks/pre-push`；`-Uninstall` 即使删除失败也可能打印成功。
- 两个安装器都没有更新已安装 hook 的能力，也没有版本/manifest 概念。
- 本仓库 `.git/hooks/pre-push` 是过期 CRLF 快照，证明 hardlink/copy 安装模型无法可靠跟踪源仓库更新。
- worktree 中 `.git` 可能是文件而不是目录，直接拼接 `.git/hooks` 会失败或写到错误位置。
- 作者守卫和 AI 署名守卫都竞争同一个 `.git/hooks/pre-push` 文件，先到者占用后后者无法生效。

## 2. 目标与非目标

### 2.1 目标

- G1：消除 installer/uninstaller 的危险递归删除与误报成功。
- G2：不覆盖或破坏第三方 pre-push hook。
- G3：支持 worktree 的正确 hooks 路径。
- G4：设计并实现 dispatcher/chain，使多个 pre-push hook 能按确定顺序执行。
- G5：设计并实现 versioned payload、manifest、update/status，使安装版本可追踪。
- G6：卸载只移除可证明属于本工具的文件/条目，并能恢复被迁移的第三方 hook。
- G7：覆盖 LF/CRLF、空格/中文路径、Windows PowerShell 5.1 与 Git Bash 行为。

### 2.2 非目标

- 不实现 CR-0001 的 §6 身份漂移语义。
- 不要求 `ai-signature-guard` 同轮修改；只把其现有 hook 作为需要共存的外部 hook。
- 不实现 server-side enforcement。
- 不授权重新安装本仓库自己的 hook；重新安装属于部署动作，需另行确认。
- 不授权 issue 评论或跨仓修改；push/开 PR 以 [2026-12-22 开发启动授权](../decisions/2026-12-22-development-authorization.md) 为准，PR #5 squash merge 以 [2026-12-23 最终复审/merge 授权](../decisions/2026-12-23-final-review-merge-authorization.md) 为准。

## 3. 切片边界

### Slice H：窄范围安全 hotfix（先行）

目标是用最小改动消除当前危险行为，不重设计安装体系。

必须包含：

1. `link_dir` 不得递归删除无法证明属于本工具的目录；遇到未知真实目录时拒绝、备份或要求显式 `--force`。
2. uninstall 不得对目标路径无条件 `rm -rf`；只移除能通过 manifest、所有权标记、链接目标或与已知 payload 精确匹配证明属于本工具的条目，否则警告跳过。
3. `install.ps1` 不得覆盖未知 `pre-push`；存在未知 hook 时必须拒绝并提示迁移/人工处理。
4. uninstall 失败必须非零退出或明确报错，不得打印假成功。
5. hooks 路径必须通过 `git rev-parse --git-path hooks` 解析，支持 worktree。
6. 保持现有单 hook 安装模型，不引入 dispatcher/versioned payload。

明确不做：

- 不迁移既有第三方 hook；
- 不引入 manifest 全量生命周期；
- 不改变 CR-0001 的核心实现；
- 不批量重写 PowerShell/sh 安装器风格。

### Slice D：完整部署可靠性设计（本 CR 主体）

在 hotfix 后另行实施，需独立审核。

## 4. dispatcher/chain 设计约束

推荐布局：

```text
<git-dir>/hooks/pre-push
<git-dir>/hooks/pre-push.d/10-author-drift-guard
<git-dir>/hooks/pre-push.d/20-ai-signature-guard
<git-dir>/hooks/pre-push.d/99-existing
```

要求：

1. dispatcher 捕获 stdin，并把 `"$@"`（remote 名与 URL）和 stdin 原样转发给每个子 hook。
2. 保留子 hook stdout/stderr，不得吞错。
3. 任一子 hook 非零退出则整次 push 失败；不得在子 hook 失败后误退 0。fail-fast 还是运行全部子 hook 后聚合首个非零退出码，作为实施决策点 C2-D6 定案。
4. 子 hook 按确定顺序执行（如 `LC_ALL=C` 排序）。
5. 忽略 `.sample` 与不可执行文件，但输出可见提示。
6. dispatcher 自身必须有明确所有权标记，供安全卸载识别。
7. 空 `pre-push.d` 目录应退出 0。
8. 必须测试 ai-signature-guard 现有 hook 这类依赖 `$1/$2` 和 stdin 的外部 hook 能被正确链式执行。

## 5. 迁移、versioned payload 与 uninstall 设计约束

### 5.1 versioned payload

推荐把本工具核心文件复制到：

```text
.git/hooks/author-drift-guard/
```

并写入 manifest，至少包含：

- 工具 id；
- 版本；
- 文件清单与哈希；
- source version/commit；如需记录来源仓库，优先使用远端身份或用户显式命名，不默认写入本机隐私路径；
- 安装时间；
- entry/dispatcher 布局信息。

安装器应提供：

- `--status` / `-Status`：报告 source 与 installed version 是否一致；
- `--update` / `-Update`：原子更新 payload 与入口；
- 安装/更新前 LF 规范化与校验；
- 空格和中文路径处理。

### 5.2 既有 hook 迁移

1. 如果已有未知 `pre-push`，迁移为 `pre-push.d/99-existing` 前必须保留备份与权限信息。
2. 如果已有文件已是本工具 dispatcher，安装应幂等。
3. 如果未知 hook 无法安全识别或迁移，必须拒绝并给人工指引，不得覆盖。
4. 若先安装本工具 dispatcher，再运行其他工具安装器，后者可能仍因 `pre-push` 已存在而拒绝；README 必须说明手动加入 `pre-push.d/` 的迁移路径。

### 5.3 安全卸载

1. 只删除 manifest 中记录且校验和匹配的文件/条目。
2. 不递归删除未知目录。
3. 如果卸载后只剩 `99-existing`，应恢复为常规 `.git/hooks/pre-push`。
4. 如果文件被用户手工修改，不得静默删除；应提示并停止或要求显式确认。
5. 卸载失败必须返回非零或明确错误，不得假报成功。

## 6. 测试矩阵要求

最低测试：

- 安装 → 更新 → 卸载 → 回滚的完整往返；
- worktree `.git` 文件场景；
- 未知真实目录含 `SKILL.md` 时不被删除；
- 未知第三方 pre-push 不被覆盖；
- 第三方 hook 迁移、参数/stdin/退出码转发；
- 任一子 hook 失败能阻断 push；
- 多个子 hook 顺序稳定；
- 空目录、`.sample`、不可执行文件；
- LF/CRLF 规范化；
- 空格/中文路径；
- Windows PowerShell 5.1 与 Git Bash；
- Python 缺失时 CR-0001 hook fail-closed 与 dispatcher 行为叠加；
- 卸载后第三方 hook 恢复；
- manifest 校验和不匹配时拒绝静默删除。

## 7. 与 CR-0001 的关系

CR-0001 可以先完成接口与核心 conformance 评审，不等待本 CR 全部完成。但以下事情依赖本 CR 或 hotfix：

- 真实项目安装推广；
- 与 ai-signature-guard 同机共存；
- author-drift-guard 在 apd 的端到端 dogfooding；
- 本仓库自身重新安装新版 hook。

## 8. 待实施决策点（已于 2026-12-23 全部定案）

| id | 决策点 | 定案（证据见 [Slice D 实施决策记录](../decisions/2026-12-23-cr-0002-slice-d-implementation.md)） |
|---|---|---|
| C2-D1 | hotfix 是否作为独立 PR 先行 | 已是历史事实：Slice H 随 PR #5 合入 |
| C2-D2 | dispatcher 是否采用 `pre-push.d` 目录 | **采用** |
| C2-D3 | manifest 格式 | **JSON、顶层字段闭集、含文件 sha256**；schema 固化为 `schemas/install-manifest-v1.schema.json` |
| C2-D4 | 迁移未知 hook 的默认行为 | **默认拒绝**；仅显式 `--migrate-existing` / `-MigrateExisting` 迁移，`--force` 不能绕过 |
| C2-D5 | PowerShell/sh 功能对齐程度 | **单一 Python 部署引擎 `hooks/deploy.py`**，两安装器共同委托，安全语义字面一致 |
| C2-D6 | 子 hook 失败时 fail-fast 还是运行全部后聚合 | **运行全部后聚合首个非零退出码（aggregate）**；两变体经同一测试矩阵实跑对比，证据与理由见决策记录 §4 |

## 9. 当前结论

CR-0002 的 hotfix/dispatcher 边界已确认；Slice H 窄范围安全 hotfix 已随 PR #5 合入 main。Slice D 完整 dispatcher/versioned installer 已按用户 2026-12-23 直接授权在 `feat/cr-0002-deployment-reliability` 分支实现：dispatcher/chain、versioned payload + manifest、迁移、安全卸载、update/status 与 §6 测试矩阵用例均已落地。**实施结果待用户复审**；复审通过前不 push、不开 PR、不 merge，CR-0002 不视为完成。
