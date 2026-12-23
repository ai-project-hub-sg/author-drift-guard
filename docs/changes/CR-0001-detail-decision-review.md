# CR-0001 细部设计决策审核单

| 字段 | 值 |
|---|---|
| 状态 | 全部 15 项已确认 / 后续接口冻结与开发已授权 |
| 日期 | 2026-12-22 |
| 关联 | [CR-0001](CR-0001-contract-v2-conformance.md)、[2026-12-22 推进路线裁决](../decisions/2026-12-22-contract-v2-route.md) |
| 用途 | 把 CR-0001 的细部设计拆成可逐项拍板的问题；每项给出边界例子、推荐选项和推荐原因 |
| 授权边界 | 本文记录细部决策确认；后续 push/PR、接口冻结和开发启动授权见 [2026-12-22 开发启动授权](../decisions/2026-12-22-development-authorization.md)；merge 当时未授权，squash merge PR #5 后续授权见 [2026-12-23 最终复审/merge 授权](../decisions/2026-12-23-final-review-merge-authorization.md) |
| 后续状态 | [2026-12-22 v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 已取代 D4，并细化 D11/D13/D16；本文保留原确认过程作历史记录，实施以最新决策链为准 |

## 0. 一分钟速览

本文把 CR-0001 的细部设计拆成 **15 个细部决策点**；全部 15 项均已按推荐项 A 确认：

1. **核心身份语义（已确认）**：D1=A（roster 不免 baseline）、D4=A（最近有效 push tip 作者集合；后被 V2-B1a 取代）、D8=A（JSONL 优先）、D9=A（不增加本机自述身份层）。
2. **配置与结构规则（已确认）**：D5=A（严格根级 JSON 配置）、D10=A（严格 JSONL schema）、D11=A（保留 legacy policy 但不跳过 baseline/结构）、D12=A（按机制矩阵检查）、D13=A（约束区 + legacy 块扫描）、D17=A（精确匹配 + legacy email-only 兼容）、D18=A（legacy fallback 保留但提示迁移）。
3. **执行与证据边界（已确认）**：D14=A（保守降级）、D15=A（当前 worktree 快照）、D16=A（事件严格去身份化）、D6=A（0.x + 版本单一来源）。

阅读提示：本文超过默认 3 分钟预算，因为用户要求逐项展开边界情况。15 项确认已完成；本文现在主要作为决策依据、边界例子和后续实现/复审对照表。

每项中 **A 都是推荐选项且最终均被选择**；不同题的 A 含义不同。后续用户已另行授权 push/开 PR、接口冻结和开始开发；merge、评论 issue 和跨仓修改仍未授权。

高层路线已经定案、本文不重复询问：D2（Python 核心）、D3（PR #2 不原样合并）、D7（installer/dispatcher 拆入 CR-0002）。

## 1. 如何使用本文

每项按同一结构写：

- **要确认什么**：这个问题到底在定什么；
- **选项**：A 为推荐项，B/C 为可替代项；
- **边界例子**：用具体场景说明选择后会怎样；
- **推荐原因**：为什么推荐 A；
- **代价/残余风险**：选择 A 也要付出什么。

本次通过逐项交互完成确认；以下格式仅作为后续类似审核的示例：

```text
D5=A，D10=A，D11=A，D12=A
```

也可以只确认部分项，例如：

```text
D5=A；D10 我要改成 B；D11/D12 暂不确定
```

本文中的邮箱和机器名都是示例，不对应真实身份。

### 1.1 为什么没有把每个字段名都列成一道选择题

本文只把**会改变用户可见语义、兼容边界或 conformance 风险**的设计列成决策点。以下事项不单独询问：

- **上游已经强制的要求**：四条处置闭集、无 tty 不得静默放行、入库内容不得回泄被拒身份、只查 author 不查 committer。若目标是 conforming implementation，它们不是本项目可自由选择的开放项；涉及兼容压力的例外（例如 D1 的 baseline 豁免）仍单独列出，因为用户可以选择接受或放弃该部分 conformance。
- **高层路线已经批准的事项**：Python 3 标准库核心、薄 shell shim、Python 缺失 fail-closed、PR #2 不原样合并、installer/dispatcher 拆入 CR-0002。
- **不改变治理语义的实现细节**：具体 Python 最低版本、shim 探测顺序、fixture 目录布局、测试辅助函数命名、coverage 报告文件名等。它们仍要在接口冻结 slice 中评审和测试，但不是本次用户治理决策。

如果用户希望连 event/config/JSONL 的每个字段名也逐项审，agent 应在细部方向确认后另出一份机器可读 schema diff，而不是把本文继续膨胀成实现规格书。

## 2. 第一批：核心身份语义

### D1. roster 内身份是否免 baseline 比对？

**确认状态**：用户已于 2026-12-22 选择 A（不免 baseline）。

**要确认什么**：如果作者已经在项目 roster（允许身份名单）里，但与上次本机推送作者不一致，是否仍要提示并人为确认。

**选项**：

- **A. 不免 baseline，推荐**：只要在本次作者集合与 baseline 不一致，就提示确认；roster 只回答“身份是否合法”。
- B. roster 内身份免 baseline：只有名单外作者才提示；这是 PR #2 的错误语义。
- C. 做成项目可配置豁免：等项目自行选择；但上游规范目前没有明确允许。

**边界例子**：

| 场景 | 推荐 A 的行为 | 如果选 B/C 豁免 |
|---|---|---|
| 上次本机推的是 `laptop <laptop@example.com>`，这次变成 `desktop <desktop@example.com>`，两者都在 roster | 提示“作者与上次不同”，用户确认是否误配 | 直接静默通过，笔记本误配台式机时发现不了 |
| cherry-pick 队友 `alice <alice@example.com>` 的提交，Alice 在 roster | 仍会提示确认 | 不提示，噪声少但漂移防线变弱 |
| 用户确认确实换设备后再次推送 | 第一次提示；确认后 baseline 自愈，后续同身份不再提示 | 第一次也不提示 |

**推荐原因**：上游 profile 明确要求“即使在合法集合内，与 baseline 不一致也必须提示并人为确认”。baseline 的意义就是防止 git config 被改后新身份自动合法化；如果 roster 内身份豁免，笔记本/台式机误配这种核心场景会被漏掉。

**代价/残余风险**：多设备、多协作者项目会更频繁看到确认提示。若确认疲劳严重，应向上游反馈修订规范，而不是在实现里静默豁免。

---

### D4. baseline 具体取“哪批作者”？

**确认状态**：用户曾于 2026-12-22 选择 A（最近有效 push tip 作者集合）；该结论随后被 V2-B1a 取代。当前实施口径是 reflog 辅助过滤的 local-author baseline，详见 [v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md)。本节以下内容保留为历史决策过程，不再作为实施语义。

**要确认什么**：last-push baseline 是取上次 push 更新的分支 tip 作者集合，还是取上次 push 引入的所有提交作者集合。

**选项**：

- **A. 最近有效 push 的 tip 作者集合，推荐**：取最近一次有效 push 更新的 remote-tracking branch tip 作者；多 ref 时形成作者集合；删除/无效 tip 向更早有效 push 回退。
- B. 上次 push 引入的所有作者：更贴近上游字面，但实现和解释更复杂，也可能更宽松。
- C. 等上游澄清后再定：最稳，但会阻塞实现。

**边界例子**：

| 场景 | 推荐 A 的行为 | 影响 |
|---|---|---|
| 上次 push 是一个 merge，tip 作者为 `maintainer`，被合并提交作者是 `alice` | baseline 只含 `maintainer`；下次推 Alice 会提示 | 可能多提示，但方向偏保守 |
| 一次 push 同时更新 `main`（tip 作者 Alice）和 `release`（tip 作者 Bob） | baseline 是 `{Alice, Bob}`；下次 Charlie 提示 | 多 ref 行为确定 |
| 上次只推 tag 或删除分支 | 不把它当有效 baseline，继续找更早有效分支 push | 避免 baseline 被空操作污染 |
| reflog 里没有 push transaction id，只能按时间戳分组 | 同一秒内多次 push 可能被合并成一组 | 残余误差必须写入覆盖边界 |
| 首次 push、新 clone 或 reflog 已过期 | 没有 baseline；若没有其他命中，只能提示“无基线”并放行 | 这时无法发现笔记本误配台式机身份，是必须公开的能力边界 |

**推荐原因**：A 更窄、更保守，宁可多提示也不轻易放行；实现也更容易做到确定性。上游尚未澄清“引入作者集合”的精确定义，先用 tip 作者集合可以避免在语义不明时放宽。

**代价/残余风险**：merge/cherry-pick 场景可能比上游真实意图多提示。如果上游后来明确应采用“全部引入作者”，需要调整实现和测试。

---

### D8. roster 的推荐权威位置在哪里？

**确认状态**：用户已于 2026-12-22 选择 A（JSONL 优先，`AGENTS.md` 仅 legacy/迁移兼容）。

**要确认什么**：contract v2 配置模式下，roster 应该推荐放在机器可读 JSONL 文件，还是继续把 `AGENTS.md` 作为一等长期位置。

**选项**：

- **A. JSONL 优先，`AGENTS.md` 只作 legacy/迁移兼容，推荐**。
- B. JSONL 与 `AGENTS.md` 都作为长期一等格式。
- C. 完全禁止 `AGENTS.md` roster，包括 legacy 迁移。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 新增加一台笔记本，需要加入 `laptop <laptop@example.com>` | 修改 `governance/identity-roster.jsonl` 这类实例数据文件 | 不让稳定规则入口 `AGENTS.md` 因设备变化频繁 churn |
| 老项目还没有迁移，仍读 `AGENTS.md` 的 `允许身份：` | 可以显式声明 `agents-md-legacy-lines` 临时兼容 | 给存量用户迁移路径 |
| 配置已指向 JSONL，但 `AGENTS.md` 还残留一行 `允许身份：` | 结构硬报错 | 防止两个地方同时说了算 |
| 项目偏要长期把 roster 写进 `AGENTS.md` | 不推荐；若选择迁移格式也必须显式声明唯一路径 | 上游不禁止 roster 行，但本实现不把它包装成推荐终态 |

**推荐原因**：roster 是会变化的项目实例数据；`AGENTS.md` 更适合稳定规则和入口。JSONL 更容易机器解析、diff、审计和记录 mutation_policy。A 同时保留迁移兼容，避免老用户断裂。

**代价/残余风险**：项目需要一次迁移和配置；`agents-md-legacy-lines` 仍会让某些项目暂时保留 AGENTS roster，必须靠显式声明防止多权威。

---

### D9. 是否增加 device-local push policy（本机自述身份层）？

**确认状态**：用户已于 2026-12-22 选择 A（不增加该核心层）。

**要确认什么**：是否额外增加一份本机配置，例如 `.git/info/expected-identity`，声明“这台设备应该用谁”，再拿它和 git config/push 作者比较。

**选项**：

- **A. 不增加该核心层，推荐**：核心只依赖当前 git config、项目 roster、last-push baseline。
- B. 增加可选 expected-identity 文件，作为额外提醒。
- C. 试图在本地实现严格设备绑定。

**边界例子**：

| 场景 | 推荐 A 的行为 | B/C 的问题 |
|---|---|---|
| 笔记本上次推笔记本身份，这次 config 被误改为台式机身份 | baseline 不一致，提示确认 | 不需要额外层也能发现 |
| 新 clone 首次 push，没有 baseline；config 已误配 | 无法可靠发现，只能声明覆盖边界 | expected 文件也许能提醒，但它同样是本机可编辑配置，不能证明物理设备 |
| 用户故意改 git config | 本地工具无法防 | expected 文件也能被改；严格防护需签名/服务端 |
| 真要强制“只有这台设备能推这个身份” | 明确超出本工具核心能力 | 应由 commit signing、server-side pre-receive/CI 或平台权限机制解决 |

**推荐原因**：device-local 层如果也是本机自述，就无法证明“物理设备应该是谁”，还会制造虚假的安全感和第二权威。roster + baseline 已覆盖大多数有连续历史证据的意外漂移；不能覆盖的部分应诚实写入边界。

**代价/残余风险**：首次 push、新 clone、reflog 失效或误推已被确认后，笔记本/台式机误配可能无法可靠识别。

## 3. 第二批：配置与结构规则

### D5. 配置文件形态与严格程度怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（根级 JSON 配置 + 严格 schema + legacy fallback）。

**要确认什么**：是否采用仓库根级 `author-drift-guard.json` 作为机器指针与执法配置，并对 schema 错误 fail-closed。

**选项**：

- **A. 根级 JSON 配置 + 严格 schema + 无配置时 legacy fallback，推荐**。
- B. 把机器配置嵌入 decision_log 或 `AGENTS.md`。
- C. 不要配置文件，靠自动探测。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 用户把字段名误写成 `roster_path` | 因未知字段硬报错 | 避免静默当成“没有 roster”而放行错误身份 |
| 老仓库没有 `author-drift-guard.json` | 进入 bounded legacy 模式 | 兼容 v1，但不声称完整 conformance |
| 配置存在但没声明 roster，而 `AGENTS.md` 里有 `允许身份：` | 结构硬报错 | 强制用户明确 roster 权威位置 |
| `equivalent` 身份机制但没有 `decision_ref` | 配置结构错误 | 等价机制必须有显式决策依据 |
| decision_log 写的是 `ask_each_time`，配置文件却写成 `require_unify` | hook 机械上会按配置文件执行；这不一致必须由项目治理修正 | `decision_ref` 只能提供追溯线索，不能自动证明自然语言决策与机器配置一致 |

**推荐原因**：机器检查需要一个明确、稳定、可版本化的入口。严格 schema 能把拼写错误和半迁移状态变成显式失败，而不是静默放宽。配置文件是 hook 的机器接口；decision_log 记录人为什么作出该配置。二者分工清楚时，不把 decision_log 当作 hook 可直接执行的第二机器权威。

**代价/残余风险**：新项目有一次性配置成本；schema 演进需要版本管理。更重要的是，配置文件与自然语言决策仍可能失步；本项目无法完全机器证明两者一致，只能要求 `decision_ref`、审查和测试降低风险。

---

### D10. `identity-roster-jsonl-v1` 要多严格？

**确认状态**：用户已于 2026-12-22 选择 A（严格闭集 schema）。

**要确认什么**：roster JSONL 是否采用闭集 schema，并对空行、重复字段、未知字段、坏 email 等 fail-closed。

**选项**：

- **A. 严格闭集 schema，推荐**；同时明确“文件最后一个正常换行只是结束符，不算空行；连续空行或 whitespace-only 行才是空行”。
- B. 宽松 JSONL：未知字段、空行、重复 key 尽量忽略。
- C. 不用 JSONL，自定义更简单文本格式。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 文件最后一行正常以单个换行结束 | 合法 | 符合常规文本文件习惯；这点需要补写清楚 |
| 两行数据之间有空行，或文件末尾有两个连续换行 | 硬报错 | 避免解析器对“是否忽略空行”产生分歧 |
| 一行里 `"email"` JSON 字段重复出现两次 | 硬报错 | 普通 JSON parser 可能 silently last-wins |
| 数据行多了 `note` 字段 | 硬报错，直到 schema 升级 | 防止不同项目对字段含义漂移 |
| 文件带 UTF-8 BOM | 接受 | Windows PowerShell 5.1 常写 BOM |
| `_meta.mutation_policy` 是自然语言句子而非枚举 | 接受，只要非空字符串 | hook 只要求显式声明；是否真的授权修改仍由项目治理判断 |

**推荐原因**：roster 是安全敏感输入。严格闭集 schema 可以避免“看起来支持、实际解析不同”的漂移，也让 conformance 测试可复现。

**代价/残余风险**：用户手写 JSONL 时更容易遇到硬错误；schema 增加字段必须升级版本。

---

### D11. legacy policy 扩展是否保留？

**确认状态**：用户已于 2026-12-22 选择 A（保留 legacy policy，但不跳过 baseline/结构检查）；随后 V2-P1 进一步明确：只有 `ask_each_time` 是 conforming policy，`allow_any` / `require_unify` 是 legacy/non-conforming migration modes。

**要确认什么**：配置模式是否保留 `allow_any` / `require_unify` / `ask_each_time` 三枚举，以及如何约束前两个 legacy 扩展。

**选项**：

- **A. 保留三枚举，但 `allow_any` 和 `require_unify` 都不能跳过 baseline/结构检查，推荐**。
- B. 只保留 upstream 默认的“暂停 + 人为确认”语义，去掉 legacy policy。
- C. 继承 PR #2 行为：`allow_any` 直接提前退出。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| `allow_any` 项目出现未知 bot 作者 | 名单门通过，但若与 baseline 不一致仍提示 | wildcard 只豁免名单门，不免除漂移检测 |
| `require_unify` 项目出现 config ∪ roster 之外作者 | 政策硬阻断，不提供 yes 放行 | 保留 legacy 严格模式，但它不是设备绑定 |
| `require_unify` 项目出现 roster 内但不同于 baseline 的作者 | 仍提示人为确认 | roster 内身份不自动等同上次身份 |
| `allow_any` 下约束区有违规 email token | 仍结构硬报错 | 宽松政策不能绕过结构卫生 |

**推荐原因**：存量用户已有三枚举；直接删除会造成迁移断裂。A 保留兼容，但把扩展边界写清楚，并提交上游评审其 conformance 合法性。

**代价/残余风险**：上游可能认定 `require_unify` 的硬阻断偏离“暂停 + 人为确认”；届时可能需要降级为提示或移出 conforming mode。

---

### D12. identity mechanism 检查矩阵怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（按机制矩阵检查）。

**要确认什么**：`identity_mechanism` 为 `repo-local-config` / `per-commit-c` / `equivalent` 时，机器分别检查到什么程度。

**选项**：

- **A. 按 CR 草案矩阵，推荐**：`repo-local-config` 检查 repo-local `user.name/user.email`；`transition_state=true` 只临时放行并提示；`per-commit-c` / `equivalent` 跳过 repo-local 硬检查但要求治理证据。
- B. 无论什么机制都强制 repo-local config。
- C. 从不硬检查 repo-local config，只依赖人自觉。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 项目声明 `repo-local-config`，但只有 global `user.email` | 结构硬报错 | global-only 不等于项目显式选择 repo-local 机制 |
| 项目正在迁移，`transition_state=true` | 放行但每次 push 提示 | 允许受控过渡，不永久放宽 |
| `transition_state=true` 但 `migration` 缺 `deadline`/`notes` | 配置结构错误 | 防止“临时迁移”没有结束条件 |
| 项目声明 `per-commit-c` | hook 不验证每个 commit 当时是否真的用了 `-c` | 这无法事后机器证明，只能靠 decision_log/human review |
| 项目声明 `equivalent` 但没有决策引用 | 配置结构错误 | 防止“等价机制”变成空口豁免 |

**推荐原因**：A 符合上游“repo-local config 是一等默认”的方向，同时承认 per-commit-c 和等价机制只能靠治理证据而非 hook 完全机器证明。

**代价/残余风险**：初次配置更麻烦；`per-commit-c`/`equivalent` 的 conformance 仍依赖项目侧证据质量。

---

### D13. 约束区和 legacy 块扫描范围怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（约束区 + legacy 块保守扫描）；随后 V2-C1 进一步明确：扫描所有 tracked worktree 文件中的 CONSTRAINTS 标记块，legacy 无标记身份块只按 AGENTS* 兼容扫描。

**要确认什么**：哪些文档区域要做 email/token 结构卫生检查，`允许身份：` roster 行如何例外。

**选项**：

- **A. 扫描所有 CONSTRAINTS 区块 + legacy 身份约定块，并处理 `AGENTS.override.md`，推荐**。
- B. 只扫描带 `CONSTRAINTS` 标记的块，完全忽略 legacy 无标记块。
- C. 扫描整个 `AGENTS.md` 全文。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 约束区写“本地提交使用 `device-a <device-a@example.com>`”，即使它就是当前 config | 结构硬报错 | acting identity 正确值不得写死在约束区 |
| 约束区写 `允许身份：alice <alice@example.com>` | 作为合法 roster 行例外 | roster 行是上游明确允许的项目实例数据 |
| 约束区写 `git@github.com:org/repo` | 也会被 email 形检测命中 | 虽然它是 SSH URL 不是邮箱，但 conservatively fail-closed；应移出约束区 |
| `AGENTS.md` 和 `AGENTS.override.md` 都有 roster 行 | 多权威硬报错 | 防止两处名单漂移 |
| 普通文档正文、非约束区示例邮箱 | 不扫描 | 避免把教学示例误判为治理约束 |

**推荐原因**：A 比 spec 的标记块略宽，是为了兼容现有 legacy 项目；同时又不扫描全文，降低误报。它把“身份取值零硬编码”变成机器可检查结构错误。

**代价/残余风险**：某些合法 email/URL 必须从约束区移走；legacy 块识别规则需要严格测试 CRLF、override 和段落边界。

---

### D17. 身份匹配规则要多严格？

**确认状态**：用户已于 2026-12-22 选择 A（精确匹配 + legacy email-only 兼容）。

**要确认什么**：roster 与 git author 的匹配是否精确、是否大小写折叠，以及 legacy 的“只写邮箱”行应如何解释。

**选项**：

- **A. 精确匹配优先，但保留 legacy email-only 兼容语义，推荐**：JSONL 按 `name <email>` 精确匹配；legacy `允许身份：name <email>` 整串精确匹配；legacy `允许身份：email` 只按 email 匹配任意 name；不大小写折叠、不折叠内部空白。
- B. 禁止 email-only 匹配，所有 roster 必须完整 `name <email>`。
- C. 宽松匹配：忽略大小写、折叠空白或规范化 email。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| legacy 行是 `允许身份：alice@example.com`，提交作者是 `Mallory <alice@example.com>` | 仍会匹配，因为 legacy email-only 语义就是“任意 name + 此 email” | 用户必须知道这不是完整身份绑定；迁移到 JSONL 后可消除 |
| JSONL 条目是 `Alice <alice@example.com>`，提交作者是 `alice <alice@example.com>` | 不匹配 | 不做隐藏的大小写折叠，避免不同身份被静默合并 |
| 作者名内部有两个空格，roster 中只有一个空格 | 不匹配 | 防止“看起来像同一个人”的字符串被机器误判为相同 |
| 当前 config 只有 email、没有 name | 不把残缺 config 拼进合法集合 | 避免生成 `" <>"` 之类的错误匹配 |

**推荐原因**：身份匹配是安全敏感判断，必须确定、可测试。A 对 JSONL 采用严格完整身份，同时不突然破坏 legacy email-only 用户；风险通过迁移指引和文档公开。

**代价/残余风险**：大小写或空格差异会带来额外提示；legacy email-only 仍然偏宽，长期应迁移到 JSONL 的 `name + email` 精确条目。

---

### D18. legacy fallback 应该永久静默保留，还是带迁移提示？

**确认状态**：用户已于 2026-12-22 选择 A（legacy fallback 保留但提示迁移）。

**要确认什么**：没有 `author-drift-guard.json` 的老项目，新实现是否继续兼容；如果兼容，是否提醒用户迁移到配置模式。

**选项**：

- **A. 永久保留 bounded legacy fallback，并输出非阻断迁移提示，推荐**。
- B. 永久保留但完全静默。
- C. 设置硬截止日期，之后无配置即 fail-closed。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 老 v1 项目升级 hook 后还没有配置文件 | 继续按 legacy 模式运行，不被突然阻断 | 避免升级造成工作中断 |
| 项目长期不迁移 | 每次 push 看到简短迁移提示 | 用户不会误以为已进入完整配置模式 |
| 无 tty 自动化环境 | 迁移提示不能变成阻断；没有确认能力时仍按规则失败 | 提示不能与人为确认混为一谈 |
| 项目明确只想用 legacy | 可以继续用，但 coverage 必须声明不是完整 contract v2 配置模式 | 兼容与 conformance 声明分开 |

**推荐原因**：A 避免老用户断裂，同时防止 legacy fallback 被误当成新规范终态。迁移提示是非阻断的，不改变执法语义。

**代价/残余风险**：长期 legacy 用户会觉得提示噪声烦；是否提供显式静默开关需要另行设计，不能默认提供隐蔽绕过面。

## 4. 第三批：执行与证据边界

### D14. 扫描范围与降级规则怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（不确定时确认或 fail-closed）。

**要确认什么**：当 push 形态不标准、remote-tracking view 陈旧、push by URL/path 或对象异常时，hook 应如何降级。

**选项**：

- **A. 保守降级，推荐**：deletion-only 退出；URL/path 无法映射 remote 时按无 baseline + 全量扫描 + 一次确认；stale view 多扫时确认；对象异常 fail-closed。
- B. 无论何时都先做完整结构检查，包括 deletion-only。
- C. 不确定时尽量放行，减少打扰。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 只删除远端分支，且本地配置文件损坏 | 直接退出，不做结构检查 | 本次没有推送新作者；否则会阻碍清理操作 |
| `git push <仓库URL> main` 无法映射 remote | 无 baseline + 全量扫描 + 一次人为确认 | 不知道上次状态时必须安全降级 |
| 本地很久没 fetch，远端已有提交看起来仍像新提交 | 可能提示确认 | 多提示比漏报安全 |
| 推一个指向 blob/tree 的 tag，或对象损坏无法判断 | fail-closed | 不能把无法扫描误认为“没有新 commit” |
| 一次 push 多个 ref/tag | 合并计算 distinct commits，行为确定 | 防止同一 commit 重复计数或漏算 |

**推荐原因**：guard 的核心价值是在不确定时不静默放行。A 把“可能误报”转成人工确认，把“无法判断”转成 fail-closed。

**代价/残余风险**：stale view、URL/path push 会有额外确认；deletion-only 跳过结构检查意味着它不能作为通用治理检查器。

---

### D15. 配置/roster 以当前 worktree 还是待推 tip blob 为权威？

**确认状态**：用户已于 2026-12-22 选择 A（当前 worktree 快照）。

**要确认什么**：hook 判断时读取当前工作区里的 `author-drift-guard.json` / roster，还是逐个读取待推 commit tip 中保存的版本。

**选项**：

- **A. 当前 worktree 快照，推荐初版采用**。
- B. 每个待推 ref 的 tip blob。
- C. 只接受已提交版本，但多 ref 冲突时 fail-closed。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 用户刚改了 roster 但还没 commit，就 push 其他提交 | 新 roster 立即参与判定 | 与 legacy 行为一致，但也意味着未提交修改会影响结果 |
| 推送一个旧分支，其 tip 里的 roster 很旧 | 不使用旧 tip 里的 roster | 避免历史分支里的旧配置反过来影响当前治理 |
| 一次 push 两个分支，两个 tip 中配置不同 | 不存在多份 blob 冲突 | 行为确定 |
| 用户以为“push 里包含 roster 修改才会生效” | 实际不是；当前 worktree 已生效 | 必须写入 coverage boundary |

**推荐原因**：A 简单、确定、与 legacy 行为一致。B/C 更“版本正确”，但多 ref push 会出现不同 tip 配置冲突，而且实现复杂得多。

**代价/残余风险**：未提交配置/roster 修改会影响本次判定；hook 不验证这些修改是否包含在待推 commit 中。这是必须公开的治理边界。

---

### D16. confirmation event 的隐私和字段闭集怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（事件严格去身份化）；随后 V2-R1 进一步明确：reason 采用机器脱敏 + 入库前用户预览确认，agent-mediated BEGIN/END 块也只是待审查 preview。V2-R2 确认 refs/tips 范围元数据口径维持原裁决；V2-R3 补充 `baseline_ambiguous` 为 merge/release 前授权的 v1 必填 boolean。

**要确认什么**：结构化确认事件记录多少细节，特别是阻断路径是否记录 commit tips，reason 如何防回泄。

**选项**：

- **A. 严格闭集 schema + 入库事件不含身份细节 + 阻断路径默认省略 tips，推荐**。
- B. 为审计完整性，所有路径都记录 tips。
- C. 不输出结构化事件，只保留终端提示。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| 用户选“放行并留痕”，提交随后真的推送 | 可记录 tips | 这些提交本来就会进入远端历史 |
| 用户选“本次不推”或“改写后重推” | 默认不记录 tips，只记录 refs 和 new_commit_count | SHA 可能仍能在本地/私有上下文中指向被拒身份细节 |
| reason 写成“误用了 alice@example.com” | 脱敏或要求重写后才能入事件 | 防止已抹除身份回泄 |
| remote 是含 token 的 HTTPS URL | 事件只记录逻辑名，不记录 URL | 防凭据/私有路径泄露 |
| 无 tty 自动化环境 | 阻断，不静默放行 | 没有真实人为确认就不能算作确认 |

**推荐原因**：contract v2 的核心之一是防回泄。事件一旦写入 decision_log 就可能入库并长期传播，所以应默认少记，而不是依赖用户事后删除。

**代价/残余风险**：阻断路径审计精度较低；协议侧可能认为“提交范围”信息不足，需要评审是否接受 tips 省略。

---

### D6. 版本与 conformance 证据策略怎么定？

**确认状态**：用户已于 2026-12-22 选择 A（0.x + 版本单一来源）。

**要确认什么**：机制版本如何维护，什么时候可以宣称 conforming。

**选项**：

- **A. SemVer + `mechanism.json` 单一版本来源 + 完整证据前只用 `0.x` / pre-conformance，推荐**。
- B. 实现完成就直接标 `1.0.0` conforming。
- C. 暂时不引入版本，等全部完成后再补。

**边界例子**：

| 场景 | 推荐 A 的行为 | 为什么重要 |
|---|---|---|
| hook 是旧快照，核心文件是新版本 | `--version`、事件版本、descriptor 一致性测试能发现 | 防止部署漂移被误认为新机制 |
| event schema 做了不兼容修改 | 需要显式版本/变更控制 | 下游 decision_log 解析不会被静默破坏 |
| conformance matrix 尚未全部通过 | 只能称 candidate/pre-conformance | 避免半成品被宣传成正式合规 |
| 上游审核要求补证据 | 报告能按版本定位当时行为 | 审计可复现 |

**推荐原因**：治理工具自己必须先做到可审计。版本单一来源和 0.x 标记能避免过度宣称，也让后续 breaking change 有明确边界。

**代价/残余风险**：需要维护版本号和一致性测试；短期内不能对外宣称 stable conforming release。

## 5. 决策汇总与建议确认顺序

| 批次 | ID | 推荐 | 一句话理由 |
|---|---|---|---|
| 第一批 | D1 | A：roster 不免 baseline | 否则笔记本/台式机误配会漏掉 |
| 第一批 | D4 | A：最近有效 push tip 作者集合（后被 V2-B1a 取代） | 历史记录；当前实施为 reflog-assisted local-author baseline |
| 第一批 | D8 | A：JSONL 优先，AGENTS 仅迁移兼容 | roster 是易变实例数据，不应塞进稳定入口 |
| 第一批 | D9 | A：不增加本机自述身份层 | 它不能证明物理设备，只会制造虚假安全感 |
| 第二批 | D5 | A：严格根级 JSON 配置 + legacy fallback | 防止拼写错误和多权威静默放宽 |
| 第二批 | D10 | A：严格 JSONL 闭集 schema | 安全敏感输入必须可机器复现 |
| 第二批 | D11 | A：保留 legacy policy 但不跳过 baseline/结构 | 兼容存量且不继承 PR #2 绕过 |
| 第二批 | D12 | A：按机制矩阵检查 | repo-local 默认可机器查，其他机制靠治理证据 |
| 第二批 | D13 | A：约束区 + legacy 块保守扫描 | 机器落实身份取值零硬编码 |
| 第二批 | D17 | A：精确匹配 + legacy email-only 兼容 | 安全判断确定，且不突然破坏存量 |
| 第二批 | D18 | A：legacy fallback 保留但提示迁移 | 兼容老项目，同时不冒充新模式 |
| 第三批 | D14 | A：不确定时确认或 fail-closed | 宁多提示，不静默漏报 |
| 第三批 | D15 | A：当前 worktree 快照 | 初版简单确定，边界公开 |
| 第三批 | D16 | A：事件严格去身份化 | 防回泄优先于审计细节 |
| 第三批 | D6 | A：0.x + 版本单一来源 | 不提前宣称 conformance |

全部 15 项均已按推荐项 A 确认；但 D4 已被 V2-B1a 取代，D11/D13 已由 V2-P1/V2-C1 细化，D16 已由 V2-R1/R2/R3 细化。后续实现和复审应把本文作为历史边界例子对照表，并以最新决策链为实施依据；若未来协同或实现评审要求偏离最新口径，需要先给出最小设计 diff 并重新确认。

## 6. 确认后的文档处理

15 项细部决策均已确认，agent 应：

1. 把每项选择写回 CR-0001 §12 决策状态和决策记录；
2. 后续若上游协同、consumer 集成或实现评审要求偏离最新决策链，先给出最小设计 diff，再要求二次确认；
3. 只有在用户另行明确授权后，才请求进入接口冻结 slice 或实现 slice；
4. 仍不自动 push、merge、评论 issue 或修改其他仓库。
