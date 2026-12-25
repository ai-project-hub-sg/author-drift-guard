# author-drift-guard

防止「名单外作者身份」被不知情 push 到远端的**双层守卫**。

场景：一台设备、一个项目，前后贡献者不同——换过 `git config`、多人共用机器、cherry-pick 他人提交、bot 代提交。push 时历史混着多个作者，用户未必知情。

| 层 | 实现 | 强度 |
|---|---|---|
| 行为约定 | `skill/author-drift-guard/SKILL.md` — agent 在 push 前自查 | 依赖 agent 遵循 |
| Git 强制 | `hooks/pre-push` — git 本机钩子，agent 无法绕过 | 硬性拦截 |

当前实现包含 contract v2 mechanism implementation（Python 核心 + 薄 shell shim），并保留 legacy v1 fallback。用户已于 2026-12-23 完成最终复审；按本项目独立演进口径，当前状态记录为 self-assessed conforming implementation，但不代表上游/第三方认证或 stable release。legacy fallback 下，检出名单外作者且仓库 `AGENTS.md` 无约定时：SKILL 层暂停 push 向用户确认；hook 层直接阻止 `git push`。用户决定以 `⚠️ 贡献者身份约定` 块写入 `AGENTS.md` 顶部。

注意：`AGENTS.md` 中的允许身份名单（roster）是现有兼容机制，不是 contract v2 的推荐终态。contract v2 配置模式把易变 roster 放到项目声明的单一机器可读位置（优先 JSONL 文件），由 `author-drift-guard.json` 指向；`AGENTS.md` 中的 `允许身份：` 仅作为 legacy/迁移格式保留。即使作者在 roster 内，只要与本机 last-push baseline 不一致，仍应提示并人为确认。

只查 **author**，不查 committer（rebase/cherry-pick 天然改写 committer，查了会误报）。

## contract v2 治理文档链（在途）

当前仓库记录 `git-identity-governance` contract v2 conformance 结论与后续部署可靠性治理。阅读顺序：

1. [2026-12-22 推进路线裁决](docs/decisions/2026-12-22-contract-v2-route.md)、[开发启动授权](docs/decisions/2026-12-22-development-authorization.md)、[v2 独立演进裁决](docs/decisions/2026-12-22-v2-independent-conformance-decisions.md)、[最终复审/merge 授权](docs/decisions/2026-12-23-final-review-merge-authorization.md)与[CR-0002 Slice D 实施授权与定案](docs/decisions/2026-12-23-cr-0002-slice-d-implementation.md)：哪些路线已定案、当前授权边界是什么；
2. [CR-0001](docs/changes/CR-0001-contract-v2-conformance.md)：核心行为、接口与验证设计修订草案；
3. [CR-0001 细部设计决策审核单](docs/changes/CR-0001-detail-decision-review.md)：逐项确认记录，含边界例子、推荐选项和推荐原因；
4. [CR-0002](docs/changes/CR-0002-deployment-reliability.md)：installer 安全、dispatcher 与部署可靠性拆分草案；
5. 接口 freeze artifact：[mechanism descriptor v1](docs/interfaces/mechanism-descriptor-v1.md)、[配置 v1](docs/interfaces/author-drift-guard-config-v1.md)、[JSONL roster v1](docs/interfaces/identity-roster-jsonl-v1.md)、[confirmation event v1](docs/interfaces/confirmation-event-v1.md)、[conformance 证据报告](docs/conformance/git-identity-governance-v1.0.0.md)；
6. [用户阅读指南](docs/guides/reading-cr-proposal-audit.md)：如何读懂 CR/推荐/审计/决策记录；
7. [治理文档写作规范](docs/guides/writing-readable-governance-docs.md)：后续修订这些文档时应遵守的写法。

这些文档本身不自动扩大授权；当前有效授权以决策记录为准。PR #5 已 squash merge；CR-0002 Slice D 已授权在 `feat/cr-0002-deployment-reliability` 分支直接实现并待用户复审。仍未授权 release、评论 issue、修改其他仓库、force push、删除分支或重新安装本仓库 hook；Slice D 分支的 push/PR/merge 需另行授权。

<a id="coverage-boundary"></a>

## Coverage boundary（能力边界）

本工具是本地漂移防线，不是身份认证或 server-side authorization。以下边界同时适用于 legacy fallback 与 contract v2 实现；baseline 属于 v2 能力：

