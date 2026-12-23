# 决策记录：v2 独立演进与 conformance 边界裁决（2026-12-22）

| 字段 | 值 |
|---|---|
| 状态 | 已生效 / 用户最终复审已通过；merge 授权见 [2026-12-23 记录](2026-12-23-final-review-merge-authorization.md) |
| 日期 | 2026-12-22 |
| 决策人 | 用户 |
| 关联 | [推进路线裁决](2026-12-22-contract-v2-route.md)、[开发启动授权](2026-12-22-development-authorization.md)、[CR-0001](../changes/CR-0001-contract-v2-conformance.md)、[CR-0002](../changes/CR-0002-deployment-reliability.md)、[conformance 证据报告](../conformance/git-identity-governance-v1.0.0.md) |
| 授权边界 | 本记录裁决 v2 conformance 语义与证据边界；merge 当时未授权，后续 squash merge PR #5 授权见 [2026-12-23 记录](2026-12-23-final-review-merge-authorization.md)；issue 评论、跨仓修改、force push、release 或 CR-0002 Slice D 仍未授权 |

## 0. 一分钟速览

用户明确：本项目依据 `agents-md-authoring` 的 v2 要求先独立演进；当前只解决 author-drift-guard 作为 mechanism 是否满足 v2 标准的问题。长期等待上游澄清已经形成循环等待；之后如出现协同问题，再另行开 issue/CR 修复。

本轮形成七项首轮裁决，并在 confirmation event 接口复审中补充两项裁决：

1. conformance 评价对象是 **mechanism implementation**，不是本仓库 self-opt-in consumer conformance；
2. baseline 采用 **reflog 辅助过滤的 local-author baseline**；
3. 只有 `ask_each_time` 是 conforming policy；
4. 约束区扫描扩展到所有 tracked worktree 文件中的 CONSTRAINTS 标记块；
5. confirmation reason 采用 **机器脱敏 + 入库前用户预览确认**；
6. 可复现测试 + 用户复审即可作为本项目独立判定证据，不再等待上游认可、独立审计、跨平台 CI 或 dogfooding；
7. CR-0002 Slice D 不阻塞 v2 mechanism conformance；
8. confirmation event 的 refs/tips 范围元数据维持 D16 口径；
9. confirmation event v1 在 merge/release 前补充必填 `baseline_ambiguous` boolean。

这些裁决取代或细化 CR-0001 中 D4、D11、D13、D16 的相关口径；其中 V2-R3 是对已冻结事件接口的用户授权修订，因发生于 merge/release 前，仍归入同一 v1 候选接口。上游澄清不再是阻塞项；若未来上游或协同项目与本文冲突，作为新的协同 issue/变更处理。

## 1. 用户指令原文要点

用户指出：

> 依据agents-md-authoring的v2要求，先独立演进。本项目只现在只需要解决是否满足v2标准要求的问题。现有阻塞项目，根据项目实际情况先进行决策，如果有需要裁决的，逐项与我确认。带上不同边界情况的实际例子，以及你的推荐建议。

> 一直依赖上游实际上造成了循环等待。不如先独立演进。有协同问题再另外issue进行修复。

在 baseline 讨论中，用户进一步纠正边界：

> 原例子是希望比对本地提交的上一次。你这个C如果是其他设备的提交不应该加入比对，这里边界需要进一步明确后与我核对。

## 2. 裁决明细

