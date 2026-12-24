# CR-0007：consumer 接入指南与 AGENTS 贡献者约束撰写收口

| 字段 | 值 |
|---|---|
| 类型 | CR |
| 日期 | 2026-12-24 |
| 依据版本 | `main` `36e4bcb` |
| 关联文件 | [author-drift-guard skill](../../skill/author-drift-guard/SKILL.md)、[README](../../README.md)、[配置接口](../interfaces/author-drift-guard-config-v1.md)、[roster 接口](../interfaces/identity-roster-jsonl-v1.md)、[agents-md-authoring issue #71](https://github.com/ai-project-hub-sg/agents-md-authoring/issues/71)、[agents-md-authoring issue #72](https://github.com/ai-project-hub-sg/agents-md-authoring/issues/72)、[agents-md-authoring issue #73](https://github.com/ai-project-hub-sg/agents-md-authoring/issues/73) |
| 效力与授权 | 本文件是变更提案，不构成批准或授权；实施、修改其他文件、push、开 PR、merge、评论 issue/PR、跨仓修改、force push、删除分支均需用户另行明确授权 |

## 0. 一分钟速览

结论【建议】：author-drift-guard 需要补一份**可独立使用且自带多源头共存设计的 consumer（接入本工具的下游项目）接入与 AGENTS 约束区撰写指南**。“独立”指 consumer 不安装 agents-md-authoring 也能正确接入；“共存”指指南必须明示自身权威地位、区分机制事实与撰写建议、教会 consumer 盘点和处置多源头冲突——因为下游同时 opt-in 多个治理项目是常态，本指南自身也将成为发声源头之一，不能加重冲突问题。

阅读提示：本节约需 4 分钟，略超默认预算，因为独立指南、skill 触发面和上游 issue 关系需要同屏判断；只想决定实施形态和规则强度时可直接看 D1（consumer 指南承载形态）与 D2（约束区撰写规则的规范强度）。

最重要的发现：

1. **F1（consumer 指南缺失，阻断开工）**【已核实】：现状是本仓 skill 只覆盖 push 时如何扫描与处置，没有覆盖 consumer 初次接入、写 AGENTS 约束区或迁移 legacy（旧版兼容）roster 时的撰写规则；不改的后果是下游只能凭直觉或复制旧模板，继续写出与机器检查冲突的约束；建议是补一份随 skill 分发的 consumer contract（使用本机制时必须遵守的接入契约）。用户已明确指出：其他项目不依赖 agents-md-authoring 时，本项目也必须能独立给出下游约束区撰写建议。
2. **F2（skill 触发面缺失，阻断合入）**【已核实】：现状是当前 skill description 主要匹配“即将 git push”的场景；不改的后果是 consumer 初始化或编辑 AGENTS 身份约束时，agent 未必加载本 skill，指南即使写在仓库文档里也可能在需要时不可见；建议是同时扩大 skill 触发描述和正文入口。
3. **F3（机器解释与常见直觉相反，阻断合入）**【已核实】：现状是约束区内散文形式的具体作者邮箱会触发结构硬错误，contract v2（当前冻结的机器配置/接口版本）JSONL roster（机器可读允许身份名单）模式下残留 `允许身份：` 行会构成多权威错误；不改的后果是 consumer 按“写清楚身份”的直觉操作反而会 fail-closed（出错时默认拦住，不静默放行）；建议是把机器结果写进面向 consumer 的反例说明。
4. **F4（上游问题存在但不替代本仓责任，可后移跟踪）**【已核实】：agents-md-authoring issue #71 已记录旧模板把身份取值占位写进约束区导致 fail-closed；issue #72 已请求上游定义**项目内部**多层级约束载体的权威层级；issue #73 已请求上游定义**跨项目/跨层多源头指导**的冲突检测与解决协议。上游答案重要，但本仓仍需先把自己的 mechanism-specific consumer contract（特定于本机制实现的接入契约）写清楚。
5. **F5（本指南自身会成为多源头之一，阻断合入）**【已核实】：用户明确指出——agents-md-authoring、author-drift-guard、ai-project-discovery 以至更多项目都在四层架构的 1/2/3 层就 Git 贡献者主题发声，下游 opt-in 多个项目是常态，冲突是大概率事件，不能假设下游遇不到。本 CR 一旦实施，author-drift-guard 就是这些源头之一；若指南不自带共存设计（机器事实与撰写建议分层、自身权威地位标注、冲突检测与临时解决指引），它本身就在加重 #73 所描述的结构性问题。

需要用户决定：

- **D1（consumer 指南承载形态）**：推荐 A——在 `skill/author-drift-guard/references/consumer-adoption.md` 建立唯一详细权威，SKILL.md 增加触发与摘要入口，README/docs 地图链接到同一位置，并补静态测试。备选 B 只在 `docs/guides/` 写文档；备选 C 在 SKILL 与文档中复制完整指南。选项代价见 §3.1；未明确答复时默认不实施。
- **D2（约束区撰写规则的规范强度）**：推荐 A——同时写机器强制 minimum（最低可机器执行要求）和本项目 safe-authoring baseline（安全撰写基线），但逐条标注哪些会 fail-closed、哪些只是撰写建议；备选 B 只写机器强制规则；备选 C 把 strict device-local（本机身份必须与当前 config 一致）的额外行为红线设为默认。选项代价见 §3.2；未明确答复时默认不实施。

未明确授权实施时：只保留本 CR 草案，不实施本 CR、不因本 CR 修改其他文件、不进行任何远端操作。

实施授权回复模板：

```text
授权：允许按 CR-0007 在本地分支实施并提交 consumer adoption 指南、skill 入口与测试修改；不允许 push、merge、评论 issue/PR
```

## 1. 当前事实

以下事实均为【已核实】：

- 当前 `skill/author-drift-guard/SKILL.md` 的 frontmatter 与正文聚焦 push 触发、扫描方式、四处置闭集、防回泄和覆盖边界；没有“consumer 初次接入/撰写 AGENTS 约束区”的章节（证据 E1）。
- README 的“安装”章节说明如何挂载技能和安装 hook，并另列 legacy 约定语法；它没有说明“安装 hook 不等于完成 contract v2 consumer opt-in”，也没有指向 config、roster、decision_log 与 AGENTS 撰写的组合接入流程（证据 E2）。
- contract v2 配置接口已经规定：配置模式下 roster 只认 `author-drift-guard.json` 声明的位置；JSONL roster 与 AGENTS roster 行混用是多权威硬错误；未声明 roster 时出现 AGENTS roster 行也是结构错误（证据 E3）。
- 核心实现会把约束区或 legacy 身份块中、除合法 `允许身份：` roster 行之外的 email 形 token 记为结构错误；无论该邮箱是否等于当前 git config，都不是豁免理由（证据 E4）。
- 上游 agents-md-authoring 已有一个真实下游反馈 issue #71：旧 AGENTS 模板引导 consumer 把 acting identity 取值写进约束区，从而在 author-drift-guard contract v2 下 fail-closed。issue #72 请求上游定义**项目内部**多层级贡献者约束的权威层级；issue #73 请求上游定义**跨项目/跨层多源头指导**的冲突检测与解决协议——后者才是用户本次强调的核心问题（证据 E5）。
- 上游 contract v2 spec 的层间规则只规范 normative authority（协议语义裁判权）：implementation tool 的判定语义来自 core/profile 文本，tool 自身文档不是协议权威，tool 可以更严格但不得自称代表协议。它没有规范 operative guidance（agent 生成/维护约束块时实际阅读和执行的散文指导、模板、README、consumer 指南）的跨项目注册、血缘与对账（证据 E7）。
- 本仓 conformance 报告早已声明 consumer integration 后续另开 issue/CR；本 CR 正是该缺口的收口提案（证据 E6）。

解释性判断：

- 【推测】下游反复写错，不只是因为上游模板旧；即使上游模板修复，consumer 仍需要知道本项目的机器解释、config/roster 组合和 legacy 迁移边界。
- 【建议】本仓不应复制 agents-md-authoring 的全部通用 AGENTS 写作理论；应提供一份“使用 author-drift-guard 时必须知道的最低约束区写作与接入契约”，并明确哪些是机器强制、哪些只是行为层建议。

## 2. 目标与非目标

### 2.1 目标

- G1：consumer 不安装、不阅读 agents-md-authoring 时，也能通过 author-drift-guard skill 获得独立的 AGENTS 贡献者约束撰写指导。
- G2：skill 在两类场景都可被发现：push 前检查；consumer opt-in、初始化、迁移或编辑 AGENTS 身份约束。
- G3：指南明确区分 acting identity、allowed roster、last-push baseline、policy、机制 config、行为层红线和 decision_log 的权威归属。
- G4：指南给出 contract v2 推荐写法、legacy 迁移期写法和常见反例；反例必须说明会导致什么机器结果。
- G5：指南明确本实现内的冲突处理：config 模式与 legacy fallback、根/nested/override AGENTS、JSONL roster 与 `允许身份：` 行、行为层窄化与机器强制能力。
- G6：机器测试防止指南缺失、触发词回退、推荐模板重新引入 email 形 token 或约束区标记示例事故。
- G7：指南自带多源头共存设计——明确标注自身权威地位（机制事实 vs 过渡性撰写建议）、给出 consumer 检测多源头冲突的盘点方法、约定上游协议（issue #73）定案前的临时解决规则与定案后的让位规则。

### 2.2 非目标

- 不实现 installer scaffold/doctor 子命令；本轮只补文档、skill 入口与测试。是否让 installer 生成 config/roster 模板是后续独立变更。
- 不修改 hook 核心扫描语义、配置 schema、roster schema 或 confirmation event schema。
- 不把 agents-md-authoring 的通用 authoring contract 复制成本仓第二权威；本仓只写使用本 mechanism 时必须知道的 consumer contract。
- 不替上游回答 issue #72 的跨实现最终裁决；本仓先明确自己的实现层解释，未来上游定案后如需对齐另走变更控制。
- 不修改任何下游仓库，不 push、不开 PR、不 merge。

## 3. 方案与设计

### 3.1 D1（consumer 指南承载形态）

| 方案 | 好处 | 代价/风险 | 结论 |
|---|---|---|---|
| A. skill 内 reference 为详细权威 + SKILL 摘要入口 + README/docs 链接 + 测试 | 随 skill junction 一起分发；consumer 不依赖 agents-md-authoring；权威单份且可发现 | 需要谨慎控制 SKILL.md 摘要，避免复制全文漂移 | 推荐 |
| B. 只在 `docs/guides/` 写指南 | 编写最简单 | agent 在 consumer 撰写 AGENTS 时未必加载仓库文档；skill 独立可用性不足 | 不推荐 |
| C. SKILL.md 与文档各放一份完整指南 | 表面上最直接 | 双份事实必然漂移，违背本项目单一权威原则 | 拒绝 |

推荐 A 的关键不是把指南藏进 reference，而是让 SKILL.md 明确：凡涉及 consumer opt-in、初始化、迁移或编辑 AGENTS 贡献者身份约束，agent 必须先读随 skill 分发的 reference。reference 与 SKILL.md 同目录树分发，因此不依赖仓库外文档或上游 skill。

### 3.2 D2（约束区撰写规则的规范强度）

| 方案 | 好处 | 代价/风险 | 结论 |
|---|---|---|---|
| A. 机器强制 minimum + safe-authoring baseline 并分层标注 | 既能独立指导下游，又不会把撰写建议伪装成机器强制；最贴近用户“反复写错”的实际问题 | 需要每条规则标明强制载体，写作与测试稍复杂 | 推荐 |
| B. 只写机器强制规则 | 最保守，最少越权 | 下游仍不知道推荐写法；“不写错”不等于“知道怎么写” | 不推荐 |
| C. strict device-local 设为默认 | 与部分上游项目行为红线更一致 | 当前 hook 并未把“roster 内但不同于当前 config”单独作为硬错误；默认采用会夸大强制能力 | 拒绝为默认，可列为可选项目策略 |

推荐 A 下，reference 必须逐条区分三类语义：

1. **机器硬错误**：当前 core 会 fail-closed 的结构问题，例如约束区散文 email、roster 多权威、未声明 roster；
2. **机器强制门禁**：当前 core 会阻断或要求确认的 drift/transition/结构状态，例如名单外作者、baseline 不一致、transition state；
3. **撰写建议**：本项目为避免误写和治理漂移而推荐的 safe-authoring baseline，例如约束区不复制 acting identity 取值、不写机器文件位置；这些建议本身不全是当前 core 的结构硬错误，但必须明确标注为撰写层规则。

### 3.3 产物布局

建议实施产物：

1. 新增 `skill/author-drift-guard/references/consumer-adoption.md`：详细 consumer 接入与约束区撰写唯一权威。
2. 修改 `skill/author-drift-guard/SKILL.md`：
   - frontmatter description 增加 consumer opt-in、AGENTS 贡献者约束撰写/迁移等触发语义；
   - 正文在“触发时机”后增加简短一节，列出三条入口性写作规则，并要求先读 reference；
   - 不复制 reference 的完整模板和矩阵。
3. 修改 `README.md`：在安装章节后说明 hook 安装只是强制层部署，完整 consumer opt-in 还需要 config/roster/decision_log/AGENTS 约束撰写，并链接同一 reference。
4. 修改 `docs/README.md`：在文档地图中加入 consumer adoption reference 入口。
5. 修改测试：在 `tests/test_interface_artifacts.py` 增加静态契约；必要时新增小型测试模块验证推荐模板片段的结构安全性。

不新增 `docs/guides/` 副本，避免同一指南出现第二权威。

### 3.4 reference 必备内容

`consumer-adoption.md` 至少包含以下部分（A–F），外加 §3.6 规定的多源头共存四部分（不在这里重复其内容）：

#### A. 事实分层与权威归属

用表格明确：

| 事实 | contract v2 权威 | legacy fallback | 冲突处理 |
|---|---|---|---|
| acting identity 取值 | 当前 git config 或项目声明的等价执行机制现场事实 | 当前 git config；legacy 不做 repo-local 硬检查 | 文档永远不是取值权威 |
| policy | `author-drift-guard.json` 的 `policy` | 根 AGENTS/override 的精确三枚举；override 优先 | config 模式下 legacy `约定：` 不参与策略解析 |
| roster | config 声明的单一位置；推荐 JSONL | AGENTS legacy 身份块中的 `允许身份：` 行 | 多权威、未声明 roster、混用格式均 fail-closed |
| baseline | 本机 reflog/remote-tracking 可重建事实 | 同左 | 不可写进文档，不可伪造 |
| 行为红线 | AGENTS 约束区 | 同左 | 可比机器 minimum 更严格，但不得冒充机器已强制 |
| 机制选举/变更理由/事件记录 | 项目 decision_log/GIT_GOVERNANCE | 同左 | config 只是机器指针，不取代治理决策 |

#### B. 约束区撰写规则与强制载体

至少包括，并逐条标注强制载体：

1. 【撰写建议；若写成 email 形 token 则是机器硬错误】不写 acting identity 的具体 `user.name`/`user.email` 取值；
2. 【撰写建议】不在约束区写机器文件位置，例如 `author-drift-guard.json` 或 roster JSONL 路径；可链接人类治理入口；
3. 【机器硬错误】contract v2 JSONL roster 模式下不写 `允许身份：` 行；
4. 【能力边界】不声称 roster 等于设备绑定、作者认证或 server-side authorization；
5. 【能力边界】若项目选择比 mechanism minimum 更严格的行为红线，必须写明这属于项目行为层窄化，不能让读者误以为当前 hook 已完整机器强制该额外语义；
6. 【撰写建议】修改约束区必须遵循 consumer 项目自己的 mutation/授权规则。

#### C. contract v2 推荐约束片段

推荐片段采用机制 + 行为红线，不含身份取值、roster 条目或机器文件路径。方向示例（实施时可按审核意见精修措辞，但不得重新引入取值/路径）：

```markdown
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：本地提交身份机制为 repo-local git config；身份取值以 git config 现场查询为准，本文不复制取值。允许身份名单是项目级合法性认可，其权威位置、变更流程和漂移确认记录见项目治理文档；发现名单外作者或与本机上次 push 作者基线不一致时暂停并询问。roster 合法性不构成设备绑定或作者认证。
> 修改约定请直接编辑本行；详细记录、检查流程和变更日志见 [GIT_GOVERNANCE](docs/GIT_GOVERNANCE.md)。
```

可选 strict device-local 追加句必须单独标注适用前提与能力边界。例如项目明确要求“本机创作提交的作者还应等于本机当前 git config 身份”时，可以追加该行为红线；但指南必须说明：当前 mechanism 的名单门是“当前 config ∪ roster”，并不会把“roster 内但不同于当前 config”单独作为硬错误；若 baseline 已与该身份一致，它也不一定触发确认。因此该额外红线现阶段主要依赖 agent/流程执行，除非项目另配 CI 或未来 mechanism 增强。

#### D. legacy 迁移期写法

legacy fallback 下仍可使用精确三枚举，例如：

```markdown
> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 约定：每次单独询问
```

如需 legacy roster，可使用完整身份行：

```markdown
> 允许身份：Additional User <additional@example.com>
```

指南必须说明：

- `additional@example.com` 只是示例，不得原样复制；
- 完整 `name <email>` 是默认推荐；email-only 行会允许任意 name 配该 email，只应在明确接受该宽度时使用；
- legacy 模式不是完整 contract v2 配置模式；
- 迁移到 JSONL roster 后，AGENTS 中残留 `允许身份：` 行会导致多权威结构错误；
- `push 前必须统一作者` 和 `允许任意贡献者推送` 是 legacy/non-conforming migration modes，不得包装成 conforming 选择。

#### E. consumer opt-in 检查清单

指南应给出最小顺序：

1. 用户显式选择身份机制与 policy；conforming policy 使用 `ask_each_time`；
2. 按机制准备身份取值；repo-local 模式下由用户明确指定并写入仓库本地 config，文档不复制取值；
3. 安装 hook/payload；
4. 建立 roster；新项目推荐 `identity-roster-jsonl-v1`，并写明 authority 与 mutation_policy；
5. 建立 `author-drift-guard.json`，声明 mechanism、policy、roster 与 decision_log 指针；
6. 按推荐片段修改 AGENTS 约束区；
7. 在治理文档/decision_log 记录机制选举、roster 权威、mutation_policy 与漂移确认记录格式；
8. 运行 installer status 与一次核心 scan/测试 push 前检查，先清掉结构硬错误。

#### F. 反例与机器结果

至少覆盖：

- 在约束区散文中写 `Name <email>`：email hygiene 结构错误；
- config 未声明 roster 但 AGENTS 残留 `允许身份：`：未声明 roster 结构错误；
- JSONL roster 与 AGENTS roster 行并存：多权威结构错误；
- nested AGENTS 写项目级 policy：legacy 中不作为项目级权威；config 模式中更不能当作策略来源；
- 行为层写“只能某设备/某身份”但没有任何额外机制：超出本工具能力边界，不得宣称已被 hook 强制；
- 把 remote URL、仓库本地路径、身份细节写进 decision_log 事件：违反防回泄边界。

### 3.5 多层级冲突的本实现解释

reference 应明确：在上游 issue #72 有跨实现答案前，author-drift-guard consumer 至少按以下机器解释执行：

1. `author-drift-guard.json` 存在即进入配置模式；legacy 三枚举不再参与 policy 解析。
2. 配置模式下 roster 只认 config 声明的位置与格式；其他任何被识别的 AGENTS roster 行按多权威或未声明 roster 处理。
3. legacy fallback 中，项目级 policy 只来自根 `AGENTS.md` / `AGENTS.override.md` 的精确三枚举，override 优先；nested AGENTS 只参与 roster/email hygiene，不构成项目级 policy 权威。
4. 无论配置模式还是 legacy，所有 tracked 文件中的约束区标记块都参与 email hygiene；普通正文不扫。
5. 行为层约束可以比 mechanism minimum 更严格，但消费者必须知道哪部分由 hook 机器强制、哪部分只靠 agent/流程。机器不能证明物理设备、认证作者或 server-side authorization。
6. 上游若未来给出跨实现权威层级裁决，本指南可按变更控制对齐；在此之前，consumer 不得把上游通用模板当作对本项目机器语义的替代解释。

### 3.6 多源头指导冲突的共存设计（issue #73 的本仓侧响应）

用户已明确指出：agents-md-authoring、author-drift-guard、ai-project-discovery 以至更多项目在四层架构的 1/2/3 层就同一主题发声是常态，不能假设下游遇不到冲突。本 CR 实施后 author-drift-guard 即为源头之一，因此 reference 必须自带共存设计，而不是等上游 #73 定案后再补。

reference 必须包含以下四部分：

#### A. 自身权威地位声明

指南开头必须明示自己的地位，且与 contract v2 层间规则一致（tool 文档不是协议权威）：

1. **机制事实部分**（什么写法会触发结构硬错误、什么状态会阻断或要求确认、roster/baseline 如何机器解析）是本工具行为的如实描述，不是“推荐”，不因其他源头的说法而改变；与其他源头在这部分出现表面冲突时，通常意味着对方在描述不同对象或已过时，consumer 应以实测和各源版本对账为准；
2. **撰写建议部分**（safe-authoring baseline）是本工具的过渡性建议，**不是跨实现撰写权威**；上游 authoring 层（agents-md-authoring）就同一主题有现行有效规则且与本建议冲突时，consumer 应暂停并询问用户，而不是任择其一；
3. 指南必须给出自身的版本/日期定位，使对账可执行。

#### B. consumer 冲突盘点方法（检测）

指南必须教会 consumer/agent 在 opt-in 或撰写约束区前做最小盘点：

1. 列出本项目当前 opt-in 的全部治理来源（authoring companion、mechanism 工具、生成编排工具、项目自身治理文档）；
2. 就“Git 贡献者身份约束”主题，标出每个来源是否发布过撰写指导及其版本/位置；
3. 存在两个以上来源时，逐条比对以下高冲突点：约束区能否写身份取值、能否写机器文件位置、roster 放哪里、是否要求 strict device-local、约束块修改的授权要求；
4. 发现不一致即视为冲突，**不得静默任选或混合**；盘点结果和冲突点写入项目 decision_log 或当次 Review Packet。

#### C. 临时解决规则（上游 #73 定案前）

1. 机制事实层不存在“选择”：hook 的机器行为不因撰写偏好改变，结构性硬错误必须先修复，否则 push 必然 fail-closed；
2. 撰写建议层的冲突：暂停并询问用户，由项目实例（第四层）显式裁决并记录 decision_log——裁决记录必须包含冲突的两个来源、各自版本/位置、所选写法与理由；
3. 临时裁决是项目级事实，不回流修改任何上游/工具文档；上游定案后按变更控制复审该裁决是否退役。

#### D. 让位规则（上游 #73 定案后）

指南必须声明：上游就多源头冲突检测与解决给出协议后，本指南的撰写建议层按变更控制对齐或退役，机制事实层不受影响。实施本 CR 时不预言上游答案形态，只预留让位承诺。

### 3.7 示例与扫描器自引用安全

指南必须展示错误/正确片段，但本仓核心会把独立指令行形式的约束区标记当作真实标记，即使它们出现在 fenced code 中。实施时：

- 不在指南中写独立成行的真实 BEGIN/END 标记；
- 只展示约束区内部 blockquote 片段，并用文字说明应放入 consumer 现有约束区；
- 如确需提及标记名，使用行内代码或拆分表述，不写成独立指令行；
- 测试中断言 reference 不存在可被核心识别为约束区边界的独立指令行。

### 3.8 测试设计

建议新增或扩展测试覆盖：

1. skill frontmatter description 同时包含 push 触发与 consumer/AGENTS 约束撰写触发语义；
2. `skill/author-drift-guard/references/consumer-adoption.md` 存在，且 SKILL.md 明确要求 consumer 接入/约束撰写前阅读它；
3. reference 包含必备短语：取值不复制、约束区不写机器文件位置、roster 不构成设备绑定、contract v2、legacy fallback、多权威、`ask_each_time`，且存在“机器硬错误/机器强制门禁/撰写建议”的分层标注；
4. reference 包含多源头共存四部分：自身权威地位声明（含“不是跨实现撰写权威”措辞）、冲突盘点方法、临时解决规则（含 decision_log 裁决记录要求）、让位规则；
5. 推荐 contract v2 片段不含 email 形 token、不包含 `允许身份：`、不包含 `author-drift-guard.json` 或 roster JSONL 路径；
6. reference 不含可被核心识别的独立约束区 BEGIN/END 指令行；
7. README 与 docs/README 均链接到同一 canonical reference，且不复制完整指南；
8. 既有 markdown lifecycle/steady 检查继续通过。

## 4. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| 本仓指南被误读为跨实现通用 authoring contract | 与上游未来裁决冲突，加重 #73 的多源头问题 | 指南开头强制自身权威地位声明；机制事实与撰写建议分层标注；上游定案后走变更控制对齐或退役 |
| 指南成为多源头冲突的新增源头 | consumer 面对更多发散建议 | §3.6 共存设计为合入前置：冲突盘点方法、临时解决规则、让位规则缺失则测试不通过 |
| SKILL 摘要与 reference 漂移 | consumer 看到矛盾规则 | SKILL 只放入口性规则和阅读入口，不复制模板/矩阵；测试检查入口与必备短语 |
| strict device-local 写法被误以为 hook 已强制 | 安全声明夸大 | 指南单独标注 mechanism minimum 与额外行为红线的强制载体 |
| 示例中的约束区标记被核心当真 | 本仓自身扫描/测试 fail-closed | 示例只放内部片段；测试断言无独立标记指令行 |
| consumer 仍要求 installer 自动生成配置 | 指南落地成本仍在 | 本轮如实列为非目标；后续可另开 installer scaffold/doctor CR |

## 5. 验证计划

实施完成后至少执行：

```bash
python -X utf8 -m unittest tests.test_interface_artifacts tests.test_markdown_lifecycle
python -X utf8 -m unittest discover -s tests
```

并补充一次针对性自查：

1. 用核心扫描函数检查本仓根 AGENTS 解析结果未发生变化；
2. 检查新增 reference 的 Markdown 链接均能通过 lifecycle steady；
3. 检查推荐片段不会引入 email hygiene 或 roster 多权威示例误导；
4. 在 commit message 中记录实际测试结果。

## 6. 下游传播与上游关系

- 本 CR 实施后直接改变 skill 分发内容；由于本机 skill 采用 junction，merge 进 main 后本机已挂载技能库会自动看到新内容，不需要复制同步。
- 不自动修改任何 consumer 仓库。consumer 需要按指南自行或由 agent 经授权迁移。
- issue #71、#72、#73 是上游 agents-md-authoring 需要处理的问题。本 CR 不评论、不关闭、不代表上游立场；只保证 author-drift-guard 自身在上游答案缺位时也能给出独立、明确、不过度声称的 consumer 指导，且该指导自带多源头共存设计（§3.6），不加重 #73 描述的结构性问题。

## 7. 证据附录

### E1 skill 当前内容核查（2026-12-24）

命令：

```bash
sed -n '1,180p' skill/author-drift-guard/SKILL.md
```

结果：正文覆盖触发时机、核心模型、配置/legacy、约束区扫描边界、核心 CLI、四处置、防回泄、分工边界和覆盖边界；未见 consumer 初次接入或 AGENTS 约束撰写章节。

### E2 README 安装与 legacy 说明核查（2026-12-24）

命令：

```bash
sed -n '53,112p' README.md
```

结果：安装章节只说明技能挂载、hook 安装、部署布局和生命周期操作；legacy 语法章节说明三枚举与 `允许身份：` 行，并提示 contract v2 推荐机器可读 roster，但没有完整 consumer opt-in 顺序。

### E3 配置接口规则核查（2026-12-24）

命令：

```bash
sed -n '1,180p' docs/interfaces/author-drift-guard-config-v1.md
```

结果：配置模式下 roster 只认配置声明；未声明 roster 或 JSONL roster 与 AGENTS roster 行并存均为结构错误；legacy fallback 只是兼容模式。

### E4 核心扫描行为核查（2026-12-24）

命令：

```bash
sed -n '528,556p' hooks/author_drift_guard.py
sed -n '723,752p' hooks/author_drift_guard.py
```

结果：约束区/legacy 身份块中非 roster 行的 email 形 token 会进入 `email_violations`；配置模式下 AGENTS roster 行会按未声明 roster 或多权威处理。

### E5 上游 issue 核查与创建（2026-12-24）

- 已存在 issue #71：`下游实例反馈：现行 AGENTS 模板身份块在 author-drift-guard contract v2 下结构硬错误（fail-closed）`。
- 新建议题 #72：`AGENTS 贡献者约束多层出现时的权威层级与冲突处理需要协议化`；创建后立即 GET 回读，标题与正文逐字一致。该 issue 覆盖**项目内部**多层级约束载体问题。
- 用户随后澄清其本意是**跨项目/跨层多源头指导冲突**（agents-md-authoring、author-drift-guard、ai-project-discovery 等在四层架构 1/2/3 层各有推荐，opt-in 多个项目的下游大概率遇到冲突，如何检测、如何解决）。核查上游 open issues（#57/#64/#65/#67/#71/#72）均无覆盖后，新建议题 #73：`同一治理主题在多个架构层/项目各有推荐时，冲突如何检测与解决需要协议化`；创建后立即 GET 回读，标题与正文逐字一致。

### E7 上游 contract v2 层间规则核查（2026-12-24）

命令：

```bash
sed -n '1,120p' ../agents-md-authoring/skills/agents-md-authoring/references/governance-contract-v2.md
```

结果：四层对象模型（core protocol / named profile / implementation tool / project instance）的层间规则包括“implementation tool 的判定语义来自 core/profile 文本；tool 自身文档不是协议权威。tool 可以比协议更严格（作为项目选择），但不得自称代表协议”。该规则只覆盖 normative authority 归属，未覆盖 operative guidance 的跨项目注册、血缘、对账与冲突解决——此缺口即 issue #73 的主题。

另核查 `../ai-project-discovery/skill/ai-project-discovery/references/companion-skills.md` 与 `SKILL.md`：ai-project-discovery 设计上把治理层委托给 agents-md-authoring companion、明确“不复制第二套治理真相”，但它是建项时把约束块物质化进下游项目的执行点；其自身仓库根 AGENTS.md 约束区仍为第一代散文内嵌身份取值写法（该仓库现状可直接核对），是多源头失配的真实实例。

### E6 conformance 残余缺口核查（2026-12-24）

命令：

```bash
sed -n '156,166p' docs/conformance/git-identity-governance-v1.0.0.md
```

结果：报告明确记录“尚无 ai-project-discovery 固定 fixture/pin commit 的端到端 dogfooding；consumer integration 后续另开 issue/CR”。
