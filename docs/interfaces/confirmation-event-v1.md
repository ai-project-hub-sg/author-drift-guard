# confirmation event v1 接口

| 字段 | 值 |
|---|---|
| 状态 | interface freeze 已确认 / 随用户最终复审进入 self-assessed conforming 证据链 |
| schema 名 | `author-drift-guard.confirmation-event` |
| 版本 | 1 |
| 机器 schema | [../../schemas/confirmation-event-v1.schema.json](../../schemas/confirmation-event-v1.schema.json) |
| 示例 | [examples/confirmation-event.json](examples/confirmation-event.json) |
| 效力 | 冻结确认事件输出接口；接口修订需走变更控制，完整 installer 重设计仍归 CR-0002 |

## 0. 一分钟速览

confirmation event（确认事件）是用户人工处置身份漂移后，hook 或核心 `confirm` 命令输出给 decision_log 的结构化记录。它只记录计数、push 范围元数据、机制版本、baseline 状态、处置和用户理由，**绝不记录被拒绝或被抹除的作者姓名/邮箱**。

人类终端面板可以显示具体身份细节，帮助用户判断；interactive-tty 路径把面板写入 tty 而不是当作可复制事件输出。事件块必须去身份化。hook 只输出事件，不擅自写入目标项目的 decision_log；agent 只有在用户明确选择处置和理由后，才能用核心 `confirm` 命令生成 `agent-mediated` 事件。该命令输出只是待审查 preview，必须确认 sanitized reason 和整份事件不含身份细节后，才能落入 decision_log。

## 1. 权威来源与解释顺序

1. 本文定义隐私规则、字段语义、省略规则和落库配方。
2. 机器 schema 定义闭集字段、类型、枚举和 tips 条件约束。
3. schema 无法证明自由文本 `reason` 已脱敏；该规则以本文和实现测试为准。
4. 两者冲突时必须作为接口 bug 修正，不得由实现自选解释。

## 2. 输出形态

- 事件块输出到 stderr。
- 使用固定 BEGIN/END 标记包裹一段纯 JSON，便于 agent/用户复制。
- JSON 必须是单个对象，不接受额外字段。
- `mechanism.version` 必须与 `mechanism.json` 和 CLI `--version` 一致。

推荐标记形态：

```text
-----BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----
{ ...JSON... }
-----END AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----
```

BEGIN/END 行本身不属于 JSON。解析器应只取两行之间的内容。

## 3. 顶层字段

| 字段 | 类型/闭集 | 语义 |
|---|---|---|
| `schema` | 常量 `author-drift-guard.confirmation-event` | 事件格式名 |
| `version` | 数字 `1` | 事件版本 |
| `mechanism` | 对象 | 机制 id 与版本 |
| `occurred_at` | RFC 3339 UTC 秒级时间，必须以 `Z` 结尾 | 确认发生时间 |
| `remote` | 对象 | 目标 remote 逻辑名；没有逻辑名时为空对象 |
| `refs` | 非空字符串数组 | 本次 push 涉及的 ref 名 |
| `commit_scope` | 对象 | distinct commit 数量与可记录 tips |
| `finding_counts` | 对象 | 去重作者身份数量计数 |
| `baseline_available` | boolean | 是否找到有效 last-push baseline |
| `baseline_ambiguous` | boolean | 是否存在 baseline 证据但无法可靠重建为 local-author baseline |
| `disposition` | 中文四枚举 | 用户选择的处置 |
| `reason` | 非空字符串 | 用户给出的脱敏理由 |
| `reason_sanitized` | boolean | reason 是否经过脱敏替换 |
| `confirmation_source` | `interactive-tty` / `agent-mediated` / `test-env` | 确认来源 |

## 4. 嵌套对象

### 4.1 `mechanism`

只允许 `id` / `version` 两键且均必填。`id` 固定为 `author-drift-guard`；`version` 使用 SemVer。完整 conformance 证据前必须保持 `0.x` 或 pre-conformance 版本。

### 4.2 `remote`

只允许可选键 `name`。remote URL/path 可能含凭据、主机名或私有路径，事件不得记录。push by URL/path 且无法映射 configured remote 时输出空对象 `{}`。

### 4.3 `commit_scope`

只允许三键：