| id | 裁决 | 后果 |
|---|---|---|
| V2-S1 | A：机制优先 | 本轮只评 author-drift-guard 作为 `identity_drift_enforcement` mechanism 是否满足 profile §6；consumer/self-opt-in/coverage artifact/真实项目接入后续另开 issue/CR |
| V2-B1a | A：reflog 辅助过滤 | baseline 重建上次 push 新引入作者集合，但只保留与上次 push reflog writer 匹配的 author；无匹配或无法确定时按 ambiguous/confirmation 处理 |
| V2-P1 | A：仅 `ask_each_time` conforming | `allow_any` / `require_unify` 保留为 legacy/non-conforming migration modes；它们不得被写入 conforming 证据边界内 |
| V2-C1 | A：tracked 标记块 | 扫描所有 tracked worktree 文件中的 CONSTRAINTS 标记块；legacy 无标记身份块只按 AGENTS* 兼容扫描 |
| V2-R1 | A：脱敏 + 预览 | 机器先做完整身份/email/path/URL 替换；interactive 路径展示 sanitized reason 并要求用户确认，agent-mediated 事件也必须在落入 decision_log 前审查 |
| V2-E1 | A：测试 + 用户复审 | 条款级可复现测试全绿并经用户复审，即可作为本项目 self-assessed conforming 判定；上游认可、第三方审计、跨平台 CI、真实 dogfooding 是后续增强而非 blocker |
| V2-X1 | A：CR-0002 Slice D 不阻塞 | dispatcher、versioned payload、manifest update/status、第三方 hook 迁移等 deployment reliability 工作独立推进，不作为 v2 mechanism conformance 前置 |
| V2-R2 | 维持当前 D16 | confirmation event 始终记录 refs，`放行并留痕` 可记录 tips，阻断/延迟路径省略 tips；本项目把这些字段解释为 push 范围元数据而不是 author identity details，同时承认 ref 名可能含私有上下文 |
| V2-R3 | 新增必填 `baseline_ambiguous` | confirmation event v1 在 merge/release 前修订：机器可区分“无 baseline 证据”和“证据存在但 ambiguous”；`baseline_available` 与 `baseline_ambiguous` 均为必填 boolean |

## 3. baseline 边界例子与确定语义

用户指出的核心问题是：git author 不能表示“提交写自哪台设备”。如果上次 laptop push 中既有 laptop 本地提交，也有从台式机 cherry-pick/搬运来的提交，那么把台式机作者加入 baseline，会掩盖后续 laptop 被误配为台式机身份的情况。

典型例子：

```text
本机 config / reflog writer = laptop

上次 laptop push 引入：
  B author = laptop     # laptop 本地创作
  C author = desktop    # 从台式机搬运/cherry-pick

本次 push：
  D author = desktop
```

旧“全部引入作者”解释会把 baseline 写成 `{laptop, desktop}`，导致本次 desktop 不再提示。根据 V2-B1a，这不是本项目的 baseline 语义。

本项目采用：

1. 尽量重建最近一次有效 push 引入的提交作者集合；
2. 读取该次 push 的本地 reflog writer 身份；
3. **writer 不直接作为 baseline author**，只作为过滤证据；
4. 只有与 writer 精确匹配的 commit author 才进入 baseline；
5. 无匹配、writer 多值/不可解析、关键 reflog 证据缺失或无法可靠重建时，本次扫描按 baseline ambiguous 处理，并降级为一次人为确认；
6. 删除/无效 tip 或不产生新引入提交的 push 组不更新 baseline，可向更早有效 introducing push 回退；
7. `per-commit-c` / `equivalent` 机制中，writer 与 commit author 不匹配是合法但不可证明的情形，因此更容易 ambiguous；这是有意的安全方向。

残余边界：git 没有 push transaction id；同一秒内独立 push 仍可能被归为同一时间戳组。reflog 可能被 gc 或不完整。无法消除这些工程限制时，机制必须偏向确认，不得静默放宽。

## 4. policy 边界例子

`ask_each_time` 是唯一 conforming policy：

```text
作者不在合法集合 → 暂停 + 人为确认 → 四处置闭集
```

以下两种仍是合法 legacy/migration 行为，但不是 conforming 配置：

```text
require_unify：名单外作者硬阻断，无 confirmation event
allow_any：名单门放宽，首次无 baseline 时可能不产生名单外确认
```

