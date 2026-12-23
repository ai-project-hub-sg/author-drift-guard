# CR-0001：`git-identity-governance` contract v2 conformance 适配

| 字段 | 值 |
|---|---|
| 状态 | 细部语义已批准 / 接口冻结与开发已授权 / 独立 v2 裁决已完成 / 用户最终复审通过 / self-assessed conforming / squash merge 已授权 |
| 日期 | 2026-12-22（初稿 2026-12-19） |
| 来源 issue | [author-drift-guard#3](https://github.com/ai-project-hub-sg/author-drift-guard/issues/3)（normative 需求）；[author-drift-guard#4](https://github.com/ai-project-hub-sg/author-drift-guard/issues/4)（推进路线） |
| 取代/关联 | #1 已被 #3 取代；PR #2 是 §6.1/6.2 方向的 partial/reference 实现；dispatcher/versioned installer 拆为 [CR-0002](CR-0002-deployment-reliability.md) |
| 变更类型 | 行为语义、实现架构、对接接口、验证体系 |
| 审核门 | 高层路线、细部语义、接口冻结、开发启动与用户最终复审已通过；**squash merge PR #5 已授权**；跨仓/完整 installer 重设计仍未授权 |
| 审计意见 | [CR-0001 审计意见](../audits/CR-0001-audit-opinion.md)（2026-12-19 原审计：“修订后批准”；不是对本修订草案的复审） |
| 用户裁决 | [2026-12-22 contract v2 推进路线裁决](../decisions/2026-12-22-contract-v2-route.md) |
| 细部审核单 | [CR-0001 细部设计决策审核单](CR-0001-detail-decision-review.md)（逐项确认记录） |
| 当前授权 | 见 [2026-12-22 开发启动授权](../decisions/2026-12-22-development-authorization.md)与[2026-12-23 最终复审/merge 授权](../decisions/2026-12-23-final-review-merge-authorization.md)：授权 push/开 PR、接口冻结、开始开发、更新 conformance 状态并 squash merge PR #5；**不授权 release、评论 issue、修改其他仓库、force push、删除分支或重新安装本仓库 hook** |

## 0. 一分钟速览

本 CR 目标：把 `author-drift-guard` 改造成 `git-identity-governance` v1.0.0 §6 的 mechanism implementation。本轮按用户独立裁决评价是否满足 v2；协议侧协同或上游认可不是当前 blocker，未来分歧另开 issue/CR。

阅读提示：本节略超默认 3 分钟预算，因为身份模型边界、已完成细部裁决和剩余授权门必须同屏；只想判断能否实施，读最后一段和 §12。

用户已拍板的高层路线：接受 issue #4 独立推进；采用 Python 3 标准库核心 + 薄 shell shim，Python 缺失必须 fail-closed；PR #2 不原样合并，只作 partial/reference；dispatcher/versioned installer 拆入 CR-0002，installer 危险删除/覆盖先做窄范围 hotfix。

细部审核进度：15 个细部决策点已全部按推荐 A 裁决；后续 [v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 已取代/细化 D4、D11、D13、D16。接口 artifact 已冻结；用户已于 2026-12-23 完成最终复审，并授权状态更新与 squash merge PR #5。

核心口径：roster 内身份不免 baseline；baseline 采用 reflog 辅助过滤的 local-author baseline；roster 推荐 JSONL 且 `AGENTS.md` 仅 legacy/迁移兼容；不增加“本机自述身份”检查层；严格配置/JSONL schema；扫描所有 tracked CONSTRAINTS 标记块；保守扫描降级；当前 worktree 权威快照；事件严格去身份化且 reason 入库前预览；版本仍保持 `0.x`；状态为 self-assessed conforming，但不宣称 stable release。工具核心仍是 git config + roster + baseline 的漂移检测，不能证明物理设备。细节见 §5，裁决状态见 §12。

当前授权状态：CR-0002 边界已确认；push 当前分支/开 PR、冻结接口、开始开发、conformance 状态更新和 squash merge PR #5 已获授权。CR-0002 Slice H 已作为窄范围 installer 安全 hotfix 实施；完整 dispatcher/versioned installer 仍归 Slice D。

仍未授权：release、force push、删除分支、评论 issue、修改其他仓库、重新安装本仓库 hook，以及 CR-0002 完整 Slice D。

## 1. 背景与事实基线

### 1.1 协议背景

`agents-md-authoring` 的 contract v2 采用四层模型：

1. core protocol：定义 capability / mapping / evidence / coverage 语义；
2. named profile：`git-identity-governance` v1.0.0 定义作者身份与漂移治理 obligations 和 mechanism conformance；
3. implementation tool：本仓库位于该层，可作为 `git-identity-governance:identity_drift_enforcement` 的候选实现；
4. project instance：具体项目 opt-in profile、声明 mapping、产生 coverage。

本 CR 的 normative target 是 `git-identity-governance` v1.0.0 spec prose，sha256：

```text
4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c
```

profile 不指定实现技术路线；任何被映射到 `git-identity-governance:identity_drift_enforcement` 的机制都必须满足 spec §6 的语义行为。issue #3 明确：本仓库可作为首个 implementation conformance 验证候选，但是否承接、何时承接由本仓库自主决定。issue #4 进一步明确：本仓库按 pinned spec hash 独立推进，不等待 consumer 仓库。

### 1.2 本仓库当前事实

截至 2026-12-22 本地核查：

- `main` 与 `origin/main` 同步，HEAD 为 `6d9b997`。
- `main` 仅包含双层守卫源码、安装脚本和说明文档；没有测试、CI、版本文件、mechanism descriptor、conformance 报告或结构化确认事件输出。
- `main` 的 `hooks/pre-push` 仍是旧语义：新 ref 扫描该 ref 全部历史；合法身份只取当前 git config 与 `AGENTS.md` `允许身份：` 行；无 last-push baseline；无结构硬报错。
- 本仓库 `.git/hooks/pre-push` 当前既不是 `main` 版本，也不是 PR #2 最终版本的字节形态，而是接近 PR #2 的旧 CRLF 快照；说明现有 hardlink/copy 安装模型无法可靠跟踪源仓库更新。
- `docs/contract-v2-conformance-cr` 分支已在 2026-12-22 开发启动授权后 push 到 `origin`，PR #5 已创建；2026-12-23 用户最终复审通过并授权 squash merge。

### 1.3 PR #2 的准确定位

PR #2 实现了 issue #1 移交的两个方向：

- 扫描范围改为本次 push 对目标远端新引入的提交；
- 引入 reflog `update by push` 还原的 last-push baseline。

但它不是完整 conforming implementation，且不得原样合并：

1. 其“`允许身份` 内身份免 baseline 检查”语义违反 profile §6.2.2 / §6.3：即使作者在合法集合内，与 baseline 不一致也必须提示并人为确认。
2. 无 baseline 时当前实现静默通过；规范措辞是“仅提示，不拦截”。
3. 未实现 §6.3 三类结构硬报错。
4. 未提供机制标识、确认留痕输出、conformance 证据报告、触发覆盖声明。
5. 未覆盖 §6.4 防回泄的机器验证证据。
6. `AUTHOR_DRIFT_GUARD_ANSWER=yes` 可绕过人为确认；该接口不得进入主线。
7. “允许任意贡献者推送”会提前退出，连带跳过 baseline 与结构检查；该语义不得继承。

PR #2 的“15/15 测试通过”也不能作为可靠证据：本机普通执行为 15/15，是因为系统级 Git 配置设置了 `init.defaultBranch=main`；在隔离全局/系统 Git 配置后复跑为 14/15，T4 失败。T1 的准备推送失败会被脚本吞掉，在默认分支不是 `main` 的环境下形成空转测试。结论：PR #2 的测试脚手架必须先加固，再映射到新测试体系。

### 1.4 首个真实集成对象

`ai-project-discovery` contract-v2 dogfooding 已把本仓库识别为 layer-3 缺口，并把本仓库适配后的首个集成测试对象定位为 `ai-project-discovery`。截至审计时，该项目的 roster 迁移仍位于未提交 worktree；因此本 CR 的所有集成测试必须使用固定合成 fixture 或 pin commit，不得依赖该实时工作区。

## 2. 问题陈述

当前需要解决的不是单一 hook bug，而是四层协议下的 implementation conformance 问题：

1. **行为语义缺口**：扫描、baseline、结构硬报错、确认处置、防回泄尚未完整满足 spec §6。
2. **对接接口缺口**：项目侧无法稳定引用机制，也无法把确认事件原样落入事先声明的 decision_log。
3. **验证证据缺口**：现有测试只证明 PR #2 的两个修正方向，不能逐条支撑 §6 conformance 审核。
4. **legacy 兼容与 roster 权威缺口**：`AGENTS.md` 是稳定规则入口，不适合作为易变 roster 的推荐长期权威；现有 `AGENTS.md` roster 用户仍需要迁移路径，新 profile 项目应能使用 JSONL 或等价机器可读 roster 格式。
5. **部署可靠性缺口**：hook 与其他 pre-push 工具冲突，安装后可能过期，卸载逻辑存在危险路径。该缺口拆入 CR-0002；本 CR 只声明接口与边界，不在此实现完整部署体系。

## 3. 目标与非目标

### 3.1 目标

- G1：实现 spec §6.1/6.2/6.3/6.4 的最低行为要求。
- G2：提供稳定、可版本化的 mechanism 标识与项目侧 mapping 参考描述。
- G3：提供 decision_log 可落库的确认事件输出，且入库事件无条件不含被拒/抹除身份细节。
- G4：支持机器可读 roster/配置模式，并把 legacy `AGENTS.md` `允许身份：` 限定为迁移兼容格式，明确迁移与冲突规则。
- G5：建立逐条 conformance 测试矩阵和自包含证据报告。
- G6：如实声明触发覆盖边界与残余缺口，不夸大为服务端或全局强制。
- G7：为 `ai-project-discovery` 首个集成验证预留可执行路径；集成输入必须是固定 fixture 或 pin commit。

### 3.2 非目标

- 不在本 CR 实现 dispatcher、versioned payload、完整 installer 重设计；这些属于 CR-0002。
- installer 安全 hotfix 是独立先行小修复，不改变本 CR 的核心语义范围。
- 不要求或预设 `ai-signature-guard` 同轮修改。
- 不修改 upstream profile/core 文本；若发现 spec 冲突或协同分歧，本项目按已批准独立裁决实现，并把上游/consumer 协调另开 issue/CR，不循环等待。
- 不实现 consumer validation；coverage 生成仍归 `ai-project-discovery` 等 consumer。
- 不承诺拦截 GitHub 网页端、其他机器、`--no-verify` 或删除/绕过 hook 的 push。
- 不提供设备认证、作者认证或 server-side authorization；git config 与 author 字段只是自称，不能用本地 hook 证明物理设备。
- 不增加“本机自述应使用什么身份”的 device-local push policy 核心层；严格设备绑定需要 commit signing、server-side pre-receive/CI 或平台权限机制，超出本 CR。
- 不把本仓库自己的 `AGENTS.md` 约束区改造纳入本 CR；如需 dogfooding，另行授权。
- 不授权 issue 评论、release、跨仓修改或远端设置变更；push/开 PR 与开发启动以 [2026-12-22 开发启动授权](../decisions/2026-12-22-development-authorization.md) 为准，squash merge PR #5 以 [2026-12-23 最终复审/merge 授权](../decisions/2026-12-23-final-review-merge-authorization.md) 为准。

## 4. 规范要求映射

| spec / issue 要求 | 本 CR 对应设计 | 验收证据 |
|---|---|---|
| §6.1 任何推送提交的 push 触发 | pre-push hook + skill 触发规则；deletion-only 先退出 | 多 remote、分支、tag、首发、强推、删除 ref、混合更新/删除用例 |
| §6.1 扫描新引入提交 | `git rev-list <tips> --not --remotes=<target-remote>` 语义；URL/path 降级规则 | 平台 merge、本地 merge、首发、多 ref、tag、push-by-URL/path、stale view 用例 |
| §6.1 只查 author | 仅 `%an <%ae>` | committer 漂移不误报用例 |
| §6.2 合法集合 = config ∪ roster | config/roster parser 统一产出合法集合；精确匹配规则 | legacy 与 JSONL roster、纯 email、未设置 config 用例 |
| §6.2 last-push baseline | reflog `update by push` 尽力重建上次 push 新引入作者，并只保留与本地 reflog writer 精确匹配的 author；不确定则 ambiguous/confirmation | config drift、自愈、无 baseline、foreign-only cherry-pick、新分支历史排除、多 ref writer 冲突、tag-only 用例 |
| §6.2 合法集合内漂移仍确认 | roster 不免 baseline；`allow_any` 也不免 baseline | roster 内身份切换确认、`allow_any` baseline 用例 |
| §6.3 email token 结构硬报错 | 约束区扫描；legacy policy block 兼容扫描 | email 等于 config 也硬失败、scp 风格 URL、块外邮箱不误报用例 |
| §6.3 repo-local 缺 local user.* 硬报错 | 配置模式声明 + `git config --local` 检查；legacy 模式跳过 | local/global/transition/per-commit-c/equivalent 用例 |
| §6.3 roster 多权威或不可解析硬报错 | roster source 唯一性与格式 validator | 多 source、override 冲突、坏 JSONL、坏 legacy 行、未知 format 用例 |
| §6.3 四条处置闭集 | hook 交互确认 + skill/agent 执行 roster/改写/登记 | 四条路径端到端用例 |
| §6.4 防回泄 | 人类面板与入库事件分离；事件无条件去身份化；reason 脱敏 | 改写/拒绝路径无身份残留测试 |
| issue #3 机制标识 | `mechanism.json` + README mapping 示例 | descriptor 静态校验与版本一致性测试 |
| issue #3 确认留痕输出 | 结构化 confirmation event block | 字段完整性、schema、无泄漏测试 |
| issue #3 conformance 证据 | `docs/conformance/` 自包含矩阵 | 条款到测试 ID 逐条映射 |
| issue #3 触发覆盖声明 | README + conformance 报告固定小节 | 审核确认无夸大措辞 |

## 5. 修订后设计

### 5.1 总体架构与 Python 硬依赖

采用：

```text
hooks/pre-push                  # 薄 shim / dispatcher entry（CR-0002 前的单 hook 入口）
hooks/author_drift_guard.py     # Python 3 标准库核心实现
skill/author-drift-guard/SKILL.md
mechanism.json
docs/conformance/
tests/
```

技术约束：

1. 最低 Python 版本为 3.8；只使用标准库；不联网。
2. shim 依次探测 `python3`、`python`、`py -3`，并验证候选项真能执行 `--version` 与核心文件，避免 Windows Store 占位别名误判。
3. 安装器在安装时预检 Python；找不到时不得安装会静默失效的 hook。
4. 运行时找不到 Python 或 Python 执行失败时，hook 必须 fail-closed，输出明确错误并阻断 push。
5. 读取 `AGENTS.md`、配置文件、roster 使用 UTF-8/UTF-8-SIG 兼容；终端输出前把 stdout/stderr 重配为 UTF-8，避免 cp936/gbk 控制台崩溃。
6. hook 与 SKILL/agent 层必须调用同一套扫描/校验逻辑。核心提供只读 CLI 子命令（至少 `check` / `scan` / `--version`），SKILL 不维护第二套语义实现。
7. Python 硬依赖必须写入 README、coverage boundary 与 conformance 报告。
8. git 调用必须显式解析 `--show-toplevel` 与 `--git-common-dir`（worktree 的 reflog 在 common dir），正确处理相对路径、SHA-1/sha256 对象格式、`safe.directory` 等环境异常，并给出清晰错误。

选择 Python 的理由：§6.3 需要可靠解析 JSONL roster、约束区、email token、结构化事件输出。继续扩展 shell/grep/sed 会放大编码与 quoting 风险；本仓库历史已经出现过 msys grep 多字节误解析。shell + awk 可作为低能力 legacy 路线，但不得声称可靠支持任意 JSONL/JSON/结构化事件，因此不作为完整 conformance 路线。

### 5.2 mechanism 标识

新增 `mechanism.json`，示例骨架：

```json
{
  "mechanism_type": "author-drift-guard.mechanism",
  "id": "author-drift-guard",
  "version": "0.1.0",
  "capability": "git-identity-governance:identity_drift_enforcement",
  "kind": "mechanism",
  "carrier": {
    "source": {
      "hook": "hooks/pre-push",
      "core": "hooks/author_drift_guard.py",
      "skill": "skill/author-drift-guard/SKILL.md",
      "installers": ["install.ps1", "install.sh"]
    },
    "installed": {
      "payload_dir": "<git-dir>/hooks/",
      "entry": "<git-dir>/hooks/pre-push"
    }
  },
  "profile": {
    "id": "git-identity-governance",
    "version": "1.0.0",
    "spec_sha256": "4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c"
  },
  "coverage_boundary_ref": "README.md#coverage-boundary"
}
```

规则：

- 完整 conformance 证据前版本使用 `0.x`，不得宣称 stable conforming release。
- `mechanism.json` 是机制版本的单一机器来源；`--version`、事件中的 mechanism version、descriptor 静态校验必须一致。
- `coverage_boundary_ref` 的 anchor 存在性纳入测试。
- README 可提供项目侧 coverage mapping 示例，但该示例不是项目治理决策本身。

### 5.3 目标项目配置契约

新增仓库根级版本化机器配置 `author-drift-guard.json`。它是本工具的**机器指针与执法配置**，不是项目治理决策的第二权威；项目仍应在 decision_log / governance 文档中记录机制选举、roster 权威位置和确认记录格式。

`AGENTS.md` 是稳定规则入口，不是易变实例数据的推荐长期载体。因此配置模式新项目的推荐 roster 形态是机器可读 JSONL；`agents-md-legacy-lines` 只用于兼容既有仓库或受控迁移。上游规范并不禁止 `允许身份：` roster 行存在于项目文档中，但本实现不应把“继续写入 `AGENTS.md`”包装成 contract v2 推荐终态。

版本 1 使用闭集 schema：未知字段、未知 version、错误类型、重复 JSON 字段一律 fail closed；`version` 必须是数字 `1`，字符串字段不得为空。必填字段为 `version`、`identity_mechanism`、`decision_log`；`policy` 可选且默认 `ask_each_time`，`transition_state` 默认 `false`，`roster` 与 `decision_ref` 可选。`roster` 对象只允许 `format`/`path` 两键且均必填；`decision_log` 对象只允许 `path`/`section` 两键且均必填。示例：

```json
{
  "version": 1,
  "identity_mechanism": "repo-local-config",
  "transition_state": false,
  "policy": "ask_each_time",
  "roster": {
    "format": "identity-roster-jsonl-v1",
    "path": "governance/identity-roster.jsonl"
  },
  "decision_log": {
    "path": "docs/GIT_GOVERNANCE.md",
    "section": "变更日志"
  },
  "decision_ref": "docs/GIT_GOVERNANCE.md#identity-mechanism"
}
```

字段语义：

1. `identity_mechanism` 闭集：`repo-local-config` / `per-commit-c` / `equivalent`。机器检查矩阵为：
   - `repo-local-config`：检查 `git config --local user.name/user.email`；任一缺失或为空时，在 `transition_state=false` 下硬报错；
   - `per-commit-c`：跳过 repo-local 硬检查；本工具不逐 commit 验证 `-c` 是否真实使用，项目侧 decision_log/human review 负责证明机制选择；
   - `equivalent`：跳过 repo-local 硬检查；此时 `decision_ref` 必填并应指向等价机制的显式决策，缺失按配置结构错误处理；机制本身无法在 implementation 层机器证明等价性。
2. `transition_state` 默认 `false`；只允许与 `repo-local-config` 组合。为 `true` 时跳过 repo-local 硬错误，但每次 push 输出迁移提示；与其他机制组合属于配置结构错误。
3. `policy` 闭集：`allow_any` / `require_unify` / `ask_each_time`，默认 `ask_each_time`。只有 `ask_each_time` 是 conforming policy；`allow_any` 与 `require_unify` 保留为明确标注的 legacy/non-conforming migration modes。
   - `allow_any`：所有作者视为通过名单门，但 baseline 门和结构硬错误仍执行。
   - `require_unify`：结构检查和 baseline 门照常执行；名单门中，作者不在合法集合（当前 config ∪ roster）时按政策硬阻断，不提供“yes 放行”。该硬阻断不是人为确认，不输出 confirmation event。roster 内作者仍属合法集合；若其与 baseline 不一致，仍按 baseline 门提示并人为确认。该语义保留 legacy“允许身份可作为显式例外”的兼容行为；它只是更严格的名单门，不表示设备绑定、物理设备识别或作者认证。
   - `ask_each_time`：命中后暂停并由人选择四条处置之一。
4. `roster` 可选但建议显式声明。配置模式新项目推荐 `identity-roster-jsonl-v1`；`agents-md-legacy-lines` 仅作 legacy/迁移兼容格式。`roster.format` 闭集为 `agents-md-legacy-lines` / `identity-roster-jsonl-v1`；未知 format 硬报错。`roster.path` 与 `decision_log.path` 必须是相对仓库根的 UTF-8 路径，不得为绝对路径或使用 `..` 跳出仓库。`agents-md-legacy-lines` 的 `path` 必须指向含 `允许身份：` 行的 legacy 格式文件；它可以是 AGENTS 文件，也可以是迁移期显式声明的其他文档文件。文件缺失或不可读时硬报错；只有该声明文件中的 roster 行有效。配置存在时，roster 只认配置声明的位置与格式；未声明 roster 时视为空 roster，此时 AGENTS* 约束区/legacy 约定块或其他 tracked CONSTRAINTS 标记块中被识别出的 `允许身份：` 行按未声明 roster/多权威结构错误处理；普通正文示例不扫描、不纳入 roster。
5. `decision_log` 在配置模式下必填，用于说明事件应落入的位置；本工具只输出事件与落库配方，不擅自修改目标项目 decision_log。
6. `decision_ref` 可选，指向项目 decision_log 中机制选举/roster 权威的决策记录，支撑可追溯性。它不能机器证明自然语言决策与配置文件始终一致；若二者失步，hook 机械上按配置文件执行，项目治理层必须把失步视为待修正问题。
7. 配置模式下，legacy `约定：` 行不再参与策略解析，只可作为人类说明；避免自然语言长句被误解析成旧三枚举。

无 `author-drift-guard.json` 时为 legacy 模式：

- 沿用 `AGENTS.md` / `AGENTS.override.md` 约定块解析与三枚举策略；
- 该模式只用于兼容既有仓库，不代表建议新项目继续把易变 roster 长期写入 `AGENTS.md`；
- 仅执行 legacy 适用的结构检查（约束区/legacy 块 email hygiene、roster 行语法、roster 单一性）；
- 不执行 repo-local 硬检查，不读取外部 JSONL roster；
- legacy 模式不是完整 profile 配置模式，必须在文档和 coverage 中明确边界；
- legacy 模式每次 push 输出简短的非阻断迁移提示；提示本身不得变成阻断，也不得通过隐藏开关或环境变量静默关闭。

权威快照来源：初版读取 hook 执行时的当前 worktree 文件，而不是逐个待推 tip 中的 blob。这与 legacy 行为兼容，也避免多 ref push 中不同分支配置冲突；代价是未提交的配置/roster 修改会影响本次判定。项目治理层仍应要求 roster/decision_log 修改入库，但本 hook 不把“该修改已包含在待推 commit”作为机器前置条件。此边界必须写入 coverage；若上游或后续评审要求以 tip blob 为权威，应另开变更。

迁移映射：

| legacy 约定 | 配置模式 `policy` |
|---|---|
| `允许任意贡献者推送` | `allow_any` |
| `push 前必须统一作者` | `require_unify` |
| `每次单独询问` | `ask_each_time` |

### 5.4 `identity-roster-jsonl-v1` 支持格式

`identity-roster-jsonl-v1` 是本实现支持的输入格式名称；它映射到文件 `_meta` 中的 `format: "identity-roster"`、`version: 1`，不是字面比较配置文件里的格式名。

格式要求：

1. 文件必须存在、可读、为 UTF-8/UTF-8-SIG；JSONL 每行一个 JSON 值。
2. 首行必须是对象且含 `_meta`；`_meta` 必须是对象。
3. `_meta` 键闭集：`format`、`version`、`authority`、`mutation_policy`。
4. `_meta.format` 必须是字符串 `identity-roster`；`_meta.version` 必须是数字 `1`；`authority` 与 `mutation_policy` 必须为非空字符串。四键均必填，且不得重复 JSON 字段。`authority`/`mutation_policy` 是给人和项目治理审计使用的显式声明，不是 hook 机器 adjudicate 的枚举；hook 只检查存在性、类型与非空，不判断自然语言内容是否充分。
5. 数据行必须是对象，字段闭集：`name`（必填）、`email`（必填）、`context`（可选）、`added`（可选）。
6. 数据行不得含 `_meta`；未知字段、缺必填字段、重复 JSON 字段、非对象行均为格式错误。`name`/`email` 必须为非空字符串，`context`/`added` 若存在必须为字符串。
7. 不允许空行。最后一行末尾的单个 LF/CRLF 视为正常行结束符，而不是空行；连续空行或 whitespace-only 行视为硬错误。
8. `name + email` 对不得重复。
9. `email` 必须匹配保守 email 形：`^[^@\s]+@[^@\s]+$`。
10. 文件缺失、不可读、非 JSON、首行非 `_meta`、未知 format/version、数据行含 `_meta`、重复 JSON 字段、重复条目、非法 email、空行均硬报错。

该格式规格必须在本仓库 `docs/` 中自包含文档化；可以引用 apd 作为首个使用例，但不得把 apd 实时工作区当作 schema 权威或测试输入。

### 5.5 合法集合与匹配规则

先固定三类事实的地位：

1. 当前 git config 是“本机当前自称使用什么身份”，不是设备证明或作者认证。
2. roster 只表示“项目承认哪些作者身份合法”，不表示某台设备只允许推其中某一个身份。
3. last-push baseline 是“本机上次实际推送”的连续性证据；它能发现与上次不一致的漂移，但在首次推送、新 clone、reflog 失效或误推已被确认后，无法可靠识别笔记本/台式机身份搞混。

因此，核心检查模型就是当前 git config、项目 roster、last-push baseline 三者组合；不增加另一份“本机自述应使用什么身份”的 device-local push policy 层。该组合用于防误操作和留痕，不能替代 commit signing、server-side pre-receive/CI 或平台授权。

合法作者集合 = 当前 git config 身份 ∪ roster。

匹配规则：

1. Git author 统一表示为 `%an <%ae>`。
2. 当前 config 只有在 `user.name` 与 `user.email` 都非空时才加入合法集合；任一缺失时不得拼出 `" <>"` 参与误匹配。
3. JSONL roster 条目按 `name <email>` 精确匹配；不大小写折叠。
4. legacy `允许身份：name <email>` 按整串精确匹配。
5. legacy `允许身份：email` 仅按 email 匹配任意 name。
6. 所有配置行做首尾空白修剪；不把内部空白折叠成另一种身份。
7. bot、平台身份是否合法由项目 roster 决定；本工具不内置平台例外。

### 5.6 约束区与 legacy roster 结构检查

约束区识别规则：

1. `CONSTRAINTS:BEGIN/END` 是机器可发现标记：扫描所有 tracked worktree 文件中的标记区块；多个区块都扫描；未闭合、嵌套或标记结构不可判定时硬报错。普通文档正文、untracked 普通文档、无标记非 AGENTS 文件不扫。标记行必须是独立指令行（可选 Markdown `>` 引用前缀）：裸 `CONSTRAINTS:BEGIN` / `CONSTRAINTS:END` 或完整 HTML 注释 `<!-- CONSTRAINTS:BEGIN -->` / `<!-- CONSTRAINTS:END -->`。行内提及、代码字符串中的转义示例不算标记；形似但无法完整解析的指令行 fail-closed。独立指令行即使出现在文档示例或 fenced code 中也会被当作标记，示例应避免写成独立指令行。
2. 无标记的 legacy 仓库：仅扫描 AGENTS* 兼容路径中的“贡献者身份约定 / Author Identity Policy”块引用块（从该标题行起连续 `>` 行至首个非引用行），不得扫描全文件。根 `AGENTS.md` / `AGENTS.override.md` 保留历史兼容；nested AGENTS 文件只有在 tracked 时才参与 roster/email hygiene。项目级 legacy policy 只由根 `AGENTS.md` / `AGENTS.override.md` 决定，nested 文件中的 policy 行不作为项目级权威。
3. 配置声明 `agents-md-legacy-lines` 时，声明路径即使不是 AGENTS 文件也按 legacy roster 文件扫描；其他路径不继承该例外。
4. 标记文件不可读、非 UTF-8、为 symlink、realpath 跳出 worktree 或二进制形态无法安全解析时 fail-closed；不得静默跳过。
5. 无标记且无 legacy 约定块：视为无约束区，结构检查空过。legacy 无标记块兼容是比 spec “CONSTRAINTS 区块”更宽的迁移扩展，必须在文档中标注；唯一逃逸路径是把合法 email/URL 移出约束区，不设白名单或例外。

email 形 token 采用保守检测：约束区文本中，去除常见包围标点后，任何匹配 `[^\s<>]+@[^\s<>]+` 的 token 都视为 email 形 token。`mailto:`、占位符、scp 风格 SSH URL（如 `git@github.com:org/repo`）在约束区内也会被命中；项目应移出约束区，不得豁免。

合法 roster 行例外：

- `允许身份：name <email>`
- `允许身份：email`
- 行尾 `#` 注释可去除后再解析。

非法 legacy roster 行（缺 email、多个 email、空值、无法识别形态）必须硬报错并给迁移指引。`允许身份：` 仅在 CONSTRAINTS 标记块、AGENTS legacy 约定块或显式声明的 legacy roster 文件内生效；块外普通文档正文不扫描、不纳入 roster。legacy 模式下 AGENTS/声明文件的块外行只输出提示，避免把文档示例误当结构违规；配置模式下，块外行不纳入 roster，但标记块/legacy 块内的 roster 行仍按多权威或未声明 roster 规则硬报错。

`AGENTS.override.md` 规则：

- legacy 模式下，若 `AGENTS.md` 与 `AGENTS.override.md` 都含 roster 行，按多权威位置硬报错；
- 只有一个文件含 roster 行时，该文件为 legacy roster 来源；
- override 中恰有一条明确 policy 时优先于 base；override 无 policy 时使用 base；根 base/override 任一文件出现多个或冲突 policy 时硬报错；nested 文件中的 policy 行不参与项目级优先级；
- 配置模式下，若配置声明 JSONL roster，任何 AGENTS 文件中的 roster 行都构成多权威；若配置声明 `agents-md-legacy-lines`，只有被声明文件可以含 roster 行。

### 5.7 扫描触发与检查顺序

固定执行顺序：

```text
读取 pre-push stdin
→ 判断是否至少存在一个非删除 ref 的待推提交
→ 若无待推提交（deletion-only 或空输入）：直接 exit 0，不做任何配置/结构检查
→ 读取目标仓库配置 / legacy AGENTS
→ roster 单一性与格式校验
→ 约束区 email hygiene 校验
→ repo-local config 结构校验（仅配置模式且机制为 repo-local-config）
→ 结构违规则硬失败
→ 扫描本次 push 新引入提交
→ 计算合法集合
→ 名单门检查
→ 计算 last-push baseline 并做 baseline 门检查
→ 命中则暂停 + 人为确认
→ 输出 confirmation event（仅人为确认路径）
```

扫描规则：

1. pre-push stdin 中 local/remote object id 必须是小写十六进制且长度与仓库对象格式一致；非法、大写、wrong-length 或非零但缺失/损坏的对象都按 fail-closed 处理。删除 ref 的零值按“全零十六进制且长度匹配对象格式”判定，不硬编码 40 个零。
2. 非 commit tip 对象（如 tag-of-blob/tree）本身不产生可扫描 commit；对象缺失、损坏或无法判断类型时不得当作无提交放行，必须 fail-closed 并给出明确错误。
3. 新引入提交语义参照 `git rev-list <tips> --not --remotes=<target-remote>`。
4. push by URL/path 时，先尝试与已配置 remote 的 fetch/push URL 匹配并映射为 remote 名；无法匹配时按无 baseline + 全量扫描降级为一次人为确认。
5. 本地 remote-tracking view 陈旧、stdin 远端旧值缺失或 ref 视图不一致时，不再信任 remote-tracking negative refs；按全量扫描降级为一次人为确认，避免 under-scan 静默绕过。
6. 首发、多 ref 输入形态（覆盖 `--all` 类批量 push）、混合 update/delete 输入（覆盖 `--mirror` 类关键风险）、强推、lightweight/annotated tag 都必须纳入测试；pre-push 的权威输入是 stdin/ref 列表，不要求逐字枚举每个 git push CLI 旗标。
7. 目标 remote 必须存在标准 branch tracking refspec（`refs/heads/*:refs/remotes/<remote>/*`，可带前导 `+`）；缺失或被替换时无法可靠解释 remote-tracking view，按一次人为确认降级。额外 fetch refspec（例如 PR refs）不妨碍，只要标准 branch mapping 仍存在。
8. 配置 remote 名但 `pushurl` 与 fetch URL 无法证明指向同一目标时，remote-tracking view 不能可靠代表实际 push 目标，按 stale/degraded view 全量扫描并降级为一次人为确认；不同协议别名无法机器证明等价时也按不确定处理。

### 5.8 baseline 语义

baseline 按 [V2-B1a](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 的 reflog 辅助 local-author 语义实现；它取代旧 D4“最近有效 push tip 作者集合”。

1. roster 只回答“作者是否合法”，不免除 baseline 比对。
2. 新引入作者与 baseline 不一致时，即使在合法集合内，也提示并要求人为确认。
3. `allow_any` 只豁免名单门，不豁免 baseline 门和结构硬错误。
4. 无 baseline 本身不构成阻断；若没有其他命中，输出 informational notice 后放行，不静默。该 notice 与名单门独立，首发名单外作者仍必须暂停确认。
5. baseline 必须来自 commit author；reflog writer **不得直接作为 baseline author**。writer 只是本地过滤证据，用来判断哪个新引入 author 可能代表上次本机行为身份。
6. baseline 算法：
   - 在 `refs/remotes/<target-remote>/` 下查找 `update by push` reflog；
   - 以最新时间戳组为候选；git 无 push transaction id，同一秒条目只能按一个保守组处理；
   - 对被更新 ref 使用 reflog oldsha，对未更新 ref 尽力用该时间戳之前的 reflog 状态，重建 push 前 remote-tracking view；
   - 用该视图计算上次 push 新引入提交的作者集合，而不是只看 new tip；
   - 若该组所有 reflog writer 精确一致，只把与 writer 精确匹配的 commit author 写入 baseline；通常因此得到单个 local-author baseline；
   - foreign/cherry-picked/merged author 即使位于上次 push 新引入范围内，只要不等于 writer，也不会进入 baseline；
   - writer 缺失、多值、无匹配 author、pre-state 无法可靠重建、对象查询失败、reflog 读取失败、存在不可解析行、时间戳倒退，或已有 push 证据但部分 remote-tracking ref 缺少 reflog 时，本次按 baseline ambiguous 处理并降级为一次人为确认，不得静默放宽；
   - 删除产生的零值、不可解析对象、非 commit tip、不产生新引入提交的 force-push/no-op 组不更新 baseline，可向更早有效 introducing push 组回退；
   - 无有效记录时按无 baseline 处理。
7. tag-only push 不更新 remote-tracking branch reflog，因此不更新 baseline。
8. `core.logAllRefUpdates=false`、reflog gc、worktree common dir、stale view 等边界必须在覆盖声明和测试中体现；reflog 只有时间戳而无 push transaction id，同一秒内的独立 push 可能被归入同一时间戳组或导致 ambiguous，单个跨秒 push 也可能被拆成多个候选组；同一 ref 在同一秒出现多个 push 条目时按组边界不确定处理。已删除 ref 的历史状态可能不再可见，重建只是尽力而为；该残余误差必须声明。
9. `per-commit-c` / `equivalent` 机制中，commit author 与 push 时 git config/reflog writer 不一致是合法但不可机器证明的情形，因此更容易 ambiguous；增加确认是有意的安全方向。

### 5.9 人为确认、事件输出与四条处置

命中名单门或 baseline 门时，hook 交互必须呈现四个编号选项并要求非空理由：

1. **放行并留痕**：确认后允许本次 push，输出事件。
2. **加入 roster 后放行**：本轮阻断，输出事件与后续指引；用户/agent 按项目 mutation_policy 更新 roster 后重新 push。
3. **统一改写后重推**：本轮阻断，输出事件与历史改写风险指引；改写后重新 push。
4. **本次不推**：阻断并输出事件。

交互规则：

- 无 tty 一律阻断。Windows native Python 只有在 stdout/stderr 呈现真实终端特征时才使用 `CONIN$/CONOUT$`；mintty、输出被捕获或无控制台环境按无 tty 保守阻断，agent-mediated 路径不受影响。
- 不得保留 `AUTHOR_DRIFT_GUARD_ANSWER` 这类生产环境自动应答绕过接口。
- 自动化测试应通过核心单元测试、模拟确认层或 pseudo-tty 完成；若未来保留测试入口，必须与生产 hook 显式隔离，并在事件中将 `confirmation_source` 标为 `test-env`。
- `require_unify` 政策型硬阻断、结构硬错误、clean pass 不输出 confirmation event。
- 事件块输出到 stderr，用固定 BEGIN/END 标记包裹纯 JSON。

事件 schema 草案（版本 1，闭集字段）：

```json
{
  "schema": "author-drift-guard.confirmation-event",
  "version": 1,
  "mechanism": {"id": "author-drift-guard", "version": "0.1.0"},
  "occurred_at": "2026-12-22T00:00:00Z",
  "remote": {"name": "origin"},
  "refs": ["refs/heads/main"],
  "commit_scope": {
    "new_commit_count": 3,
    "tips_included": true,
    "tips": ["0123456789abcdef0123456789abcdef01234567"]
  },
  "finding_counts": {"outside_roster": 1, "baseline_mismatch": 1},
  "baseline_available": true,
  "baseline_ambiguous": false,
  "disposition": "放行并留痕",
  "reason": "用户确认这是受信任的设备切换",
  "reason_sanitized": false,
  "confirmation_source": "interactive-tty"
}
```

事件约束：

1. `disposition` 精确闭集：`放行并留痕` / `加入 roster 后放行` / `统一改写后重推` / `本次不推`。`finding_counts` 统计去重后的作者身份数量，不统计提交数；`commit_scope.new_commit_count` 统计多 ref 并集去重后的 distinct commits。stale/unsupported view 或 push-by-URL 触发全量扫描降级时，该计数表示保守扫描集大小，不再保证等于实际新引入数。`outside_roster` 与 `baseline_mismatch` 是两个独立计数，同一作者可同时计入两者。
2. `confirmation_source` 闭集：`interactive-tty` / `agent-mediated` / `test-env`。
3. `baseline_available` 与 `baseline_ambiguous` 都是必填 boolean。前者表示是否存在可用 local-author baseline；后者只在 baseline 证据存在但无法可靠重建时为 `true`，首次 push/无 push reflog/tag-only/删除未形成有效 push 组等“无证据”场景为 `false`。
4. 入库事件无条件不包含被拒/抹除身份细节；不存在“可选择包含”的开关。
5. remote 只记逻辑名，不记 URL；push by URL/path 且无 configured remote 逻辑名时省略 `remote.name`，绝不用 URL/path 代替；不记仓库本地路径。
6. reason 是自由文本，必须检测并脱敏本次扫描作者的 email/name 以及明显 path/URL token；interactive-tty 路径必须在事件输出前展示最终 sanitized reason，并要求用户显式确认，用户拒绝则重新填写。agent-mediated `confirm` 输出的 BEGIN/END 块只是待审查 preview，必须在确认不含身份细节后才能按项目授权落入 decision_log。
7. `放行并留痕` 路径可记录 tips，因为这些提交将被推送；三个阻断处置路径默认省略 tips，仅用 refs 与 new_commit_count 表达涉及范围，避免 SHA 成为仍可间接指向身份细节的指针。该取舍需在 conformance 报告中明示。
8. ref 名本身可能含人名或私有信息，文档必须提示；不得把 ref 名之外的额外上下文写入事件。

落库配方：

- 表格型 decision_log：`日期=occurred_at 日期`；`变化=漂移确认：<disposition>`；`原因/证据=refs/new_commit_count/finding_counts/baseline_available/baseline_ambiguous 摘要`；`理由=<reason>`；事件块可附于表下或作为证据引用。
- 章节型 decision_log：原样粘贴事件块。
- 本工具只输出可复制内容；是否写入目标项目文件由用户/agent 按目标项目授权与 mutation_policy 执行。

### 5.10 SKILL 同步

`skill/author-drift-guard/SKILL.md` 必须与核心行为一致更新：

- 新引入扫描范围；
- baseline 不免 roster，`allow_any` 也不免 baseline；
- 无 baseline 的提示语义；
- 结构硬错误不可被 `allow_any` 绕过；
- legacy / 配置双模式；
- 四条处置闭集与 hook/agent 分工；
- confirmation event 如何落入项目事先声明的位置；
- 防回泄规则；
- 未安装 hook、`--no-verify`、非本机 push、Python 缺失等覆盖边界；
- 不宣称物理设备识别、设备绑定或作者认证；严格需求转向 commit signing/server-side 机制；
- 统一调用核心 CLI，不维护第二套扫描实现；consumer 仓库必须通过 `git rev-parse --git-path hooks` 定位安装后的核心，不得假设 worktree 下存在 `hooks/author_drift_guard.py`。

legacy 模式下，SKILL 可沿用现有 AGENTS 约定块流程，但仍须遵守目标项目约束区变更授权；配置模式下，SKILL 不得擅自更新目标项目 roster 或约束区，只能提示用户、调用只读检查、生成事件和按目标项目授权执行后续处置。

### 5.11 部署边界

本 CR 不实现 dispatcher、versioned payload、完整 installer 重设计。相关拆分如下：

| 事项 | 归属 | 本 CR 关系 |
|---|---|---|
| installer 危险删除、第三方 hook 覆盖、卸载假成功 | 独立窄范围安全 hotfix | 真实部署前置；不改变本 CR 核心语义 |
| dispatcher/chain、多 hook 共存 | CR-0002 | 不阻塞 §6 行为与接口评审 |
| versioned payload、manifest、update/status、安全卸载 | CR-0002 | 不阻塞核心实现，但阻塞真实部署推广 |
| CRLF/LF、hook 过期快照 | CR-0002 测试范围 | 本 CR 在覆盖边界声明当前风险 |

## 6. 备选方案

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 继续纯 shell 单文件 hook | 零额外运行时依赖；无 Python 设备可用 | JSONL/结构化输出/约束区解析脆弱；编码与 quoting 风险高 | 可作为 legacy v1，不推荐作为完整 conformance 路线 |
| B. 修补 PR #2 后先合并 | 最快合入部分语义 | 需要反转核心语义、修测试脚手架，随后仍被 Python 实现替换 | 不采用；PR #2 只作 reference |
| C. Python 核心 + 薄 hook shim | 解析与输出可靠、测试性好、跨平台潜力高 | 新增 Python 3 硬依赖；无 Python 设备 fail-closed | 推荐，已被用户接受 |
| D. Python 全量 + shell 全量双实现 | 兼顾零依赖和完整能力 | 两套安全关键逻辑必然增加语义漂移与测试成本 | 不推荐第一版采用 |
| E. hook 内直接改写 roster/历史 | 单点闭环看似方便 | pre-push 中途改写风险高、难回滚、易递归 | 不推荐 |
| F. 只依赖 agent skill | 无 hook 安装复杂度 | 无确定性强制层，违背双层定位 | 不推荐 |
| G. 继续把 `AGENTS.md` 作为 contract v2 推荐 roster 权威 | 老用户无需迁移 | 把易变实例数据塞进稳定规则入口；文档 churn 与权威边界不清 | 不推荐；仅作 legacy/迁移兼容格式 |
| H. 增加“本机自述身份”的 device-local push policy | baseline 缺失时也能多一层提示 | 与 git config 一样是自称，不能识别物理设备；新增权威来源与失效状态 | 否决，不作为核心层 |

## 7. 分阶段实施计划

### 阶段 0：决策链可见化（当前文档工作）

交付物：

- 修订后的 CR-0001；
- CR-0002 scope-split 文档；
- 2026-12-22 用户裁决记录；
- 阅读指南与写作规范整理；
- CR-0001 细部设计决策审核单；
- README 明确 legacy 当前行为、contract v2 草案方向与能力边界；
- PR #2 / issue 远端口径处理建议。

退出条件：文档链一致，且明确后续授权边界。该阶段完成后，用户已另行授权 push/开 PR、接口冻结和开发启动。

### 阶段 0.5：installer 安全 hotfix（独立小修复）

交付物：

- 不删除非本工具所有的目录；
- 不覆盖第三方 pre-push；
- uninstall 不假报成功；
- worktree 下使用正确 hooks 路径；
- 最小回归测试或验证脚本。

退出条件：现有安装器不再存在已知危险删除/覆盖路径。该阶段不做 dispatcher/versioned payload。

### 阶段 1：接口冻结 slice

交付物：

- `mechanism.json`；
- `author-drift-guard.json` 配置 schema 文档与示例；
- `identity-roster-jsonl-v1` 自包含 schema 与合成 fixture；
- confirmation event schema 文档；
- conformance matrix 骨架；
- coverage boundary 初稿。

退出条件：审计 agent 能只根据 artifact 判断接口是否满足 issue #3 四项对接要求；接口变更先评审再进入核心实现。

### 阶段 2：§6 核心行为实现

交付物：

- Python 核心与薄 shim；
- roster/constraint/repo-local 三类结构硬报错；
- scan + baseline 严格语义；
- 四条处置闭集；
- 防回泄 event；
- SKILL.md 同步；
- legacy 兼容与迁移提示。

退出条件：expanded synthetic tests 全部通过，且每条 §6 要求都有测试 ID。

### 阶段 3：验证与证据回报

交付物：

- 扩展测试矩阵；
- Python unit tests + hook end-to-end tests；
- GitHub Actions matrix（Ubuntu/macOS/Windows Git Bash）；
- 合成 `identity-roster.jsonl` 集成测试；
- `docs/conformance/git-identity-governance-v1.0.0.md` 自包含证据报告；
- issue #3 回复草稿或 PR 证据正文。

退出条件：报告能逐条说明 candidate conformance、残余缺口与触发覆盖边界；远端回复/合并另行授权。

### 阶段 4：真实集成（后置）

前置条件：

- CR-0001 核心证据存在；
- installer 安全 hotfix 完成；
- CR-0002 至少完成目标项目所需的 hook 共存路径；
- apd 侧输入已合并或可 pin commit，且 apd 自身授权其配置变更。

交付物：真实或复制工作树集成验证、coverage 解释、跨仓反馈 issue/PR 草稿。所有跨仓写操作仍需当次授权。

## 8. 测试矩阵要求

现有 PR #2 15 个测试只能作为回归素材，必须先修复脚手架：显式固定初始分支；隔离全局/系统 git 配置；fixture 准备阶段的 push 不得吞错；T10 反转；T7 增加提示断言；T11 增加结构错误不可绕过断言。

最低 merge-blocking 用例如下。

### §6.1 扫描触发与范围

- 平台 merge 已在远端，推新分支不误报；fixture 前置 push 必须断言成功；
- 本地错误身份 merge 命中；
- committer 漂移但 author 合法时不误报；
- 多 ref 并集；
- lightweight tag 无新提交放行；
- annotated tag 新提交受检；
- 全新远端首发；
- 强推；
- 删除 ref 不触发，即使仓库存在结构违规也放行；
- 单次 push 混合更新 + 删除；
- `--all`；
- push by URL/path 降级确认；
- stale ref 视图、非标准 fetch refspec、push/fetch URL 不一致降级确认；
- sha256 仓库零值识别；
- tag-of-blob/tree 不产生可扫描 commit；对象缺失/损坏 fail-closed。

### §6.2 baseline

- config drift 命中；
- roster 内身份但不同于 baseline 仍提示确认；
- `allow_any` 下 baseline 不一致仍提示确认；
- 无 baseline 提示可见且放行；
- 无 baseline + 名单外作者仍暂停；
- baseline 取与 reflog writer 匹配的新引入 commit author，而非直接取 reflog 身份行或 new tip 作者集合；
- foreign-only cherry-pick/搬运 push 不形成 baseline，按 ambiguous/confirmation；
- 新分支不得把已在其他 remote ref 存在的历史当作新引入；
- 一次多 ref push 的 writer 过滤与 writer 冲突 ambiguous；
- 删除/无效 tip 跳过并向更早有效 introducing push 回退；
- 有意变更后自愈；
- 多 remote 隔离；
- reflog 关闭/gc；
- reflog 读取失败或存在不可解析行时 ambiguous/confirmation，不得静默回退；
- no-op/force-push 不产生新引入作者的组向更早有效 introducing push 回退；
- tag-only push 不更新 baseline。

### §6.3 结构硬错误与名单门

- email token 等于 config 仍硬失败；
- 合法 roster 行不误报；
- `allow_any` 不能绕过三类结构硬错；
- 多 CONSTRAINTS 区块、未闭合/嵌套标记；tracked 非 AGENTS 文件中的标记块会扫描，普通正文/untracked 文档不扫，二进制/不可读标记文件 fail-closed；
- legacy 约定块作用域：块外邮箱不误报、块内非 roster 行邮箱命中、scp 风格 URL 命中；
- legacy 非法 roster 行硬失败；
- `AGENTS.md` 与 `AGENTS.override.md` 多 roster 来源硬失败；
- override 明确 policy 优先于 base、同一文件多个冲突 policy 硬失败、CRLF 段落边界；
- repo-local 缺 local `user.*` 硬失败；
- global-only 不满足 repo-local；
- `transition_state=true` 放行但提示；
- `per-commit-c` / `equivalent` 跳过 repo-local 检查；
- legacy 无配置跳过 repo-local 检查；
- legacy 无配置迁移提示为非阻断输出，且不改变执法结果；
- JSONL 精确匹配用例：大小写差异不匹配、内部空白差异不匹配；legacy email-only 条目按 email 匹配任意 name；
- JSONL 全部格式错误用例：非 JSON、空行、缺 `_meta`、错误 format/version、未知字段、缺必填、重复行/重复 JSON 字段、坏 email、数据行含 `_meta`、文件缺失、UTF-8 BOM 兼容；另含尾部单个 LF/CRLF 合法、连续尾换行硬失败的边界用例；
- 配置自身坏 JSON/未知字段/未知 version/重复字段/绝对路径或 `..` 路径硬失败；
- worktree 权威快照语义固定测试：未提交配置/roster 修改会影响本次判定，且 coverage 中必须有对应声明；
- 未声明 roster 时 AGENTS roster 行硬失败；
- 配置声明外部 JSONL roster 后任何 AGENTS roster 行硬失败；配置声明某一 legacy 路径后，路径外/override roster 行硬失败；
- 未知 roster format 硬失败。

### 处置与事件

- 四条处置端到端：
  1. 交互放行 + 事件；
  2. 阻断 + 事件 + 更新 roster 后重推通过；
  3. 阻断 + 事件 + 改写后重推通过；
  4. 阻断 + 事件；
- 无 tty 一律阻断且不误放行；
- 生产 hook 不响应 `AUTHOR_DRIFT_GUARD_ANSWER` 环境变量；
- reason 采集与空 reason 拒绝；
- reason 含身份细节被脱敏；interactive-tty 入库前必须预览确认，拒绝预览文本时重新填写；
- 事件块可解析且 schema 校验通过；
- human 面板显示细节而事件不含；
- `require_unify` 下名单外作者硬阻断且无 confirmation event；roster 内作者仍合法，baseline 不一致时仍确认；
- clean pass、结构硬错、`require_unify` 政策阻断不输出 confirmation event；
- apd 表格型 decision_log 落库配方示例与校验。

### 接口与证据

- `mechanism.json` 静态校验：字段、carrier 路径、anchor、profile spec_sha256、版本一致性；
- `--version` 与事件版本一致；
- Python 解释器探测、缺 Python fail-closed、UTF-8/BOM、中文输出；
- 覆盖边界固定小节存在性检查；
- README/SKILL/coverage 不把物理设备识别、设备绑定或作者认证宣称成能力；这些词只允许作为非目标/覆盖边界出现；
- conformance 报告逐条款映射且测试可离线复现。

## 9. 覆盖边界声明草案

最终 README 与 conformance 报告必须如实声明：

- 只有安装了 hook 的仓库与机器才有 git 强制层。当前实现以非 bare worktree 为部署模型；bare repository 没有 worktree 配置/roster/约束区快照，核心会 fail-closed。
- agent skill 层依赖 agent 遵循，不是机器保证。
- `git push --no-verify`、修改 `core.hooksPath`、删除 hook、直接在 GitHub 网页端操作、从其他机器 push 都不受本机 hook 拦截。
- GUI/libgit2 等不执行 git hook 的客户端不在覆盖范围内。
- baseline 来自本机 reflog，不能表示其他机器或其他用户的 push 历史；它只保留与上次 push 本地 reflog writer 精确匹配的新引入 commit author，foreign/cherry-picked author 不因被搬运而进入 baseline。
- git config 与 author 字段都是自称；roster + baseline 只能检测有本机连续性证据的漂移，不能证明物理设备或认证作者。笔记本误配为台式机 roster 内身份时，只有 baseline 仍指向笔记本身份才会触发确认；baseline 不可用、ambiguous 后已被接受，或有效 baseline 已更新后无法可靠识别。
- roster 合法性不等于 per-device authorization；严格“这台设备只能推这个身份”需要 commit signing、server-side pre-receive/CI 或平台授权，不是本工具核心能力。
- reflog 过期/gc、`core.logAllRefUpdates=false` 或首次推送时 baseline 不可用，只能提示后放行；reflog 无 push transaction id，同一秒内独立 push 可能被合并为一个 baseline 时间戳组或导致 ambiguous，单个跨秒 push 也可能被拆成多个候选组。
- remote-tracking view 陈旧、目标 remote 缺少标准 branch tracking refspec，或 push/fetch URL 无法证明同一目标时，不再信任 remote-tracking negative refs；按全量扫描降级为一次人为确认，此时事件 commit count 是保守扫描集大小，不保证等于实际新引入数。
- push by URL/path 无法映射 remote 时按无 baseline + 全量扫描降级为一次人为确认。
- 删除 ref 不触发；tag-only push 不更新 baseline。
- 配置/roster 权威快照来自 hook 执行时当前 worktree；未提交修改会影响判定，hook 不验证这些修改是否包含在待推 commit 中。
- `AGENTS.md` 是稳定规则入口；contract v2 配置模式推荐机器可读 roster 文件，`agents-md-legacy-lines` 仅是迁移兼容格式。
- Python 3 是硬依赖；安装期应预检，运行时缺失会 fail-closed 并阻断 push。Windows native Python 只有在 stdout/stderr 呈现真实终端特征时才使用 `CONIN$/CONOUT$`；mintty、输出被捕获或无控制台环境可能被保守视为无 tty 并阻断。
- 生产 hook 不提供 `AUTHOR_DRIFT_GUARD_ANSWER` 类环境变量自动应答面；若未来为测试保留隔离入口，必须在覆盖边界和事件来源中显式标注。
- `allow_any` 只豁免名单门，不豁免 baseline 门与结构硬错误；`allow_any` 与 `require_unify` 都是 legacy/non-conforming migration modes，唯一 conforming policy 是 `ask_each_time`。
- `require_unify` 是本工具为兼容 legacy 政策提供的更严格迁移模式，不是设备绑定；启用后名单外作者会政策硬阻断。该差异必须在 coverage/conformance 报告中显式声明，不能静默冒充 §6.3 默认“暂停 + 人为确认”行为。
- 本工具不是 server-side enforcement；如需平台级强制，需要额外的服务端分支保护/CI/接收端机制。

## 10. 安全与隐私考虑

1. 入库事件无条件不得包含被拒/抹除身份细节。
2. 人类终端面板可显示细节以帮助用户判断，但文档必须明确“不要原样入库”。
3. reason 必须先机器脱敏，再由用户在入库前预览确认；不能安全脱敏或用户不认可预览文本时要求改写。
4. 阻断路径默认省略 tips，降低 SHA 间接指针风险；该取舍必须在 conformance 报告中明示。
5. 结构化事件中的 remote URL 可能含凭据或私有路径；默认只记录 remote logical name。
6. 测试不得使用真实用户凭据、真实私有 email 或本机隐私路径。
7. installer/uninstaller 不得递归删除未证明属于本工具的目录；具体修复归 hotfix/CR-0002。
8. dispatcher 不得吞掉其他 hook 的 stdin、参数或退出码；具体设计归 CR-0002。

## 11. 风险、残余边界与未来协同事项

上游澄清不再是本 CR 的阻塞项。下表只记录实现风险和未来可协同的问题；若上游或 consumer 与本地裁决冲突，另开 issue/CR 做变更控制。

| 风险/边界 | 影响 | 本 CR 处置 |
|---|---|---|
| foreign/cherry-picked author 不进入 baseline | 多设备搬运、`per-commit-c`、代推工作流会增加 ambiguous/confirmation | 有意选择安全方向；不得为减少噪声把全部引入作者白名单化 |
| reflog 无 push transaction id、可能 gc/缺失 | baseline 重建不是数学上完备 | 无法可靠判断时 ambiguous/confirmation；coverage 明示 |
| `allow_any` / `require_unify` 名称仍存在于配置闭集 | 用户可能误以为它们也是 conforming 配置 | scan notice、README、接口文档和 conformance 报告统一标注为 legacy/non-conforming migration modes；唯一 conforming policy 是 `ask_each_time` |
| legacy 无 CONSTRAINTS 标记块是否属于 spec 作用域 | 影响 legacy 兼容解释 | 只按 AGENTS* 兼容扫描；这是明确 migration compatibility，不扩展为普通文档全文扫描 |
| 多设备/多身份确认疲劳 | 用户体验差，可能诱导绕过 | 不在实现中静默豁免；后续可考虑独立 revision/协同 issue |
| 笔记本/台式机身份误配但双方都在 roster | 只有有效 local-author baseline 才能提示；baseline 缺失或已更新则无法可靠识别 | 在覆盖边界明示；不引入自述式 device-local 层假装解决 |
| Python 依赖收窄安装面 | 无 Python 设备无法使用强制层 | 安装预检 + 运行时 fail-closed；文档显式声明 |
| JSONL schema 与 consumer/apd 漂移 | 集成失败 | 本仓自包含 schema；测试固定 fixture；consumer 仅作后续使用例 |
| 事件省略阻断路径 tips 是否满足“提交范围”期望 | consumer 可能希望更多细节 | 在 conformance 报告中显式声明；未来协同不静默扩大事件字段 |

未来协同话题（非 blocker）：

1. profile 是否要把“引入作者”进一步限定为 local-author baseline，或提供与本项目 reflog-assisted 过滤等价的标准语言；
2. 是否为合法的多身份/多设备工作流提供标准化“有意身份切换”证据，降低确认疲劳；
3. `require_unify` 类硬阻断政策是否应被 profile 明确排除，还是作为单独 non-conforming extension profile 表达；
4. 无 `CONSTRAINTS` 标记的 legacy 约定块在迁移期是否应有统一 profile 级兼容语言；
5. profile 是否应明确 git config/author 不是物理设备认证，严格 per-device enforcement 超出 `identity_drift_enforcement` mechanism scope。

## 12. 决策状态

逐项边界例子、推荐选项和推荐原因见 [CR-0001 细部设计决策审核单](CR-0001-detail-decision-review.md)。

| id | 决策点 | 当前状态 | 结论 |
|---|---|---|---|
| D1 | roster 内身份是否免 baseline | 用户已裁决（2026-12-22 第一批） | **不免**；`allow_any` 也不免 baseline |
| D2 | 是否接受 Python 3 标准库依赖 | 用户已裁决 | **接受**；Python 3 是硬依赖，缺失 fail-closed |
| D3 | PR #2 处理 | 用户已裁决 | **不原样合并**；作为 partial/reference 吸收 |
| D4 | baseline 粒度 | 原裁决已被 V2-B1a 取代 | 原“最近有效 push tip 作者集合”不再适用；现采用 reflog 辅助过滤的 local-author baseline，详见 §5.8 |
| D5 | 配置文件形态 | 用户已裁决（2026-12-22 细部审核） | 根级 `author-drift-guard.json` + 严格 schema + legacy fallback；配置只是机器接口/指针 |
| D6 | 版本策略 | 用户已裁决（2026-12-22 细部审核） | SemVer；用户最终复审通过前使用 `0.x` / candidate，不宣称 stable conforming |
| D7 | hook composition / installer | 用户已裁决 | 拆出本 CR；完整部署可靠性归 CR-0002，installer 安全 hotfix 独立先行 |
| D8 | roster 推荐权威位置 | 用户已裁决（2026-12-22 第一批） | 配置模式推荐机器可读 JSONL；`AGENTS.md` roster 仅作 legacy/迁移兼容 |
| D9 | 是否增加 device-local push policy | 用户已裁决（2026-12-22 第一批） | 不增加自述式本机身份层；核心为 config + roster + baseline，设备认证/绑定为非目标 |
| D10 | JSONL roster schema 严格程度 | 用户已裁决（2026-12-22 细部审核） | 严格闭集 schema；正常尾换行不是空行，连续/空白行硬失败 |
| D11 | legacy policy 扩展是否保留 | 原裁决有效并由 V2-P1 细化 | 保留三枚举；`allow_any`/`require_unify` 不得跳过 baseline/结构检查，且明确不是 conforming 配置 |
| D12 | identity mechanism 检查矩阵 | 用户已裁决（2026-12-22 细部审核） | 按 `repo-local-config` / `per-commit-c` / `equivalent` 分别机器检查或治理取证 |
| D13 | 约束区与 legacy 块扫描范围 | 原裁决由 V2-C1 扩展 | 扫描所有 tracked CONSTRAINTS 标记块；legacy 无标记身份块只按 AGENTS* 兼容扫描，不扫普通文档全文 |
| D14 | 扫描范围与降级规则 | 用户已裁决（2026-12-22 细部审核） | 不确定时人为确认或 fail-closed；deletion-only 不触发 |
| D15 | 配置/roster 权威快照 | 用户已裁决（2026-12-22 细部审核） | 初版取 hook 执行时当前 worktree，并公开未提交修改会影响判定的边界 |
| D16 | confirmation event 隐私与字段闭集 | 原裁决有效并由 V2-R1/R2/R3 细化 | 入库事件去身份化；refs/tips 范围元数据维持原口径，阻断路径默认省略 tips；reason 机器脱敏后必须入库前预览确认；`baseline_ambiguous` 作为 merge/release 前授权的 v1 必填字段 |
| D17 | 身份匹配严格程度 | 用户已裁决（2026-12-22 细部审核） | JSONL 完整身份精确匹配；legacy email-only 仅作兼容且不大小写/空白折叠 |
| D18 | legacy fallback 迁移姿态 | 用户已裁决（2026-12-22 细部审核） | 永久 bounded fallback + 非阻断迁移提示；不得冒充完整配置模式 |

D1/D4/D5/D6/D8/D9/D10/D11/D12/D13/D14/D15/D16/D17/D18 已全部逐项批准；后续 [2026-12-22 v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 已取代 D4，并细化 D11/D13/D16（含 V2-R2/R3 对事件范围与 `baseline_ambiguous` 的补充裁决）。该决策链冻结当前 CR-0001 细部设计基线；上游澄清不再是 blocker，未来协同分歧另开 issue/CR。

## 13. 实施前置条件

实施前必须满足：

1. 用户已确认本修订设计的细部语义，并已授权接口冻结与开始开发；merge、跨仓修改、issue 操作和完整 installer 重设计仍需另行授权。
2. 接口 slice 先行评审，不在未冻结 schema 前写完整核心逻辑。
3. 测试脚手架必须先隔离全局/系统 git 配置并固定初始分支。
4. PR #2 只作为 reference；不得把 `AUTHOR_DRIFT_GUARD_ANSWER`、roster 免 baseline、`allow_any` 提前退出带入新实现。
5. `identity-roster-jsonl-v1` schema、配置 schema、event schema 必须在本仓自包含文档化。
6. apd 集成使用固定 fixture 或 pin commit；apd 侧任何改动属于 apd 自身变更控制。
7. 本仓库 `.git/hooks/pre-push` 的过期快照重新安装属于部署动作，需另行确认。
8. README、SKILL、coverage 与 conformance 报告不得宣称物理设备识别、设备绑定或作者认证能力。

## 14. 与原审计请求的关系

原 CR §13 的十个审计问题已经由 2026-12-19 审计意见回答。本修订的吸收映射如下：

| 审计事项 | 吸收位置 |
|---|---|
| F1 测试环境依赖 / T1 空转 | §1.3 事实修正；§8 测试脚手架加固要求 |
| F2 env 自动应答绕过、`allow_any` 提前退出 | §1.3 缺陷补充；§5.9 禁止生产绕过面；§8 负向测试 |
| F3 apd 未提交工作区不可作实时测试输入 | §1.4；§7 固定 fixture/pin commit 要求 |
| roster 不免 baseline、`allow_any` 不豁免 baseline | §5.8；§8 baseline 用例；§9/§11 coverage 与残余边界 |
| baseline 多 ref 确定性、无效 tip 回退、reflog 身份行 | §5.8；§8 baseline 用例 |
| deletion-only 先于结构检查、push-by-URL/path、sha256 零值、stale view | §5.7；§8 §6.1 用例；§9 覆盖边界 |
| 约束区识别、email token、legacy roster 行、`AGENTS.override.md` | §5.6；§8 §6.3 用例 |
| identity mechanism、transition、legacy 跳过 repo-local | §5.3；§8 §6.3 用例 |
| JSONL roster 自包含 schema 与多权威判定 | §5.4；§8 §6.3 用例 |
| confirmation event、四处置、reason 防泄漏、落库配方 | §5.9；§8 处置与事件用例 |
| mechanism descriptor、版本单一来源、conformance 报告、coverage boundary | §5.2、§7、§9；§8 接口与证据用例 |
| dispatcher/versioned installer 范围过大 | 拆为 [CR-0002](CR-0002-deployment-reliability.md)；§5.11 只保留边界 |

本轮 CR-0001 审核重点已经闭环：接口 artifact 已冻结，实现已吸收审计意见并消除 PR #2 绕过语义，用户最终复审已接受 reflog-assisted baseline、non-conforming policy 标注、tracked constraint 扫描和 reason preview 的证据。剩余工作不属于本轮 mechanism conformance blocker，主要是 CR-0002 Slice D、真实部署推广和未来 consumer 协同。

## 15. 结论摘要

高层路线和 CR-0001 细部语义均已定案：以 Python 核心实现完整 conformance；PR #2 只作为 partial/reference 吸收；installer 安全 hotfix 独立先行；完整部署可靠性拆入 CR-0002。设计基线采用机器可读 JSONL 作为配置模式推荐 roster 形态、把 `AGENTS.md` legacy lines 限定为迁移兼容，使用显式机器配置和结构化 confirmation event 对接 decision_log，并以条款级测试矩阵和固定 fixture 证据回报 issue #3。git config、roster、baseline 只构成漂移检测与留痕，不构成设备或作者认证。

2026-12-22 v2 独立演进裁决进一步确定：本轮只评 mechanism implementation；baseline 采用 reflog-assisted local-author 语义；只有 `ask_each_time` conforming；扫描所有 tracked CONSTRAINTS 标记块；reason 采用机器脱敏 + 入库前预览；本地可复现测试 + 用户复审足够，CR-0002 Slice D 不阻塞。

本文档当前代表**高层路线、CR-0001 细部语义、独立 v2 裁决与用户最终复审均已通过**。接口 artifact 已在 `docs/interfaces/` 与 `schemas/` 冻结；push/接口冻结/开发启动、conformance 状态更新和 squash merge PR #5 已获授权。release、issue 评论、跨仓库修改、force push、删除分支和完整 installer 重设计仍未授权。
