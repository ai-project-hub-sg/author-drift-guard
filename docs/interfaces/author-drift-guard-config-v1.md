# `author-drift-guard.json` v1 配置接口

| 字段 | 值 |
|---|---|
| 状态 | interface freeze 已确认 / 随用户最终复审进入 self-assessed conforming 证据链 |
| 版本 | 1 |
| 机器 schema | [../../schemas/author-drift-guard-config-v1.schema.json](../../schemas/author-drift-guard-config-v1.schema.json) |
| 示例 | [examples/author-drift-guard.json](examples/author-drift-guard.json) |
| 效力 | 冻结 CR-0001 配置输入接口；接口修订需走变更控制，完整 installer 重设计仍归 CR-0002 |

## 0. 一分钟速览

`author-drift-guard.json` 是仓库根部的机器配置文件。它告诉 hook：项目选择哪种身份机制、roster（允许身份名单）在哪里、confirmation event 应落到哪个 decision_log 位置。

规则很严格：文件存在但 JSON 坏、字段未知、版本不对、路径不安全或语义组合非法时，hook 必须 fail-closed（出错时默认拦住，不静默放行）。没有该文件时才进入 legacy fallback（旧 `AGENTS.md` 约定块兼容模式）。

## 1. 权威来源与解释顺序

1. 本文定义语义规则和错误边界。
2. 机器 schema 定义闭合字段、类型、枚举和基本跨字段约束。
3. 两者冲突时不得自行选择其一；必须作为接口 bug 修正并走 CR-0001 变更控制。

配置文件本身只是机器指针和执法配置，不是项目治理决策的第二权威。项目仍应在自己的 decision_log / governance 文档中记录机制选举、roster 权威位置和确认记录格式。

## 2. 文件位置与编码

- 固定路径：仓库根目录 `author-drift-guard.json`。
- 编码：UTF-8；允许 UTF-8 BOM。
- JSON 解析必须检测重复字段；重复字段是硬错误。
- 根值必须是对象；未知字段、错误类型、空字符串必填字段、未知版本均为硬错误。

## 3. 顶层字段

| 字段 | 必填 | 类型/闭集 | 语义 |
|---|---|---|---|
| `version` | 是 | 数字 `1` | 配置接口版本 |
| `identity_mechanism` | 是 | `repo-local-config` / `per-commit-c` / `equivalent` | 项目声明的身份配置机制 |
| `decision_log` | 是 | 对象 | confirmation event 的目标 decision_log 指针 |
| `transition_state` | 否 | boolean，默认 `false` | repo-local 迁移过渡状态 |
| `policy` | 否 | `allow_any` / `require_unify` / `ask_each_time`，默认 `ask_each_time` | 名单门策略 |
| `roster` | 否 | 对象 | roster 权威位置与格式；缺省为空 roster |
| `decision_ref` | 否 | 非空字符串 | 项目机制选举/roster 权威决策记录引用 |

字段闭集以 schema 为准；实现不得接受额外字段“以便将来扩展”。

## 4. 路径规则

`roster.path` 与 `decision_log.path` 必须满足：

1. 相对仓库根目录；
2. 使用 `/` 作为分隔符，不使用反斜杠；
3. 不是 POSIX/Windows 绝对路径，不使用盘符或 UNC 形式；
4. 路径段非空，不为 `.` 或 `..`；
5. 不以 `/` 结尾；
6. 按 UTF-8 文本解释，不做大小写折叠或 Unicode 归一化。

实现解析后必须确认路径仍在仓库根内。`roster.path` 指向的文件必须存在；若路径或最终 realpath 因符号链接跳出仓库根，按配置结构错误处理。`decision_log.path` 在 v1 中只作为输出配方指针，不要求目标文件已存在，但其解析后的目标位置同样必须留在仓库根内；即使文件尚不存在，只要父路径符号链接或 realpath 会跳出仓库根，也按配置结构错误处理。

## 5. 对象字段

### 5.1 `roster`

只允许两键，且均必填：

| 字段 | 闭集/类型 | 语义 |
|---|---|---|
| `format` | `identity-roster-jsonl-v1` / `agents-md-legacy-lines` | roster 输入格式 |
| `path` | 非空相对路径 | roster 文件位置 |

`identity-roster-jsonl-v1` 是推荐新项目使用的机器格式。`agents-md-legacy-lines` 仅用于兼容既有仓库或受控迁移。

配置模式下 roster 只认该对象声明的位置与格式：

- 未声明 `roster` 时视为空 roster；此时 AGENTS* 约束区/legacy 约定块或其他 tracked CONSTRAINTS 标记块中的 `允许身份：` 行按未声明 roster/多权威结构错误处理；
- 声明 JSONL roster 后，任何在 CONSTRAINTS 标记块或 legacy 身份块中被识别出的 AGENTS roster 行都是多权威硬错误；
- 声明某一 legacy 文件后，只有该文件 legacy 身份块中的 roster 行有效，其他 AGENTS 文件中被识别出的 roster 行是多权威硬错误；普通正文中的示例性 `允许身份：` 文本不扫描、不纳入 roster。