实现与文档必须把它们明确标注为 non-conforming migration modes，不得用“更严格/更宽松扩展”包装进 conforming 证据。

## 5. 约束区扫描边界

CONSTRAINTS 标记是机器可发现结构，因此 email hygiene 不再只扫根 `AGENTS.md` / `AGENTS.override.md`：

- 所有 tracked worktree 文件中的 CONSTRAINTS 标记块都扫描；
- 普通文档正文不扫，避免教学示例邮箱误报；
- legacy 无标记身份约定块只按 AGENTS* 文件兼容扫描；
- 配置声明的 `agents-md-legacy-lines` roster 文件仍按声明扫描。

## 6. confirmation event 与 reason 防回泄边界

机器脱敏无法完美理解自然语言中的部分身份泄漏，例如完整身份是 `Bad User <bad@example.com>` 时，`bad 的误提交` 不一定能被纯机器规则可靠识别。

因此采用两道防线：

1. 机器先替换完整身份、完整 email、明显 path/URL；
2. 入库前必须让人看到最终 sanitized reason 并确认；interactive 路径由 hook 强制预览确认，agent-mediated 路径要求用户/agent 审查事件块后才能落入 decision_log。

补充裁决还明确两层事件边界：

1. refs/tips 维持 D16：refs 用于表达 push 范围；`放行并留痕` 可记录 tips，阻断/延迟路径省略 tips。ref 名可能含人名或私有上下文，因此仍要提示用户不要复制额外上下文；若未来上游/consumer 采用更严格 §6.4 解释，再通过接口 revision 收敛。
2. `baseline_ambiguous` 是必填机器可读 boolean。首次 push、无 push reflog、tag-only/删除未形成有效 push 组等“没有证据”场景为 `baseline_available=false` + `baseline_ambiguous=false`；reflog 不可解析、writer 冲突/缺失、writer 无法匹配新引入作者等“证据存在但不确定”场景为 `baseline_available=false` + `baseline_ambiguous=true`。事件仍不记录具体 reflog writer、作者身份或 malformed 行内容。

## 7. 证据边界

本轮不再把以下事项作为 conformance blocker：

- 上游回复或 protocol-side 认可；
- 独立第三方审计；
- Linux/macOS CI matrix；
- `ai-project-discovery` 或其他 consumer 的真实 dogfooding；
- CR-0002 Slice D dispatcher/versioned installer。

本项目独立判定所需证据为：

1. profile §6 每条要求都有离线可复现测试；
2. 测试在本地真实执行并通过；
3. conformance matrix 不虚报覆盖范围；
4. 用户完成逐项复审。

这些事项仍有价值，但归属后续 hardening / integration issue。

## 8. 与既有决策的关系

1. CR-0001 D4“最近有效 push tip 作者集合”被 V2-B1a 取代。
2. CR-0001 D11“保留 legacy policy”仍有效，但 V2-P1 进一步明确：除 `ask_each_time` 外的 policy 不属于 conforming 配置。
3. CR-0001 D13 的扫描范围被 V2-C1 扩展为所有 tracked CONSTRAINTS 标记块。
4. CR-0001 D16 的 reason 脱敏要求被 V2-R1 细化为“机器脱敏 + 用户预览确认”；V2-R2 确认 refs/tips 范围元数据口径，V2-R3 对同一未发布 v1 候选接口补充必填 `baseline_ambiguous`。
5. CR-0001/CR-0002 中“等待上游澄清”的表述不再是当前阻塞状态；未来协同分歧另开 issue/CR。

## 9. 当前授权边界

本记录授权按上述裁决修订文档、实现、测试和证据报告。既有 [开发启动授权](2026-12-22-development-authorization.md) 已允许更新同一实现分支与同一 PR；merge、issue 评论、跨仓修改、force push、release、重新安装本仓库 hook 和 CR-0002 Slice D 仍需另行授权。