- 只有安装了 hook 的仓库与机器才有 git 强制层；agent skill 层依赖 agent 遵循，不是机器保证。当前实现以非 bare worktree 为部署模型；bare repository 没有 worktree 配置/roster/约束区快照，核心会 fail-closed，不得把该形态包装成已覆盖。
- `git push --no-verify`、修改 `core.hooksPath`、删除 hook、GitHub 网页端操作、其他机器 push，以及不执行 git hook 的 GUI/libgit2 客户端都不在覆盖范围内。
- git author 与 git config 都是“自称”的文本事实，不能证明提交真的来自哪台物理设备或哪个人。
- roster 只表示“项目承认这些作者身份合法”，不表示“某台设备只允许推其中某一个身份”；roster 合法性不等于 per-device authorization。
- last-push baseline 来自本机 reflog，只保留与上次 push 本地 reflog writer 精确匹配的新引入 commit author；foreign/cherry-picked author 不会因被搬运而进入 baseline。它只能发现“本次作者与本机上次本地行为身份不一致”的意外漂移；首次推送、新 clone、reflog 过期/gc、`core.logAllRefUpdates=false` 或上次误推已被确认后，无法可靠识别笔记本/台式机身份搞混。
- reflog 没有 push transaction id；同一秒内的独立 push 可能被合并为一个 baseline 时间戳组或导致 ambiguous，单个 push 若跨秒写多个 ref 也可能被拆成多个候选组。reflog 读取失败、存在不可解析行、时间戳倒退或 pre-state 无法可靠重建时，宁可要求人工确认，也不静默回退到更早 baseline。tag-only push 不更新 baseline；删除 ref 不触发检查。
- remote-tracking view 陈旧、目标 remote 缺少标准 branch tracking refspec，或 `pushurl` 与 fetch URL 无法证明指向同一目标时，不再信任 remote-tracking negative refs；按全量扫描降级为一次人为确认。push by URL/path 且无法映射 configured remote 时，同样按无 baseline + 全量扫描降级确认；此时事件中的 commit count 是保守扫描集大小，不保证等于实际新引入数。额外 fetch refspec 不妨碍。
- 配置/roster 权威快照来自 hook 执行时当前 worktree；未提交修改会影响本次判定，hook 不验证这些修改是否包含在待推 commit 中。
- CONSTRAINTS email hygiene 扫描所有 tracked worktree 文件中的标记块；普通文档正文、untracked 普通文档和非 AGENTS 的无标记 legacy 块不扫。标记行必须是独立指令行（可选 Markdown `>` 引用前缀）：裸 `CONSTRAINTS:BEGIN` / `CONSTRAINTS:END` 或完整 HTML 注释 `<!-- CONSTRAINTS:BEGIN -->` / `<!-- CONSTRAINTS:END -->`。行内提及、代码字符串中的转义示例不算标记；形似但无法完整解析的指令行 fail-closed。独立指令行即使出现在文档示例或 fenced code 中也会被当作标记，示例应避免写成独立指令行。标记文件不可读、非 UTF-8、二进制、是 symlink 或 realpath 跳出 worktree 时 fail-closed。
- `AGENTS.md` 是稳定规则入口；contract v2 配置模式推荐机器可读 roster 文件，`agents-md-legacy-lines` 仅是迁移兼容格式。
- Python 3.8+ 是 contract v2 候选实现的硬依赖；安装期会预检，运行时缺失会 fail-closed 并阻断 push。
- 生产 hook 不提供 `AUTHOR_DRIFT_GUARD_ANSWER` 类环境变量自动应答面。Windows 上 native Python 只有在 stdout/stderr 呈现真实终端特征时才使用 `CONIN$/CONOUT$`；mintty、输出被捕获或无控制台环境可能被保守视为无 tty 并阻断，agent-mediated 确认路径不受影响。
- 只有 `ask_each_time` 是 conforming policy。`allow_any` / `require_unify` 是 legacy/non-conforming migration modes；`allow_any` 只豁免名单门，不豁免 baseline 门与结构硬错误，`require_unify` 是更严格的名单门且不表示设备绑定。
- 如需强制的设备绑定、作者认证或平台级强制，需要 commit signing、server-side pre-receive/CI 或平台权限机制；本地 hook 不能替代它们。

## 安装

contract v2 候选实现的 git hook 依赖 Python 3.8+。installer 会先实际执行 Python 版本检查；检测不到可用解释器时拒绝安装 hook，避免把运行时必然失败的钩子装进仓库。

```powershell
# 1. 技能挂载到各 agent 技能库（junction 指向本项目，单份文件多处生效）
powershell -File install.ps1

# 2. 给某个仓库装 git 强制钩子
powershell -File install.ps1 -Repo <repo路径>
```

Git Bash / Linux / macOS 用 `./install.sh`（`-r <repo>` 安装）。

### 部署布局（CR-0002 Slice D）

hook 侧采用 dispatcher/链式布局，多个 pre-push hook 可以共存：

```text
<git-dir>/hooks/pre-push                            dispatcher（本工具所有，带所有权标记）
<git-dir>/hooks/pre-push.d/10-author-drift-guard    本工具链入口
<git-dir>/hooks/pre-push.d/99-existing              迁移的第三方 hook（如有）
<git-dir>/hooks/author-drift-guard/                 versioned payload（含 manifest.json）
```

dispatcher 把 `"$@"` 和完整 stdin 原样转发给 `pre-push.d/` 下每个可执行子 hook（`LC_ALL=C` 顺序）；任一子 hook 失败则全部运行完毕后以首个非零退出码阻断 push。versioned payload 与 manifest 记录文件哈希，使安装版本可追踪、卸载可证明归属。

