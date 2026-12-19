# CR-0001：`git-identity-governance` contract v2 conformance 适配

| 字段 | 值 |
|---|---|
| 状态 | proposed / 待审计 |
| 日期 | 2026-12-19 |
| 来源 issue | [author-drift-guard#3](https://github.com/ai-project-hub-sg/author-drift-guard/issues/3) |
| 取代/关联 | #1 已被 #3 取代；PR #2 是 §6.1/6.2 方向的部分实现 |
| 变更类型 | 行为语义、实现架构、安装分发、验证体系 |
| 审核门 | 需求/架构审核门；本文不是实施批准 |
| 审计意见 | [CR-0001 审计意见](../audits/CR-0001-audit-opinion.md)（2026-12-19：修订后批准，条件见文内 §3/§4） |
| 批准证据 | 用户 2026-12-19 指示“开一个分支，将这个建议形成 cr 文档和推荐建议，我让 agent 来审计”；该指示只授权形成审计材料 |

## 1. 背景与事实基线

### 1.1 协议背景

`agents-md-authoring` 的 contract v2 采用四层模型：

1. core protocol：定义 capability / mapping / evidence / coverage 语义；
2. named profile：`git-identity-governance` v1.0.0 定义作者身份与漂移治理 obligations 和 mechanism conformance；
3. implementation tool：本仓库位于该层，可作为 `git-identity-governance:identity_drift_enforcement` 的候选实现；
4. project instance：具体项目 opt-in profile、声明 mapping、产生 coverage。

profile 不指定实现技术路线；任何被映射到 `git-identity-governance:identity_drift_enforcement` 的机制都必须满足 spec §6 的语义行为。issue #3 明确：本仓库可作为首个 implementation conformance 验证候选，但是否承接、何时承接由本仓库自主决定。

### 1.2 本仓库当前事实

截至 2026-12-19 本地核查：

- `main` 与 `origin/main` 同步，HEAD 为 `6d9b997`，工作区 clean。
- `main` 仅包含双层守卫源码、安装脚本和说明文档；没有测试、CI、版本文件、mechanism descriptor、conformance 报告或结构化确认事件输出。
- `main` 的 `hooks/pre-push` 仍是旧语义：新 ref 扫描该 ref 全部历史；合法身份只取当前 git config 与 AGENTS.md `允许身份：` 行；无 last-push baseline；无结构硬报错。
- PR #2 分支直接基于 `main`，只领先 1 个 commit。其 `tests/run-tests.sh` 已在临时导出目录实际执行，结果 15/15 通过。
- 本仓库 `.git/hooks/pre-push` 当前既不是 `main` 版本，也不是 PR #2 最终版本，而是接近 PR #2 的旧 CRLF 快照；说明现有 hardlink/copy 安装模型无法可靠跟踪源仓库更新。

### 1.3 PR #2 的准确定位

PR #2 实现了 issue #1 移交的两个方向：

- 扫描范围改为本次 push 对目标远端新引入的提交；
- 引入 reflog `update by push` 还原的 last-push baseline。

但它不是完整 conforming implementation：

1. 其“`允许身份` 免 baseline 检查”语义与 profile §6.2.2 / §6.3 的“即使作者在合法集合内，只要与 baseline 不一致也提示并人为确认”存在表面冲突。
2. 无 baseline 时当前实现静默通过；规范措辞是“仅提示，不拦截”。
3. 未实现 §6.3 三类结构硬报错。
4. 未提供机制标识、确认留痕输出、conformance 证据报告、触发覆盖声明。
5. 未覆盖 §6.4 防回泄的机器验证证据。

### 1.4 首个真实集成对象

`ai-project-discovery` contract-v2 dogfooding 已把本仓库识别为 layer-3 缺口，并把本仓库适配后的首个集成测试对象定位为 `ai-project-discovery`。该项目 roster 已迁到 `governance/identity-roster.jsonl`，不再以 AGENTS.md `允许身份：` 行为单一权威。因此，本仓库若只支持 legacy AGENTS roster 行，无法完成首个真实集成验证。

## 2. 问题陈述

当前需要解决的不是单一 hook bug，而是四层协议下的 implementation conformance 问题：

1. **行为语义缺口**：扫描、baseline、结构硬报错、确认处置、防回泄尚未完整满足 spec §6。
2. **对接接口缺口**：项目侧无法稳定引用机制，也无法把确认事件原样落入事先声明的 decision_log。
3. **验证证据缺口**：现有测试只证明 PR #2 的两个修正方向，不能逐条支撑 §6 conformance 审核。
4. **真实部署缺口**：hook 与其他 pre-push 工具冲突，安装后可能过期，卸载逻辑存在危险路径，覆盖边界未如实声明。
5. **legacy 兼容缺口**：现有 AGENTS.md roster 用户需要迁移路径；新 profile 项目可能使用 JSONL 或等价 roster 格式。

## 3. 目标与非目标

### 3.1 目标

- G1：实现 spec §6.1/6.2/6.3/6.4 的最低行为要求。
- G2：提供稳定、可版本化的 mechanism 标识与项目侧 mapping 参考描述。
- G3：提供 decision_log 可落库的确认事件输出，且默认不含被拒/抹除身份细节。
- G4：支持 legacy AGENTS.md `允许身份：` 模式与机器可读 roster/配置模式，并明确迁移与冲突规则。
- G5：建立逐条 conformance 测试矩阵和自包含证据报告。
- G6：如实声明触发覆盖边界与残余缺口，不夸大为服务端或全局强制。
- G7：修复安装/更新/卸载与多 pre-push hook 共存的实际部署 blocker。
- G8：为 `ai-project-discovery` 首个集成验证预留可执行路径。

### 3.2 非目标

- 不要求或预设 `ai-signature-guard` 同轮修改。
- 不修改 upstream profile/core 文本；若发现 spec 冲突，先反馈上游，不在实现中静默偏离。
- 不实现 consumer validation；coverage 生成仍归 `ai-project-discovery` 等 consumer。
- 不承诺拦截 GitHub 网页端、其他机器、`--no-verify` 或删除/绕过 hook 的 push。
- 不授权任何 push、merge、issue 评论、release 或远端设置变更。
- 不把本仓库自己的 AGENTS.md 约束区改造纳入本 CR；如需 dogfooding，另行授权。

## 4. 规范要求映射

| spec / issue 要求 | 本 CR 对应设计 | 验收证据 |
|---|---|---|
| §6.1 任何推送提交的 push 触发 | pre-push hook + skill 触发规则 | 多 remote、分支、tag、首发、强推、删除 ref 用例 |
| §6.1 扫描新引入提交 | `git rev-list/log <tips> --not --remotes=<target-remote>` 语义 | 平台 merge、本地 merge、首发、多 ref、tag 用例 |
| §6.1 只查 author | 仅 `%an <%ae>` | committer 漂移不误报用例 |
| §6.2 合法集合 = config ∪ roster | config/roster parser 统一产出合法集合 | legacy 与 JSONL roster 用例 |
| §6.2 last-push baseline | reflog `update by push` 还原最近 push tip 作者 | config drift、自愈、无 baseline 用例 |
| §6.2 合法集合内漂移仍确认 | roster 不免 baseline；只允许按明确 upstream 修订改变 | roster 内身份切换确认用例 |
| §6.3 email token 结构硬报错 | 约束区扫描；legacy policy block 兼容扫描 | email 等于 config 也硬失败用例 |
| §6.3 repo-local 缺 local user.* 硬报错 | 机器配置声明 + `git config --local` 检查 | local/global/transition 三组用例 |
| §6.3 roster 多权威或不可解析硬报错 | roster source 唯一性与格式 validator | 多 source、坏 JSONL、坏 legacy 行用例 |
| §6.3 四条处置闭集 | hook 拦截确认 + skill/agent 执行 roster/改写/登记 | 四条路径端到端用例 |
| §6.4 防回泄 | 人类面板与入库事件分离；事件默认去身份化 | 改写/拒绝路径无身份残留测试 |
| issue #3 机制标识 | `mechanism.json` + README mapping 示例 | descriptor 静态校验 |
| issue #3 确认留痕输出 | 结构化 confirmation event block | 字段完整性与无泄漏测试 |
| issue #3 conformance 证据 | `docs/conformance/` 自包含矩阵 | 条款到测试 ID 逐条映射 |
| issue #3 触发覆盖声明 | README + conformance 报告固定小节 | 审核确认无夸大措辞 |

## 5. 推荐设计

### 5.1 总体架构

推荐从“单文件 shell hook”演进为：

```text
hooks/pre-push                  # 薄 shim / dispatcher entry
hooks/author_drift_guard.py     # Python 3 标准库核心实现
skill/author-drift-guard/SKILL.md
mechanism.json
docs/conformance/
tests/
```

理由：§6.3 需要可靠解析 JSONL roster、约束区、email token、结构化事件输出。继续扩展 shell/grep/sed 会放大编码与 quoting 风险；本仓库历史已经出现过 msys grep 多字节误解析。Python 标准库足够实现全部需求，不引入第三方包。

代价是新增 Python 3 运行时依赖。若审计否决该依赖，备选方案是 shell + awk，但应降低 JSONL 支持声明，不得声称能可靠解析任意 JSONL。

### 5.2 mechanism 标识

新增 `mechanism.json`，建议字段：

```json
{
  "mechanism_type": "author-drift-guard.mechanism",
  "id": "author-drift-guard",
  "version": "<semver>",
  "capability": "git-identity-governance:identity_drift_enforcement",
  "kind": "mechanism",
  "carrier": {
    "hook": "hooks/pre-push",
    "core": "hooks/author_drift_guard.py",
    "skill": "skill/author-drift-guard/SKILL.md",
    "installers": ["install.ps1", "install.sh"]
  },
  "profile": {
    "id": "git-identity-governance",
    "version": "1.0.0"
  },
  "coverage_boundary_ref": "README.md#coverage-boundary"
}
```

README 同时给出项目侧 coverage mapping 可复制的自然语言/字符串 descriptor。`mechanism.json` 是实现侧稳定标识，不取代项目自己的 decision_log mapping 决策。

### 5.3 目标项目配置契约

建议新增版本化机器配置，例如目标仓库根 `author-drift-guard.json`：

```json
{
  "version": 1,
  "identity_mechanism": "repo-local-config",
  "transition_state": false,
  "roster": {
    "format": "identity-roster-jsonl-v1",
    "path": "governance/identity-roster.jsonl"
  },
  "decision_log": {
    "path": "docs/GIT_GOVERNANCE.md",
    "section": "变更日志"
  }
}
```

设计原则：

1. 该文件是本工具的**机器指针与执法配置**，不是项目治理决策的第二权威；项目仍应在 decision_log / governance 文档中记录机制选举、roster 权威位置和确认记录格式。
2. 无该文件时保留 legacy 模式：读取 AGENTS.md `约定：` 与 `允许身份：`。
3. 一旦声明外部 roster，AGENTS.md 中再出现 `允许身份：` 行应按“多权威位置”或约束区结构违规处理。
4. roster 支持至少两类：
   - `agents-md-legacy-lines`：现有 `允许身份：` 行；
   - `identity-roster-jsonl-v1`：与 `ai-project-discovery` 当前格式兼容的 JSONL v1。
5. 未来等价格式必须通过显式 format/version 加入，不做猜测式解析。

### 5.4 检查顺序

推荐固定执行顺序：

```text
读取目标仓库配置 / legacy AGENTS
→ roster 单一性与格式校验
→ 约束区 email hygiene 校验
→ repo-local config 结构校验
→ 结构违规则硬失败
→ 扫描本次 push 新引入提交
→ 计算合法集合与 last-push baseline
→ 身份漂移命中则暂停 + 人为确认
→ 输出 confirmation event
```

关键点：`约定：允许任意贡献者推送` 可以豁免“名单外作者确认”，不得豁免结构性硬错误。

### 5.5 baseline 语义

推荐初版按严格、安全方向实现：

1. roster 只回答“作者是否合法”，不免除 baseline 比对。
2. 新引入作者与 baseline 不一致时，即使在合法集合内，也提示并要求人为确认。
3. 无 baseline 时输出 informational notice 后放行，不静默。
4. baseline 初版采用“最近 `update by push` 的 remote-tracking ref tip 提交作者”。这是偏严格解释：多作者历史可能导致额外确认，但不会因放宽而静默漏报。
5. 若 upstream 明确 baseline 应为“上次 push 全部新引入作者集合”或允许 roster 豁免，必须先修订 upstream spec 或留下显式协议差异说明，再调整实现。

### 5.6 确认事件输出

hook/agent 命中时同时输出两类信息：

1. **人类面板**：可向当前用户展示检出身份、数量、命中原因、baseline；只在终端/对话中呈现。
2. **入库安全事件块**：可复制到 decision_log，默认不含被拒/抹除身份细节。

建议事件块形态：

```text
AUTHOR_DRIFT_GUARD_EVENT_V1_BEGIN
{
  "schema": "author-drift-guard.confirmation-event",
  "version": 1,
  "mechanism": {"id": "author-drift-guard", "version": "<semver>"},
  "occurred_at": "<RFC3339>",
  "remote": "<remote-name-or-redacted-url>",
  "refs": ["<ref>"],
  "tips": ["<sha>"],
  "new_commit_count": 0,
  "finding_counts": {"outside_roster": 0, "baseline_mismatch": 0},
  "baseline_available": true,
  "disposition": "放行并留痕|加入 roster 后放行|统一改写后重推|本次不推",
  "reason": "<用户确认理由>",
  "identity_details": "omitted-by-default"
}
AUTHOR_DRIFT_GUARD_EVENT_V1_END
```

约束：

- 默认不写具体被拒/抹除身份。
- 仅当 disposition 为“加入 roster 后放行”时，身份细节允许进入 roster 文件本身；事件块仍可只写数量与 roster 更新引用。
- 不因 automation/env 应答绕过“有理由的人为确认”；测试环境可使用显式非交互接口，但必须在事件中标明来源。

### 5.7 四条处置闭集的机制分工

- **放行并留痕**：hook 可在确认后放行，并输出事件。
- **加入 roster 后放行**：本轮默认阻断；由 skill/agent 或用户更新 roster 后重新 push。
- **统一改写后重推**：本轮必须阻断；历史改写后重新 push。hook 不在 pre-push 执行过程中自行改写历史。
- **本次不推**：阻断并输出事件。

该分工避免 hook 在 git 事务中途修改 index/history/roster 造成递归或半完成状态，同时让双层机制整体覆盖四条闭集。

### 5.8 SKILL 同步

`skill/author-drift-guard/SKILL.md` 必须与 hook 行为一致更新：

- 新引入扫描范围；
- baseline 不免 roster；
- 无 baseline 的提示语义；
- 结构硬错误不可被“允许任意”绕过；
- 四条处置闭集与 hook/agent 分工；
- confirmation event 如何落入项目事先声明的位置；
- 防回泄规则；
- 未安装 hook、`--no-verify`、非本机 push 等覆盖边界。

### 5.9 hook composition 与安装分发

当前作者守卫与 AI 署名守卫都竞争 `.git/hooks/pre-push`，先到者占用，后者无法生效。推荐改为 dispatcher 模型：

```text
.git/hooks/pre-push
.git/hooks/pre-push.d/10-author-drift-guard
.git/hooks/pre-push.d/20-ai-signature-guard
.git/hooks/pre-push.d/99-existing
```

要求：

- dispatcher capture stdin，并原样转发给每个子 hook；
- 任一子 hook 非零退出则整次 push 失败；
- 已存在的第三方 pre-push 可迁移为 `99-existing`；
- 不要求 sister project 同轮修改，只把其现有 hook 当作被 chaining 的外部 hook。

安装模型建议从 hardlink 改为显式 versioned payload：

- 复制本工具核心文件到 `.git/hooks/author-drift-guard/`；
- 生成 shim/dispatcher；
- 记录 installed version；
- installer 提供 `-Update` / `--update`；
- installed version 与 source version 不一致时明确报告；
- 卸载只移除可证明属于本工具的 payload/entry，不删除未知目录。

必须修复当前 `install.sh -u` 对目标直接 `rm -rf` 的危险行为。

## 6. 备选方案

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 继续纯 shell 单文件 hook | 零额外运行时依赖 | JSONL/结构化输出/约束区解析脆弱；编码与 quoting 风险高 | 不推荐作为完整 conformance 路线 |
| B. 只修补 PR #2，不重架构 | 最快合入部分语义 | 无法覆盖 §6.3/6.4 与对接格式；后续债更大 | 只适合作为阶段 0 baseline |
| C. Python 核心 + 薄 hook shim | 解析与输出可靠、测试性好、跨平台潜力高 | 新增 Python 3 运行时依赖 | 推荐 |
| D. hook 内直接改写 roster/历史 | 单点闭环看似方便 | pre-push 中途改写风险高、难回滚、易递归 | 不推荐 |
| E. 只依赖 agent skill | 无 hook 安装复杂度 | 无确定性强制层，违背双层定位 | 不推荐 |

## 7. 分阶段实施计划

### 阶段 0：issue / PR 口径收口

交付物：

- #1 标注或关闭为 superseded；
- PR #2 body 避免把 #1 误关闭为 completed；
- PR #2 修正 baseline/roster 与 no-baseline 提示语义后，作为 partial baseline 合并；或在审计决定后并入本 CR 实施分支。

退出条件：后续开发只以 #3 与 profile spec 为规范输入。

### 阶段 1：架构与接口 artifact

交付物：

- `mechanism.json`；
- 目标项目配置契约文档与示例；
- confirmation event schema 说明；
- conformance 报告骨架；
- coverage boundary 初稿；
- Python 核心骨架与 legacy 兼容策略。

退出条件：审计 agent 能只根据 artifact 判断接口是否满足 issue #3 四项对接要求。

### 阶段 2：§6 行为实现

交付物：

- roster/constraint/repo-local 三类结构硬报错；
- baseline 严格语义与 no-baseline notice；
- 四条处置闭集；
- SKILL.md 同步；
- legacy 兼容与迁移提示。

退出条件：expanded synthetic tests 全部通过，且每条 §6 要求都有测试 ID。

### 阶段 3：安装与共存加固

交付物：

- pre-push dispatcher/chain；
- versioned payload + update 命令；
- 安全 uninstall；
- LF/CRLF 防护；
- installer 测试。

退出条件：同一仓库可同时执行 author-drift-guard 与既有 pre-push hook；任一失败均可阻断。

### 阶段 4：验证、集成与证据回报

交付物：

- 扩展 `tests/run-tests.sh`；
- 可能的 Python unit tests；
- GitHub Actions matrix（Ubuntu/macOS/Windows Git Bash）；
- 模拟 `identity-roster.jsonl` 的集成测试；
- `ai-project-discovery` 复制工作树集成验证；
- `docs/conformance/git-identity-governance-v1.0.0.md` 自包含证据报告；
- issue #3 回复草稿或 PR 证据正文。

退出条件：报告能逐条说明 conformance、残余缺口与触发覆盖边界；远端回复/合并另行授权。

## 8. 测试矩阵要求

现有 PR #2 15 个测试保留为回归。新增至少以下用例：

| 类别 | 必要用例 |
|---|---|
| §6.1 | 平台 merge 不误报；本地错误 merge 命中；全新远端首发；多 ref 并集；lightweight/annotated tag；committer 漂移不误报 |
| §6.2 | config drift；roster 内身份但不同于 baseline 仍确认；无 baseline 有提示但放行；有意变更后自愈；多 remote 隔离 |
| §6.3 email hygiene | 约束区非法 email 即使等于当前 config 也硬失败；合法 roster 行不误报；无 CONSTRAINTS 标记的 legacy policy block 兼容扫描 |
| §6.3 repo-local | local user.* 缺失硬失败；global-only 不算满足；声明 transition_state 的过渡路径 |
| §6.3 roster | JSONL 非 JSON、缺 `_meta`、未知字段、重复条目、非法 email；多 roster source 硬失败；legacy 行 malformed 硬失败 |
| 处置闭集 | 放行并留痕 / 加入 roster 后放行 / 统一改写后重推 / 本次不推 四条路径 |
| §6.4 | 改写/拒绝路径 event 与入库文本无身份细节；roster 路径例外只写 roster |
| 输出 | event schema 必填字段、时间格式、机制版本、commit 范围、命中计数 |
| 安装 | chain stdin 转发、任一 hook 失败阻断、version update、安全 uninstall、CRLF 防护 |
| 边界 | hook 未安装、`--no-verify`、reflog gc、stale remote view 的文档声明测试或静态检查 |

## 9. 覆盖边界声明草案

最终 README 与 conformance 报告必须如实声明：

- 只有安装了 hook 的仓库与机器才有 git 强制层。
- agent skill 层依赖 agent 遵循，不是机器保证。
- `git push --no-verify`、修改 `core.hooksPath`、删除 hook、直接在 GitHub 网页端操作、从其他机器 push 都不受本机 hook 拦截。
- baseline 来自本机 reflog，不能表示其他机器或其他用户的 push 历史。
- reflog 过期/gc 或首次推送时 baseline 不可用，只能提示后放行。
- remote-tracking view 陈旧时扫描结果是本地视图下的事实；方向以 fail-safe 的人工确认为主。
- 本工具不是 server-side enforcement；如需平台级强制，需要额外的服务端分支保护/CI/接收端机制。

## 10. 安全与隐私考虑

1. 事件块默认不得包含被拒/抹除身份细节。
2. 人类终端面板可显示细节以帮助用户判断，但文档必须明确“不要原样入库”。
3. installer/uninstaller 不得递归删除未证明属于本工具的目录。
4. dispatcher 不得吞掉其他 hook 的 stdin 或退出码。
5. 结构化事件中的 remote URL 可能含凭据或私有路径；默认只记录 remote logical name，URL 需脱敏或省略。
6. 测试不得使用真实用户凭据、真实私有 email 或本机隐私路径。

## 11. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| roster 免 baseline 的 spec 解释争议 | conformance 审核失败或过度打扰用户 | 先按严格方向实现；把该点列为上游澄清项 |
| Python 依赖不被接受 | 安装面收窄 | 审计明确决策；若否决则重新评估 shell+awk 能力边界 |
| legacy 用户被新硬错误阻断 | 迁移成本高 | 保留 legacy mode；错误信息给出迁移指引；结构错误仍 fail closed |
| baseline 在多人/多设备场景频繁提示 | 确认疲劳 | 记录有意变更；评估 upstream 是否需要合法切换的持久豁免语义 |
| dispatcher 误伤第三方 hook | 破坏既有流程 | 明确迁移备份、退出码聚合与 uninstall 恢复测试 |
| 事件输出被直接复制导致泄漏 | 违背 §6.4 | 入库块与人类面板分离；测试扫描 email 泄漏 |

## 12. 待审计决策点

| id | 决策点 | 推荐 |
|---|---|---|
| D1 | roster 内身份是否免 baseline | **不免**；除非 upstream 先修订 spec |
| D2 | 是否接受 Python 3 标准库依赖 | **接受**；否则无法可信支持 JSONL/结构化输出 |
| D3 | PR #2 处理 | **小修正后先合并为 partial baseline**，不要扩成巨型 PR |
| D4 | baseline 粒度 | 初版用最近 push tip 作者（偏严格）；同时向上游澄清是否应为作者集合 |
| D5 | 配置文件形态 | 推荐根级 `author-drift-guard.json` + legacy fallback；审计重点检查是否形成第二权威 |
| D6 | 版本策略 | 引入 SemVer；完整 conformance 前不宣称 stable conforming release |
| D7 | hook composition 范围 | 本 CR 内解决，因为是真实部署 blocker，但不要求修改 ai-signature-guard 源仓库 |

## 13. 审计请求

请审计 agent 至少回答：

1. 本 CR 是否完整覆盖 issue #3 与 profile §6 的 normative 要求？是否有漏项或误读？
2. 推荐设计是否把 implementation 自主权越界扩张成了 protocol 权威？特别是配置文件、mechanism descriptor、event schema。
3. baseline/roster 语义解释是否成立；若严格实现导致不可用，应该改实现还是反馈上游？
4. Python 核心 + 薄 hook shim 是否是本仓库上下文下的合理技术路线？
5. 四条处置闭集的 hook/agent 分工是否足以称为 mechanism 行为，还是必须全部在 hook 内完成？
6. 配置契约能否同时满足 legacy AGENTS 项目和 apd JSONL roster 项目，且不制造多点失步？
7. confirmation event 是否足以落入项目 decision_log，且默认满足防回泄？
8. hook dispatcher/versioned installer/uninstaller 设计是否存在安全风险？
9. 测试矩阵是否足以作为首个 implementation conformance 验证证据？
10. 哪些内容应拆出本 CR，避免范围过大？

## 14. 推荐结论摘要

推荐按以下路线推进：先收口 PR #2 为 partial baseline；以 Python 核心实现完整 conformance；用显式机器配置兼容 legacy 与 JSONL roster；用结构化 confirmation event 对接 decision_log；同轮解决 pre-push composition 与 installer 安全；最终以条款级测试矩阵和 apd 集成证据回报 issue #3。

本文是待审计提案，不代表以上决策已批准。
