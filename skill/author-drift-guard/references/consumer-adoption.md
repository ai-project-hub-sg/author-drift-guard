# Consumer 接入与 AGENTS 贡献者约束撰写指南

> 本文是 author-drift-guard consumer（接入本工具的下游项目）的接入契约与约束区撰写指南的唯一详细权威。`SKILL.md` 只放入口性规则，不复制本文内容。
> 版本定位：依据 CR-0007（2026-12-24 批准方向）撰写，对应 mechanism implementation 0.x（contract v2 候选）；对账时以本文在本仓库的 git 历史为准。

## 0. 本指南的权威地位（先读）

本指南包含两类性质不同的内容，读者必须先能区分：

1. **机制事实**：本工具 hook/核心的实际机器行为——什么写法触发结构硬错误、什么状态阻断或要求确认、roster 与 baseline 如何解析。这是对工具行为的如实描述，不是“推荐”，不因任何其他文档的说法而改变。其他来源在这部分与本指南表面冲突时，通常意味着对方在描述不同对象、不同版本或已过时；以实测和各源版本对账为准。
2. **撰写建议**：约束区怎么写更清晰、更不容易触发硬错误的 safe-authoring baseline（安全撰写基线）。这部分是**本工具的过渡性建议，不是跨实现撰写权威**。上游 authoring 层（agents-md-authoring）就同一主题有现行有效规则且与本建议冲突时，暂停并询问用户，不要任择其一，更不要混合两者。

下游项目同时 opt-in 多个治理项目（authoring companion、mechanism 工具、生成编排工具）是常态。就“Git 贡献者身份约束”这同一主题，多个来源可能各有推荐。本指南自身也是发声源头之一，因此第 8 节给出冲突盘点与处置规则；在上游就多源头冲突给出统一协议（agents-md-authoring issue #73）之前按第 8 节执行，之后按变更控制对齐或退役撰写建议层——这是本指南预先承诺的**让位规则**。

## 1. 事实分层与权威归属

| 事实 | contract v2 权威 | legacy fallback | 冲突处理 |
|---|---|---|---|
| acting identity 取值（本机当前提交身份） | 当前 git config 或项目声明的等价执行机制的**现场事实** | 当前 git config；legacy 不做 repo-local 硬检查 | 文档永远不是取值权威，取值不复制进任何文档 |
| policy（漂移处置策略） | `author-drift-guard.json` 的 `policy` 字段 | 根 `AGENTS.md`/`AGENTS.override.md` 的精确三枚举；override 优先 | 配置模式下 legacy `约定：` 行不参与策略解析 |
| roster（允许身份名单） | config 声明的单一位置与格式；新项目推荐 JSONL | AGENTS legacy 身份块中的 `允许身份：` 行 | 多权威、未声明 roster、格式混用均 fail-closed |
| baseline（上次 push 作者基线） | 本机 reflog/remote-tracking 可重建事实 | 同左 | 不可写进文档，不可伪造 |
| 行为红线 | AGENTS 约束区 | 同左 | 可比机制最低要求更严格，但不得冒充机器已强制 |
| 机制选举/变更理由/确认事件 | 项目 decision_log/GIT_GOVERNANCE | 同左 | config 只是机器指针，不取代治理决策记录 |

## 2. 约束区撰写规则与强制载体

每条规则标注强制载体，不要混为一谈。标签含义：**机器硬错误**＝结构性问题，hook fail-closed 必然拦截；**机器强制门禁**＝漂移/过渡状态触发的阻断或人为确认要求；**撰写建议**＝安全撰写基线，违反不会产生机器错误但会带来漂移与冲突风险；**能力边界**＝本工具做不到、不得声称已强制的事。

1. 【撰写建议；写成 email 形 token 则是机器硬错误】不在约束区写 acting identity 的具体 `user.name`/`user.email` 取值。身份取值以 git config 现场查询为准，文档不复制取值。
2. 【撰写建议】约束区不写机器文件位置，例如 `author-drift-guard.json` 或 roster JSONL 路径；可以链接人类治理入口（如 GIT_GOVERNANCE 文档）。
3. 【机器硬错误】contract v2 JSONL roster 模式下不写 `允许身份：` 行——它会与声明的 roster 构成多权威或未声明 roster 结构错误，push 必然被拦。
4. 【能力边界】不声称 roster 等于设备绑定、作者认证或 server-side authorization。roster 不构成设备绑定：它只表示“项目承认这些作者身份合法”。
5. 【能力边界】项目可以选择比机制最低要求更严格的行为红线，但必须写明它属于行为层窄化；不要让读者误以为当前 hook 已完整机器强制该额外语义。
6. 【撰写建议】约束区的修改遵循项目自己的 mutation/授权规则（例如变更控制、CR 或用户明确点名），agent 不得擅自改写。

## 3. contract v2 推荐写法