### 生命周期操作

```powershell
powershell -File install.ps1 -Repo <repo路径> -Status     # 报告安装状态/版本一致性
powershell -File install.ps1 -Repo <repo路径> -Update     # 原子更新 payload 与入口
powershell -File install.ps1 -Repo <repo路径> -Uninstall  # 卸载 hook（恢复迁移的第三方 hook）
```

`./install.sh -r <repo>` 对应 `--status` / `--update` / `-u`。

installer 不覆盖未知第三方 `pre-push`：发现冲突默认拒绝并给人工指引；只有显式 `--migrate-existing` / `-MigrateExisting` 才把既有 hook 迁移为 `pre-push.d/99-existing`（保留备份，链序最后执行）。`-Force` / `-f` 只对归属明确的冲突做备份后重建，**不能**绕过迁移确认——否则第三方 hook 会静默失效。若先装了本工具 dispatcher 再运行其他工具的安装器，后者可能因 `pre-push` 已存在而拒绝；此时可手动把对方的 hook 放进 `pre-push.d/`（建议命名 `20-<工具名>` 之类），或先卸载本工具再按其指引安装后重新安装本工具。

Slice H 时代的扁平安装（`pre-push` shim + `author_drift_guard.py` + `mechanism.json` 直接在 hooks 目录）重新运行 installer 会自动备份并迁移到新布局。

## Consumer 接入与约束区撰写指南

安装 hook 只是强制层部署，不等于完成 contract v2 consumer opt-in。完整接入还需要：机制选举与 repo-local 身份准备、`author-drift-guard.json` 配置、机器可读 roster、decision_log 指针，以及按正确形态撰写 AGENTS 贡献者身份约束区。这些步骤与撰写规则的唯一详细权威是 [skill/author-drift-guard/references/consumer-adoption.md](skill/author-drift-guard/references/consumer-adoption.md)，本文不复制其内容。下游不安装 agents-md-authoring 时也可仅凭该指南完成接入；同时 opt-in 多个治理项目时，该指南第 8 节给出多源头指导冲突的盘点与处置规则。

## legacy 约定语法（当前 `main` 行为）

```markdown
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：允许任意贡献者推送      # 放行
> 约定：push 前必须统一作者     # 检出名单外作者即拦截
> 约定：每次单独询问            # 交互式确认（无 tty 则拦截）
> 允许身份：someone <a@b.com>  # 可有多行；也可只写邮箱 a@b.com
```

该语法描述现有 legacy 行为。新 contract v2 配置模式下，不建议把易变 roster 长期写入 `AGENTS.md`；若声明 `agents-md-legacy-lines`，也只是迁移兼容路径。`允许任意贡献者推送` 与 `push 前必须统一作者` 对应的 machine policy 都是 legacy/non-conforming migration modes；`push 前必须统一作者` 只是更严格的名单门，不表示机器能识别物理设备或做设备绑定。

## 手动等价操作（不用脚本时）

```powershell
mklink /J "%USERPROFILE%\.agents\skills\author-drift-guard" "<本项目路径>\skill\author-drift-guard"
mkdir <repo>\.git\hooks\author-drift-guard
copy hooks\pre-push <repo>\.git\hooks\author-drift-guard\pre-push
copy hooks\author_drift_guard.py <repo>\.git\hooks\author-drift-guard\author_drift_guard.py
copy mechanism.json <repo>\.git\hooks\author-drift-guard\mechanism.json
mkdir <repo>\.git\hooks\pre-push.d
copy hooks\chain-entry <repo>\.git\hooks\pre-push.d\10-author-drift-guard
copy hooks\dispatcher <repo>\.git\hooks\pre-push
```

手动布局缺少 manifest.json，后续 uninstall/update 无法证明归属，会被拒绝；建议始终用 installer。在 worktree、submodule 或自定义 `core.hooksPath` 仓库中，`.git\hooks` 不一定是真实 hook 目录；手动安装前应先运行 `git rev-parse --git-path hooks` 确认目标路径。

支持的技能库目录：`~/.agents/skills`、`%APPDATA%/devin/skills`、`~/.codex/skills`、`~/.claude/skills`。

## 统一作者的历史改写（选「统一改写」时）

```bash
git filter-branch -f --env-filter '
export GIT_AUTHOR_NAME="name" GIT_AUTHOR_EMAIL="a@b.com"
export GIT_COMMITTER_NAME="name" GIT_COMMITTER_EMAIL="a@b.com"
' -- --all
```

已推过远端的需要 `--force`（先确认无协作者基于旧历史）。

## 许可证

本项目采用 **LGPL-2.1-only**。许可证全文见 [LICENSE](LICENSE)；选择证据与“固定 2.1、不自动授权未来版本”的决策记录见 [docs/decisions/2026-12-25-license-selection.md](docs/decisions/2026-12-25-license-selection.md)。要点：原样复制须保留版权与许可声明；修改后的衍生版本须以 LGPL-2.1 发布。
