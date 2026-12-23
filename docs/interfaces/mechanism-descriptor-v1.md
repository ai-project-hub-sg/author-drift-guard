# mechanism descriptor v1 接口

| 字段 | 值 |
|---|---|
| 状态 | interface freeze 已确认 / 随用户最终复审进入 self-assessed conforming 证据链 |
| descriptor | [../../mechanism.json](../../mechanism.json) |
| 机器 schema | [../../schemas/mechanism-v1.schema.json](../../schemas/mechanism-v1.schema.json) |
| 效力 | 冻结 mechanism 标识与版本来源；接口修订需走变更控制，完整 installer 重设计仍归 CR-0002 |

## 0. 一分钟速览

`mechanism.json` 是本工具作为 `git-identity-governance:identity_drift_enforcement` mechanism 的机器描述符。它冻结机制 id、capability、carrier（源码/安装载体）、目标 profile 版本和 spec hash。

它是版本单一来源：CLI `--version`、confirmation event 中的 mechanism version、静态校验都必须与它一致。完整 conformance 证据前只能使用 `0.x` 或 pre-conformance 版本，不得宣称 stable conforming release。

## 1. 权威来源与解释顺序

1. 本文定义 descriptor 的语义和静态校验规则。
2. 机器 schema 定义闭集字段、类型、常量与版本/hash 形态。
3. `mechanism.json` 是当前实例文件；字段变更必须符合 schema 并走 CR-0001 变更控制。

## 2. 顶层字段

| 字段 | 类型/值 | 语义 |
|---|---|---|
| `mechanism_type` | `author-drift-guard.mechanism` | descriptor 类型 |
| `id` | `author-drift-guard` | 机制 id |
| `version` | SemVer 字符串 | 机制版本单一来源 |
| `capability` | `git-identity-governance:identity_drift_enforcement` | 被映射 capability |
| `kind` | `mechanism` | contract v2 对象种类 |
| `carrier` | 对象 | 源码载体与安装载体 |
| `profile` | 对象 | 目标 profile id/version/spec hash |
| `coverage_boundary_ref` | 非空字符串 | 覆盖边界声明位置 |

闭集字段之外的扩展字段在 v1 中非法。

## 3. `carrier`

`carrier.source` 只允许：

- `hook`：薄 shim 源路径；
- `core`：Python 核心源路径；
- `skill`：agent skill 路径；
- `installers`：安装器路径数组。

`carrier.installed` 只允许：

- `payload_dir`：安装后的 payload 目录描述；CR-0002 Slice D 起为 `<git-dir>/hooks/author-drift-guard/`（versioned payload，含 manifest.json）。descriptor 中的 `<git-dir>/hooks/` 是默认布局占位符；实际安装必须以 `git rev-parse --git-path hooks` 的解析结果为准，因此 linked worktree、submodule 或自定义 `core.hooksPath` 可能不是 worktree 下字面的 `.git/hooks`；
- `entry`：安装后的 hook entry 描述，同样按有效 hooks 目录解释。Slice D 起为 `<git-dir>/hooks/pre-push.d/10-author-drift-guard`（链式入口转发器）；git 直接调用的 `<git-dir>/hooks/pre-push` 是 dispatcher，属共享基础设施，不独属本机制。

Slice D 布局相关源文件：dispatcher 模板 `hooks/dispatcher`、链入口模板 `hooks/chain-entry`、部署引擎 `hooks/deploy.py`（列入 `carrier.source.installers`）；闭集 schema 未为它们单开字段，安装现场的机器真相以 manifest.json 为准。Slice H 时代的扁平布局（payload 文件直接位于有效 hooks 目录）为 legacy 形态，installer 识别 shim 标记后备份迁移；descriptor 不再把它写成当前事实。

source 中的路径必须相对于仓库根存在；唯一例外是在接口 freeze 刚完成、实现尚未落地时，`core` 可以处于 planned/missing 状态并被测试矩阵标红。进入实现评审前必须存在。

## 4. `profile`

`profile.id` 固定为 `git-identity-governance`；`profile.version` 固定为 `1.0.0`；`spec_sha256` 必须是 64 位小写 hex。当前 pinned hash 是：

```text
4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c
```

若上游 spec 修订，必须显式更新 descriptor、conformance 报告和测试证据，不得静默更改 hash。

## 5. 版本规则

1. `version` 是机制版本唯一机器来源。
2. 完整 conformance 证据前使用 `0.x` 或含 pre-conformance 预发布标记的版本。
3. `--version` 输出、confirmation event 的 `mechanism.version` 与 descriptor 必须完全一致。
4. 版本升级不代表上游已认可 conformance；本轮是否满足 v2 由 evidence 与项目内用户复审决定，上游/consumer 协同分歧另开 issue。
5. 当前 `0.1.0` 虽仍是 `0.x` 版本，但在用户最终复审通过后表示 self-assessed conforming implementation；它不表示 stable release、上游认证或第三方审计。

## 6. coverage boundary 引用

`coverage_boundary_ref` 当前固定指向 `README.md#coverage-boundary`。README 中必须存在对应显式 anchor。若移动到专门 coverage 文档，必须同步更新 descriptor、静态测试与 conformance 报告。

## 7. 变更控制

新增字段、改变 capability、放宽 hash/version 形态、拆分版本来源或修改 carrier 语义，都必须通过 CR-0001 变更控制。descriptor 不得声称 server-side enforcement、设备认证或作者认证能力。