推荐片段采用“机制 + 行为红线”形式：不含身份取值、roster 条目或机器文件位置。将以下 blockquote 内容放入项目 AGENTS 的约束区（约束区标记形态按项目自身惯例，本文不展示标记行以免被扫描器当作真实标记）：

<!-- recommended-fragment:begin -->
```markdown
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：本地提交身份机制为 repo-local git config；身份取值以 git config 现场查询为准，本文不复制取值。允许身份名单是项目级合法性认可，其权威位置、变更流程和漂移确认记录见项目治理文档；发现名单外作者或与本机上次 push 作者基线不一致时暂停并询问。roster 合法性不构成设备绑定或作者认证。
> 修改约定请直接编辑本行；详细记录、检查流程和变更日志见 [GIT_GOVERNANCE](docs/GIT_GOVERNANCE.md)。
```
<!-- recommended-fragment:end -->

要点解读：

- “身份取值以 git config 现场查询为准，本文不复制取值”——文档不复制取值，避免取值漂移后文档变成错误权威；
- “权威位置、变更流程和漂移确认记录见项目治理文档”——约束区不写机器文件位置，用人类治理入口做指针；
- “发现名单外作者或与本机上次 push 作者基线不一致时暂停并询问”——对应机器强制门禁的实际行为，不夸大；
- “roster 合法性不构成设备绑定或作者认证”——能力边界的显式声明。

### 3.1 可选：strict device-local 追加句

项目明确要求“本机创作提交的作者还应等于本机当前 git config 身份”时，可以在行为红线中追加该句。但必须同时理解并标注其强制载体：

- 当前机制的名单门是“当前 config ∪ roster”——roster 内但不同于当前 config 的作者**不会**仅因不等于 config 被拦；
- 若 baseline 已与该身份一致，它也不一定触发确认；
- 因此这句额外红线现阶段主要依赖 agent/流程执行，除非项目另配 CI 或未来机制增强。把它写成“hook 已强制”是虚假声明。

## 4. legacy fallback 写法与迁移

没有 `author-drift-guard.json` 的仓库处于 legacy fallback。项目级 policy 只来自根 `AGENTS.md`/`AGENTS.override.md` 的精确三枚举（override 优先），措辞必须是以下三者之一，一字不差：

```markdown
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：每次单独询问
```

三个枚举值：`允许任意贡献者推送` / `push 前必须统一作者` / `每次单独询问`。只有 `每次单独询问` 对应 conforming `ask_each_time`；前两者映射到 legacy/non-conforming migration modes，不得包装成 conforming 选择。改写措辞（如“本地提交使用某某身份”）不匹配任何枚举时，legacy fallback 会输出显式 warning，并在无有效唯一身份 policy 时按 `ask_each_time` 兜底；warning 非阻断，但不得长期忽略。AI 署名、远端传输等其他策略块中的 `约定：` 行不参与身份 policy 解析。

legacy roster 如需使用，写完整身份行：

```markdown
> 允许身份：Additional User <additional@example.com>
```

注意：

- `additional@example.com` 只是示例，不得原样复制；
- 完整 `name <email>` 是默认推荐；email-only 行（只写邮箱）允许任意 name 配该 email，只在明确接受该宽度时使用；
- legacy fallback 不是完整 contract v2 配置模式；
- 迁移到 JSONL roster 后，AGENTS 中残留 `允许身份：` 行会导致多权威结构错误——迁移必须连旧行一起清理；
- legacy 模式下每次 push 会输出简短、非阻断迁移提示，应尽早完成迁移而不是长期忽略。

## 5. Consumer opt-in 检查清单

新项目接入 contract v2 的最小顺序：

1. 用户显式选择身份机制与 policy；conforming policy 使用 `ask_each_time`；
2. 按机制准备身份取值；repo-local 模式下由用户明确指定并写入仓库本地 git config，文档不复制取值；
3. 安装 hook/payload（见仓库根 README 安装节）；
4. 建立 roster；新项目推荐 `identity-roster-jsonl-v1`（JSONL 格式），并在项目治理文档写明其单一权威位置与 mutation_policy（增删流程）；
5. 在仓库根建立 `author-drift-guard.json`，声明 `identity_mechanism`、`policy`、`roster` 与 `decision_log` 指针；
6. 按第 3 节推荐片段撰写/修订 AGENTS 约束区；
7. 在项目 decision_log/治理文档记录机制选举、roster 权威、mutation_policy 与漂移确认记录格式；
8. 运行 installer `-Status` 与一次核心 scan（或测试性 push 前检查），先清掉全部结构硬错误再依赖强制层。

接口细节权威：`docs/interfaces/author-drift-guard-config-v1.md`（配置）、`docs/interfaces/identity-roster-jsonl-v1.md`（roster）、`docs/interfaces/confirmation-event-v1.md`（确认事件）。本文不复制其字段级定义。

## 6. 常见错误与机器结果