legacy 身份块没有显式 END 标记；机器解析边界为下一个加粗约束策略标题、CONSTRAINTS 标记或 Markdown 块结束处。`修改约定请直接编辑本行` 是块内内容而不是结束边界。legacy fallback 中身份块内无法精确匹配三枚举的 `约定：` 行只产生显式 warning，不被静默当作有效 policy；其他策略块（如 AI 署名、远端传输）的 `约定：` 行不参与身份 policy 解析。

### 5.2 `decision_log`

只允许两键，且均必填：

| 字段 | 类型 | 语义 |
|---|---|---|
| `path` | 非空相对路径 | decision_log 文件 |
| `section` | 非空字符串 | 事件应落入的章节/表区域名称 |

本工具只输出 confirmation event 与落库配方，不擅自修改目标项目 decision_log。

## 6. 机制与策略语义

### 6.1 `identity_mechanism`

- `repo-local-config`：检查 `git config --local user.name` 与 `git config --local user.email`；任一缺失或为空时，在 `transition_state=false` 下硬报错。
- `per-commit-c`：跳过 repo-local 硬检查；本工具不逐 commit 验证 `-c` 是否真实使用，项目侧 decision_log/human review 负责证明机制选择。
- `equivalent`：跳过 repo-local 硬检查；此时 `decision_ref` 必填。implementation 层不能机器证明“等价机制”真的等价。

### 6.2 `transition_state`

- 默认 `false`。
- 只允许与 `repo-local-config` 组合。
- 为 `true` 时跳过 repo-local 硬错误，但每次 push 输出迁移提示。
- 与 `per-commit-c` 或 `equivalent` 组合是配置结构错误。

### 6.3 `policy`

- `ask_each_time`：命中名单门或 baseline 门时暂停并由人选择四条处置之一。**这是唯一 conforming policy。**
- `allow_any`：所有作者视为通过名单门，但 baseline 门和结构硬错误仍执行。它是 legacy/non-conforming migration mode，不得包装成 conforming 配置。
- `require_unify`：名单外作者政策硬阻断，不输出 confirmation event；结构检查和 baseline 门照常执行。roster 内作者仍属合法集合，若与 baseline 不一致仍需要确认。它是 legacy/non-conforming migration mode，不表示设备绑定。

## 7. legacy fallback

没有 `author-drift-guard.json` 时进入 legacy 模式：

- 只解析 AGENTS* 兼容路径的 legacy 约定块；根 `AGENTS.md` / `AGENTS.override.md` 保留历史兼容，nested tracked AGENTS 文件也扫描 roster/email hygiene。项目级 legacy policy 只由根 `AGENTS.md` / `AGENTS.override.md` 决定，nested 文件中的 policy 行不作为项目级权威；
- 不执行 repo-local 硬检查，不读取外部 JSONL roster；
- 仍执行 legacy 适用的约束区/legacy 块 email hygiene、roster 行语法、roster 单一性检查；
- 每次 push 输出简短、非阻断迁移提示；提示不得通过隐藏开关或环境变量关闭；
- legacy 模式不是完整 contract v2 配置模式，coverage 不得把它包装成完整 conformance。

## 7.1 约束区扫描范围

无论配置模式还是 legacy fallback，email hygiene 都会扫描所有 tracked worktree 文件中的 `CONSTRAINTS:BEGIN/END` 标记块。普通文档正文、untracked 普通文档和非 AGENTS 的无标记 legacy 块不扫描。标记行必须是独立指令行（可选 Markdown `>` 引用前缀）：裸 `CONSTRAINTS:BEGIN` / `CONSTRAINTS:END` 或完整 HTML 注释 `<!-- CONSTRAINTS:BEGIN -->` / `<!-- CONSTRAINTS:END -->`。行内提及、代码字符串中的转义示例不算标记；形似但无法完整解析的指令行 fail-closed。独立指令行即使出现在文档示例或 fenced code 中也会被当作标记，示例应避免写成独立指令行。标记文件不可读、非 UTF-8、二进制、是 symlink 或 realpath 跳出 worktree 时必须 fail-closed。

## 8. 示例

规范示例见 [examples/author-drift-guard.json](examples/author-drift-guard.json)。示例中的路径、邮箱和 section 均为合成值，不代表任何真实项目授权。

## 9. 变更控制

v1 是闭集接口。新增字段、改变枚举语义、放宽路径规则或改变 legacy fallback 都必须升版本或走 CR-0001 变更控制；实现不得 silent forward-compatible（看到未知字段仍继续）。
