# 决策记录：contract v2 conformance 推进路线（2026-12-22）

| 字段 | 值 |
|---|---|
| 状态 | 已生效 / 仅路线与文档修订授权 |
| 日期 | 2026-12-22 |
| 决策人 | 用户 |
| 关联 | [issue #4](https://github.com/ai-project-hub-sg/author-drift-guard/issues/4)、[CR-0001](../changes/CR-0001-contract-v2-conformance.md)、[CR-0001 审计意见](../audits/CR-0001-audit-opinion.md)、[CR-0002](../changes/CR-0002-deployment-reliability.md)、[CR-0001 细部设计决策审核单](../changes/CR-0001-detail-decision-review.md) |
| 授权边界 | 文档修订授权已扩展到 README 与身份模型相关决策链表述；仍不授权编码、push、merge、评论 issue 或修改其他仓库 |

## 0. 一分钟速览

用户接受 issue #4 作为本项目的推进路线，并作出四项关键裁决：

1. **Python 核心**：接受 Python 3 标准库核心 + 薄 shell shim；Python 是硬依赖。
2. **PR #2**：不原样合并，作为 partial/reference 吸收。
3. **installer**：先做窄范围安全 hotfix；dispatcher / versioned installer 拆为 CR-0002。
4. **本轮授权**：只修订文档和决策链，不授权任何实现或远端写操作。

同日后续审阅又形成身份模型修正口径：`AGENTS.md` roster 只作 legacy/迁移兼容；不增加“本机自述身份”检查层；工具核心是当前 git config + 项目 roster + last-push baseline，不能证明物理设备。该口径记录在 §5。第一批细部裁决（D1/D4/D8/D9 均选 A）记录在 §6；两者都不构成实施授权。

默认动作：在这些授权扩大之前，agent 不得开始编码，也不得 push、合并、评论 issue 或修改其他仓库。

## 1. 用户裁决原文要点

用户指令：

> 接受 issue #4 作为推进路线。同意 Python 核心路线；PR #2 不原样合并，作为 partial/reference 吸收；installer 先做窄范围安全 hotfix，dispatcher/versioned installer 拆为 CR-0002。本轮先修订 CR-0001、整理阅读指南和决策链，不授权 push、merge、评论 issue 或修改其他仓库。

## 2. 决策明细

| id | 决策 | 后果 |
|---|---|---|
| R1 | 接受 issue #4 独立推进路径 | 本仓库按 pinned profile spec hash 推进 implementation conformance，不等待 consumer 仓库完成自身收尾 |
| R2 | 接受 Python 核心路线 | CR-0001 按 Python 3 标准库核心 + 薄 shell shim 修订；缺失 Python 时 fail-closed |
| R3 | PR #2 不原样合并 | PR #2 只作 reference；新实现不得继承 roster 免 baseline、`AUTHOR_DRIFT_GUARD_ANSWER` 绕过和 `allow_any` 提前退出 |
| R4 | installer 先窄范围 hotfix | 只修危险删除、第三方 hook 覆盖、卸载假成功、worktree hook 路径等止血项；不做完整部署重设计 |
| R5 | dispatcher/versioned installer 拆为 CR-0002 | CR-0001 聚焦 §6 行为、接口和证据；CR-0002 负责部署可靠性 |
| R6 | 本轮仅文档授权 | 编码、push、merge、评论 issue、跨仓修改都需后续单独授权 |

## 3. 已过期或被取代的旧建议

- CR-0001 初稿中“PR #2 小修正后先合并为 partial baseline”的建议被 R3 取代。
- CR-0001 初稿中“hook composition / installer 同轮解决”的建议被 R5 取代。
- 推荐建议文档仍保留其审计时的历史内容；如与本文或修订后 CR-0001 冲突，以本文和 CR-0001 为准。

## 4. 后续待授权事项

本裁决只批准高层路线；除 §6 记录的第一批 D1/D4/D8/D9 外，不视为对修订后 CR-0001 / CR-0002 中配置 schema、event schema、legacy policy 扩展等其余细部设计的逐项批准。以下事项都只是待办，不代表已授权：

1. installer 安全 hotfix 的编码实施；
2. CR-0001 接口冻结 slice 的编码/文档 artifact 实施；
3. push `docs/contract-v2-conformance-cr` 或开 docs PR；
4. 修改 PR #2 body、评论 issue、关闭 issue #1；
5. 修改 `ai-project-discovery` 或 `agents-md-authoring`；
6. 重新安装本仓库自己的 hook。

## 5. 同日补充：身份模型与 roster 位置修正

用户在审阅 README 时指出两个相互关联的问题：易变 roster 不应长期写入作为稳定规则入口的 `AGENTS.md`；如果 device-local push policy 只是根据本机另一份可编辑配置判断“应该使用谁”，它同样无法识别笔记本被误配为台式机身份。用户随后明确指示修正文档和 README。

本轮文档修正采用以下口径：

1. `AGENTS.md` 中的 `允许身份：` 不是违规数据本身，但只作为 legacy/迁移兼容格式；contract v2 配置模式推荐单一机器可读 roster 文件。
2. 不增加自述式 device-local push policy 核心层；核心检测模型是当前 git config、项目 roster、last-push baseline。
3. roster + baseline 能覆盖有本机连续性证据的意外漂移；不能证明物理设备、认证作者或替代 server-side authorization。
4. `require_unify` 若保留，只是更严格的名单门，不得表述为设备绑定。
5. 严格“这台设备只能推这个身份”需要 commit signing、server-side pre-receive/CI 或平台权限机制，超出 CR-0001。

这些内容是 CR-0001 细部草案的修正方向，不构成编码、push、merge 或 issue 操作授权。

## 6. 同日补充：CR-0001 第一批细部裁决

用户按 [CR-0001 细部设计决策审核单](../changes/CR-0001-detail-decision-review.md) 逐项确认了第一批核心身份语义，四项均选择推荐项 A：

| id | 用户选择 | 含义 |
|---|---|---|
| D1 | A：roster 内身份不免 baseline | roster 只判断身份是否合法；即使合法，只要与本机 last-push baseline 不一致，仍提示并人为确认 |
| D4 | A：最近有效 push tip 作者集合 | baseline 采用最近一次有效 push 更新的 remote-tracking branch tip 作者集合；上游澄清后必要时调整 |
| D8 | A：JSONL 优先，`AGENTS.md` 仅 legacy/迁移兼容 | 新项目推荐单一机器可读 roster 文件；`允许身份：` 在 AGENTS 中只作迁移兼容 |
| D9 | A：不增加 device-local push policy | 不增加本机自述身份层；核心保持 git config + roster + baseline，设备绑定/认证为非目标 |

这些细部裁决只冻结第一批设计语义；仍不授权编码、push、merge、评论 issue 或修改其他仓库。

## 7. 决策链位置

```text
upstream profile spec v1.0.0（normative target）
  → issue #3（conformance 需求）
  → CR-0001 初稿 + 推荐建议
  → CR-0001 审计意见（修订后批准）
  → issue #4（独立推进路线）
  → 本决策记录（用户拍板）
  → CR-0001 修订草案 / CR-0002 拆分草案
  → 同日身份模型与 README 表述修正（本文 §5）
  → CR-0001 细部设计决策审核单（逐项确认入口）
  → 第一批细部裁决（本文 §6）
  → 后续细部裁决与实施 slice（仍需逐项授权）
```