| 错误写法 | 机器结果 |
|---|---|
| 约束区散文中写 `Name <email>` 或裸 email | 机器硬错误：email hygiene 违规，push fail-closed（即使该邮箱等于当前 config 也不豁免） |
| config 未声明 roster 但 AGENTS 残留 `允许身份：` | 机器硬错误：未声明 roster |
| JSONL roster 与 AGENTS `允许身份：` 行并存 | 机器硬错误：多权威 |
| nested AGENTS 写项目级 policy | legacy 中不构成项目级权威（只有根文件决定）；config 模式中更不是策略来源 |
| 约束区写“只能某设备/某身份”但无额外机制 | 不是机器错误，但超出本工具能力边界——不得宣称已被 hook 强制 |
| 把 remote URL、仓库本地路径、身份细节写进 decision_log 确认事件 | 违反防回泄边界；事件必须去身份化 |
| 改写三枚举措辞（如“本地提交使用某身份”） | legacy 解析不匹配任何枚举，输出显式 warning；无有效唯一身份 policy 时按 `ask_each_time` 兜底。若含 email 同时构成 email hygiene 硬错误 |

约束区标记本身的形式规则：标记行必须是独立指令行（可选 Markdown `>` 引用前缀）；行内提及不算标记；独立指令行即使出现在文档示例或 fenced code 中也会被当作真实标记。本文因此刻意不展示标记行，只展示约束区内部 blockquote 片段。

## 7. 项目内部多层级冲突的机器解释

同一项目内，贡献者约束相关事实可能出现在多个载体。上游 issue #72 正在请求跨实现的权威层级协议；在其定案前，consumer 至少按本工具的机器解释执行：

1. `author-drift-guard.json` 存在即进入配置模式；legacy 三枚举不再参与 policy 解析；
2. 配置模式下 roster 只认 config 声明的位置与格式；其他任何被识别的 AGENTS roster 行按多权威或未声明 roster 处理；
3. legacy fallback 中，项目级 policy 只来自根 `AGENTS.md`/`AGENTS.override.md` 的精确三枚举，override 优先；nested AGENTS 只参与 roster/email hygiene，不构成项目级 policy 权威；
4. 无论配置模式还是 legacy，所有 tracked 文件中的约束区标记块都参与 email hygiene；普通正文不扫；
5. 行为层约束可以比机制最低要求更严格，但必须分清哪部分由 hook 机器强制、哪部分只靠 agent/流程；机器不能证明物理设备、认证作者或 server-side authorization；
6. 上游若给出跨实现权威层级裁决，本节按变更控制对齐；在此之前，不得把上游通用模板当作对本工具机器语义的替代解释。

## 8. 多源头冲突的盘点与处置

下游 opt-in 多个治理项目是常态：agents-md-authoring（authoring 层）、author-drift-guard（机制层）、ai-project-discovery（生成编排层）等都可能就“Git 贡献者身份约束”发声。上游 issue #73 正在请求统一的冲突检测与解决协议；定案前按本节执行。

### 8.1 盘点方法（检测）

opt-in 新治理项目、或撰写/修改约束区之前，做最小盘点：

1. 列出本项目当前 opt-in 的全部治理来源（authoring companion、mechanism 工具、生成编排工具、项目自身治理文档）；
2. 就“Git 贡献者身份约束”主题，标出每个来源是否发布过撰写指导，记录其版本/位置；
3. 存在两个以上来源时，逐条比对高冲突点：
   - 约束区能否写身份取值；
   - 约束区能否写机器文件位置；
   - roster 放在哪里、以什么格式；
   - 是否要求 strict device-local；
   - 约束块修改的授权要求；
4. 发现不一致即视为冲突，**不得静默任选或混合**；盘点结果与冲突点写入项目 decision_log 或当次 Review Packet。

### 8.2 临时解决规则（上游定案前）

1. 机制事实层不存在“选择”：hook 的机器行为不因撰写偏好改变；结构硬错误必须先修复，否则 push 必然 fail-closed；
2. 撰写建议层的冲突：暂停并询问用户，由项目实例显式裁决并记录 decision_log——裁决记录必须包含冲突的两个来源、各自版本/位置、所选写法与理由；
3. 临时裁决是项目级事实，不回流修改任何上游/工具文档；上游定案后按变更控制复审该裁决是否退役。

### 8.3 让位规则（上游定案后）

上游就多源头冲突检测与解决给出协议后，本指南的撰写建议层按变更控制对齐或退役；机制事实层不受影响——它本来就是工具行为的如实描述，而非撰写权威。

## 9. 边界提醒

本指南不改变以下事实：

- 只有安装了 hook 的仓库与机器才有 git 强制层；skill/文档层依赖 agent 遵循；
- `git push --no-verify`、网页端操作、其他机器 push 不在覆盖范围；
- 严格设备绑定/作者认证需要 commit signing、server-side pre-receive/CI 或平台权限机制，不是本工具能力。

完整能力边界以仓库根 README 的 Coverage boundary 节为准。
