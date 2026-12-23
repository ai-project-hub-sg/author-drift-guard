# `identity-roster-jsonl-v1` roster 接口

| 字段 | 值 |
|---|---|
| 状态 | interface freeze 已确认 / 随用户最终复审进入 self-assessed conforming 证据链 |
| 配置格式名 | `identity-roster-jsonl-v1` |
| 文件 `_meta` 映射 | `format: "identity-roster"`, `version: 1` |
| 机器 line schema | [../../schemas/identity-roster-jsonl-v1.schema.json](../../schemas/identity-roster-jsonl-v1.schema.json) |
| 示例 | [examples/identity-roster.jsonl](examples/identity-roster.jsonl) |
| 效力 | 冻结 roster 输入接口；接口修订需走变更控制，完整 installer 重设计仍归 CR-0002 |

## 0. 一分钟速览

这是推荐给新 contract v2 项目使用的机器可读 roster（允许身份名单）。每行一个 JSON 值：第一行声明格式和 mutation policy，后续每行一个作者身份。

它是严格格式：坏 JSON、空行、未知字段、重复字段、重复身份、坏 email、缺 `_meta` 都必须让 hook fail-closed（出错时默认拦住，不静默放行）。正常文件结尾的一个换行符不是空行；连续尾换行或 whitespace-only 行是硬错误。

## 1. 权威来源与解释顺序

1. 本文定义整文件顺序、行级语义、匹配和错误边界。
2. 机器 schema 定义首行 `_meta` 对象与数据行的闭合字段/类型。
3. JSON Schema 不能表达“第一行必须是 meta、后续行必须是 data”这类整文件顺序规则；这些规则以本文为准。
4. 本文与 schema 冲突时必须作为接口 bug 修正，不得由实现自选解释。

## 2. 文件级规则

1. 文件必须存在、可读、为 UTF-8；允许 UTF-8 BOM。
2. 每行必须是一个 JSON 值；行尾可以是 LF 或 CRLF。
3. 首行必须是对象，且顶层只允许一个键 `_meta`。
4. 第二行起必须都是数据对象；数据行不得含 `_meta`。
5. 不允许空行或 whitespace-only 行。文件末尾的单个 LF/CRLF 是正常行结束符；连续尾换行会产生额外空行，属于硬错误。
6. 任何 JSON 字段重复都是硬错误，包括 `_meta` 内部重复键和数据行重复键。
7. `name + email` 对不得重复；重复判定按精确字符串，不做大小写折叠、Unicode 归一化或内部空白折叠。

## 3. 首行 `_meta`

`_meta` 必须是对象，四键全部必填，不允许额外键：

| 字段 | 类型/值 | 语义 |
|---|---|---|
| `format` | 字符串 `identity-roster` | 文件格式族 |
| `version` | 数字 `1` | roster 格式版本 |
| `authority` | 非空字符串 | 指向项目治理权威位置或说明 |
| `mutation_policy` | 非空字符串 | 说明谁、按什么流程可以修改 roster |

`authority` 与 `mutation_policy` 是给项目治理审计和人阅读的显式声明。hook 只检查存在性、类型和非空，不判断自然语言内容是否足够，也不把它们解释成机器枚举。

示例：

```json
{"_meta":{"format":"identity-roster","version":1,"authority":"docs/GIT_GOVERNANCE.md#identity-roster","mutation_policy":"只有项目维护者在变更日志记录决策后可以修改"}}
```

## 4. 数据行

数据行必须是对象，字段闭集如下：

| 字段 | 必填 | 类型 | 语义 |
|---|---|---|---|
| `name` | 是 | 非空字符串 | git author name |
| `email` | 是 | 非空字符串，匹配 `^[^@\s]+@[^@\s]+$` | git author email |
| `context` | 否 | 字符串 | 给人读的上下文，如设备/角色说明 |
| `added` | 否 | 字符串 | 给人读的加入时间或版本说明 |

数据行不得含 `_meta`。`context` 与 `added` 不参与身份匹配。

示例：

```json
{"name":"Laptop User","email":"laptop@example.com","context":"laptop","added":"2026-12-22"}
```

## 5. 匹配规则

1. git author 统一表示为 `%an <%ae>`，例如 `Laptop User <laptop@example.com>`。
2. JSONL roster 条目映射为 `name <email>`。
3. 匹配是完全精确匹配：不大小写折叠、不 Unicode 归一化、不折叠内部空白。
4. `Notebook  User <a@b.com>`（两个空格）与 `Notebook User <a@b.com>`（一个空格）不是同一个身份。
5. `User <A@B.COM>` 与 `User <a@b.com>` 也不是同一个身份。

## 6. 硬错误清单

以下情况都必须硬失败并给出可迁移指引：

- 文件缺失或不可读；
- 非 UTF-8/UTF-8-SIG；
- 任意行不是合法 JSON 或不是对象；
- 首行缺失 `_meta`，或首行 `_meta` 之外还有顶层字段；
- `_meta` 缺键、出现未知键、重复键、错误 format/version、空 authority/mutation_policy；
- 数据行含 `_meta`、缺 `name`/`email`、未知字段、重复 JSON 字段；
- `name`/`email` 为空，或 email 不满足保守 email 形；
- 空行、whitespace-only 行、连续尾换行；
- `name + email` 重复。

## 7. 完整示例

见 [examples/identity-roster.jsonl](examples/identity-roster.jsonl)。测试用最小合法 fixture 见 [../../tests/fixtures/identity-roster.valid.jsonl](../../tests/fixtures/identity-roster.valid.jsonl)。

## 8. 变更控制

v1 是闭集接口。新增字段、引入注释、放宽空行、改变匹配规则或增加格式版本都必须通过 CR-0001 变更控制；实现不得把未知字段当作可忽略扩展。
