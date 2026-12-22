# `git-identity-governance` v1.0.0 conformance 证据报告（骨架）

| 字段 | 值 |
|---|---|
| 状态 | pre-conformance 骨架 / 接口已冻结为候选，核心实现与证据未完成 |
| mechanism | `author-drift-guard` `0.1.0` |
| capability | `git-identity-governance:identity_drift_enforcement` |
| profile spec sha256 | `4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c` |
| 效力 | 记录条款到测试的映射骨架；当前不宣称 conforming，不授权 merge 或远端回复 |

## 0. 一分钟速览

本文件是 conformance 证据矩阵骨架，不是合规声明。当前只能说明：接口 artifact 已冻结为候选；核心实现、测试和复审证据尚未完成。

最终判定必须逐条引用离线可复现测试。任何 `planned` / `missing` 项都意味着对应条款不能宣称满足。

## 1. 被评机制

- descriptor：[`mechanism.json`](../../mechanism.json)（接口说明见 [mechanism descriptor v1](../interfaces/mechanism-descriptor-v1.md)）
- 配置接口：[`author-drift-guard.json` v1](../interfaces/author-drift-guard-config-v1.md)
- roster 接口：[`identity-roster-jsonl-v1`](../interfaces/identity-roster-jsonl-v1.md)
- confirmation event 接口：[`confirmation-event-v1`](../interfaces/confirmation-event-v1.md)
- coverage boundary：[`README.md#coverage-boundary`](../../README.md#coverage-boundary)

## 2. 当前证据状态

| 类别 | 状态 | 说明 |
|---|---|---|
| mechanism descriptor | draft-present | `mechanism.json` 已存在，尚待静态校验测试 |
| config schema | frozen-candidate | v1 文档、JSON Schema、示例已存在，尚待实现验证 |
| roster schema | frozen-candidate | v1 文档、line schema、示例/fixture 已存在，尚待实现验证 |
| confirmation event schema | frozen-candidate | v1 文档、JSON Schema、示例已存在，尚待实现验证 |
| §6 core behavior | missing | Python 核心尚未实现 |
| tests | missing | isolated synthetic tests 尚未建立 |
| upstream clarifications | open | baseline 精确粒度、`allow_any`/`require_unify` 合法边界仍待上游澄清 |

## 3. 条款到测试映射骨架

状态取值：`planned`（已有测试设计但未实现）、`implemented`（本地可运行）、`verified`（证据已记录）、`missing`（无覆盖）。

### 3.1 §6.1 触发与扫描范围

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 多 remote/分支/tag/首发/强推/删除 ref 触发语义 | `ADG-S61-001` | planned | pending |
| 新引入提交按目标 remote-tracking view 计算 | `ADG-S61-002` | planned | pending |
| 只检查 author，不检查 committer | `ADG-S61-003` | planned | pending |
| deletion-only/空输入先退出，不做结构检查 | `ADG-S61-004` | planned | pending |
| 多 ref 并集去重 | `ADG-S61-005` | planned | pending |
| push by URL/path 降级确认 | `ADG-S61-006` | planned | pending |
| stale view 方向安全 | `ADG-S61-007` | planned | pending |
| sha256 零值与 tag-of-blob/tree/坏对象处理 | `ADG-S61-008` | planned | pending |

### 3.2 §6.2 合法集合与 baseline

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 合法集合 = 当前完整 git config 身份 ∪ roster | `ADG-S62-001` | planned | pending |
| JSONL 完整身份精确匹配；legacy email-only 兼容 | `ADG-S62-002` | planned | pending |
| roster 内身份不免 baseline | `ADG-S62-003` | planned | pending |
| `allow_any` 不免 baseline | `ADG-S62-004` | planned | pending |
| 无 baseline informational notice 后放行 | `ADG-S62-005` | planned | pending |
| 无 baseline + 名单外作者仍确认 | `ADG-S62-006` | planned | pending |
| baseline 取最近有效 push tip 作者集合而非 reflog 身份行 | `ADG-S62-007` | planned | pending |
| 多 ref 同一时间戳组形成作者集合 | `ADG-S62-008` | planned | pending |
| 删除/无效 tip 回退到更早有效 push 组 | `ADG-S62-009` | planned | pending |
| 多 remote 隔离与 tag-only 不更新 baseline | `ADG-S62-010` | planned | pending |

### 3.3 §6.3 结构硬错误、名单门与处置

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 约束区/legacy 块 email token 硬错误 | `ADG-S63-001` | planned | pending |
| roster 多权威或不可解析硬错误 | `ADG-S63-002` | planned | pending |
| repo-local mechanism 缺 local `user.*` 硬错误 | `ADG-S63-003` | planned | pending |
| `allow_any` 不绕过结构硬错误 | `ADG-S63-004` | planned | pending |
| legacy/override policy 与 roster 作用域规则 | `ADG-S63-005` | planned | pending |
| 配置 schema/JSONL schema 全错误矩阵 | `ADG-S63-006` | planned | pending |
| 四条人工处置闭集 | `ADG-S63-007` | planned | pending |
| `require_unify` 政策硬阻断且无事件 | `ADG-S63-008` | planned | pending |

### 3.4 §6.4 防回泄与 confirmation event

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| human 面板与入库事件分离 | `ADG-S64-001` | planned | pending |
| 事件 schema 可解析且闭集 | `ADG-S64-002` | planned | pending |
| 阻断路径省略 tips | `ADG-S64-003` | planned | pending |
| reason 脱敏或拒绝 | `ADG-S64-004` | planned | pending |
| 事件不含 name/email/URL/path/commit subject | `ADG-S64-005` | planned | pending |
| clean pass/结构错误/`require_unify` 不输出事件 | `ADG-S64-006` | planned | pending |

### 3.5 接口、部署边界与证据质量

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| `mechanism.json` 静态校验与 `--version` 一致 | `ADG-INT-001` | planned | pending |
| coverage boundary anchor 与固定小节存在 | `ADG-INT-002` | planned | pending |
| Python 缺失 fail-closed、解释器探测与中文输出 | `ADG-INT-003` | planned | pending |
| 隔离 git config、固定初始分支、不吞 fixture push 错误 | `ADG-TEST-001` | planned | pending |
| 不继承 `AUTHOR_DRIFT_GUARD_ANSWER` 绕过 | `ADG-TEST-002` | planned | pending |
| worktree 权威快照语义固定测试 | `ADG-TEST-003` | planned | pending |

## 4. coverage boundary 固定声明

最终报告必须保留以下声明，不得夸大能力：

1. 只有安装了 hook 的仓库与机器才有 git 强制层；agent skill 层不是机器保证。
2. `git push --no-verify`、修改 `core.hooksPath`、删除 hook、GitHub 网页端操作、其他机器 push、GUI/libgit2 不执行 hook 的客户端都不在覆盖范围内。
3. baseline 来自本机 reflog，不能表示其他机器或其他用户的 push 历史。
4. git config 与 author 字段都是自称；roster + baseline 只能检测有本机连续性证据的漂移，不能证明物理设备或认证作者。
5. 笔记本误配为台式机 roster 内身份时，只有 baseline 仍指向笔记本身份才会触发确认；baseline 不可用或已被更新后无法可靠识别。
6. roster 合法性不等于 per-device authorization；严格设备绑定需要 commit signing、server-side pre-receive/CI 或平台权限机制。
7. reflog 过期/gc、`core.logAllRefUpdates=false` 或首次推送时 baseline 不可用；reflog 无 push transaction id，同一秒内独立 push 可能被合并为一个 baseline 时间戳组。
8. remote-tracking view 陈旧时扫描结果是本地视图下的事实；方向以 fail-safe 的人工确认为主。
9. push by URL/path 无法映射 remote 时按无 baseline + 全量扫描降级为一次人为确认。
10. 删除 ref 不触发；tag-only push 不更新 baseline。
11. 配置/roster 权威快照来自 hook 执行时当前 worktree；未提交修改会影响判定，hook 不验证这些修改是否包含在待推 commit 中。
12. `AGENTS.md` 是稳定规则入口；contract v2 配置模式推荐机器可读 roster 文件，`agents-md-legacy-lines` 仅是迁移兼容格式。
13. Python 3 是硬依赖；安装期应预检，运行时缺失会 fail-closed 并阻断 push。
14. 生产 hook 不提供 `AUTHOR_DRIFT_GUARD_ANSWER` 类环境变量自动应答面。
15. `allow_any` 只豁免名单门，不豁免 baseline 门与结构硬错误；其 conformance 合法边界待上游评审。
16. `require_unify` 是比 profile 默认更严格的 legacy 扩展，不能冒充 §6.3 默认“暂停 + 人为确认”行为。
17. 本工具不是 server-side enforcement。

## 5. 证据记录模板

实现完成后，每次证据回报追加一节：

```text
日期：
commit：
平台 / Python / git 版本：
命令：
结果：
输出摘要：
未覆盖/失败项：
```

## 6. 当前结论

当前不能宣称 candidate conformance。下一验收目标是：静态接口校验通过、Python 核心实现完成、上述测试 ID 至少全部达到 `implemented`，再重新审计是否可以标记为 `verified`。