| 字段 | 类型 | 规则 |
|---|---|---|
| `new_commit_count` | 非负整数 | 多 ref 并集去重后的 distinct commits；stale/unsupported view 或 push-by-URL 降级为全量扫描时，它表示保守扫描集大小，不再保证等于实际新引入数 |
| `tips_included` | boolean | 本事件是否包含 tips |
| `tips` | object id 数组 | 只允许在 `tips_included=true` 时出现 |

`放行并留痕` 路径可记录 tips，因为这些提交将被推送。`加入 roster 后放行`、`统一改写后重推`、`本次不推` 三个阻断/延迟路径必须省略 tips，只用 refs 与 `new_commit_count` 表达范围。这样设计是为了降低 SHA 成为间接身份指针的风险；该取舍需要在 conformance 报告中显式声明。

object id 支持 40 位 SHA-1 或 64 位 sha256 小写十六进制。

### 4.4 `finding_counts`

只允许两键且均必填：

| 字段 | 语义 |
|---|---|
| `outside_roster` | 名单门命中的去重作者身份数量 |
| `baseline_mismatch` | baseline 门命中的去重作者身份数量 |

两者统计的是身份数量，不是提交数。同一作者可以同时计入两者。

### 4.5 baseline 状态字段

`baseline_available=true` 表示本次评估找到了可使用的 last-push local-author baseline。`baseline_ambiguous=true` 表示存在 reflog/remote-tracking 证据，但因不可解析、writer 冲突、writer 缺失或 writer 无法匹配新引入作者等原因，无法可靠重建 baseline；此时 `baseline_available` 必须为 `false`。首次 push、无 push reflog、tag-only/删除未形成有效 push 组等“没有证据”的情形是 `baseline_available=false` 且 `baseline_ambiguous=false`，不能与“证据存在但不确定”混淆。

## 5. 处置闭集

`disposition` 精确闭集：

1. `放行并留痕`
2. `加入 roster 后放行`
3. `统一改写后重推`
4. `本次不推`

不得使用英文别名、编号、额外自定义值或空值。

## 6. 隐私与防回泄规则

1. 事件无条件不包含被拒/抹除身份的 name、email、完整 `name <email>` 或其他可还原身份的字符串。
2. `reason` 是自由文本。输出前必须检测并脱敏本次扫描作者的 name/email 以及明显 path/URL token；发生替换时 `reason_sanitized=true`。
3. interactive-tty 路径必须在事件输出前展示最终 sanitized reason，并要求用户显式确认；用户拒绝则重新填写。agent-mediated 事件块在写入 decision_log 前也必须经过用户/agent 审查。无法安全判断或用户不认可 preview 时，必须改写；不得带着疑问入库。
4. ref 名本身可能含人名或私有信息。事件仍按 schema 记录 refs，因为需要表达 push 范围；文档和人类面板必须提示用户不要额外复制 ref 之外的上下文。
5. 不记录 remote URL、local path、仓库名、commit subject、commit body、author date 或 committer 信息。
6. clean pass、结构硬错误、`require_unify` 政策硬阻断不输出 confirmation event。只有人为确认路径输出事件。

## 7. 落库配方

本工具只输出可复制内容；是否写入目标项目文件由用户/agent 按目标项目授权与 mutation_policy 执行。配置模式下，hook/核心 `confirm` 会在 stderr 提示 `decision_log.path` 与 `decision_log.section` 作为落库配方；该提示只面向人或 agent，不写入事件 JSON。

表格型 decision_log 建议映射：

| decision_log 列 | 来源 |
|---|---|
| 日期 | `occurred_at` 的日期部分 |
| 变化 | `漂移确认：<disposition>` |
| 原因/证据 | refs、`new_commit_count`、`finding_counts`、`baseline_available` / `baseline_ambiguous` 摘要 |
| 理由 | `reason` |

章节型 decision_log：原样粘贴 BEGIN/END 事件块。

## 8. 示例

[examples/confirmation-event.json](examples/confirmation-event.json) 是 `放行并留痕` 示例，因此包含合成 tip。阻断路径示例应改为：

```json
{
  "commit_scope": {
    "new_commit_count": 3,
    "tips_included": false
  }
}
```

## 9. 变更控制

v1 是闭集接口。新增字段、改变枚举、允许记录作者详情、改变 tips 省略规则或放宽 reason 脱敏要求，都必须通过 CR-0001 变更控制；实现不得提供“可选包含身份细节”的开关。`baseline_ambiguous` 是在 merge/release 前经用户明确裁决纳入同一 v1 候选接口的必填字段；接口发布后再新增或改变字段必须走新的接口 revision。
