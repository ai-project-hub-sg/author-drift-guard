# 决策记录：CR-0002 边界确认与开发启动授权（2026-12-22）

| 字段 | 值 |
|---|---|
| 状态 | 已生效 / 开发启动授权已给出；后续最终复审与 squash merge 授权见 [2026-12-23 记录](2026-12-23-final-review-merge-authorization.md) |
| 日期 | 2026-12-22 |
| 决策人 | 用户 |
| 关联 | [2026-12-22 推进路线裁决](2026-12-22-contract-v2-route.md)、[CR-0001](../changes/CR-0001-contract-v2-conformance.md)、[CR-0002](../changes/CR-0002-deployment-reliability.md) |

## 0. 一分钟速览

用户在 CR-0001 细部语义全部确认后，进一步授权：

1. 确认 CR-0002 的 hotfix / dispatcher 边界；
2. 授权 push 当前分支并开 PR；
3. 授权冻结 CR-0001 接口并开始进入开发。

当时授权仍有边界：不授权 merge、评论 issue、修改其他仓库、重新安装本仓库 hook、force push，也不把 CR-0002 的完整 dispatcher/versioned installer 详细设计视为已批准。

后续补充：本文的 merge 禁止仅是当时边界；[2026-12-23 最终复审/merge 授权](2026-12-23-final-review-merge-authorization.md) 已单独授权 squash merge PR #5。release、评论 issue、跨仓修改、force push、删除分支、重新安装 hook 与完整 Slice D 仍未授权。

## 1. 用户指令原文

> 确认cr0002 授权push 开pr。授权冻结接口，开始进入开发。

## 2. 授权解释

| id | 授权/确认 | 范围 |
|---|---|---|
| A1 | 确认 CR-0002 边界 | 确认 Slice H 窄范围安全 hotfix 与 Slice D 完整 dispatcher/versioned installer 的拆分边界 |
| A2 | 授权 push / 开 PR | 可将当前 `docs/contract-v2-conformance-cr` 分支 push 到 `origin` 并开一个跟踪 PR；后续同一实现分支如需更新同一 PR，沿用本授权；不包括 force push、merge 或其他分支 |
| A3 | 授权冻结接口 | 可编写/修订 CR-0001 的 config、JSONL roster、confirmation event、mechanism descriptor 等接口 artifact |
| A4 | 授权开始开发 | 接口冻结后可开始 CR-0001 Python 核心、薄 shim 与测试脚手架开发；CR-0002 Slice H 可作为独立窄范围安全 hotfix 先行 |
| A5 | 当时未授权事项 | 当时不授权 merge、issue 评论、修改其他仓库、重新安装本仓库 hook、force push、release 或完整 Slice D dispatcher/versioned installer |

## 3. 开发顺序约束

1. 先冻结接口 artifact，避免 schema 未定时写完整核心逻辑。
2. CR-0002 Slice H 若实施，只能做止血修复，不引入 dispatcher/versioned payload。
3. CR-0001 实现不得继承 PR #2 的 `AUTHOR_DRIFT_GUARD_ANSWER` 绕过、roster 免 baseline 或 `allow_any` 提前退出。
4. 当时记录的上游澄清依赖已被后续 [v2 独立演进裁决](2026-12-22-v2-independent-conformance-decisions.md) 取代；上游不再阻塞，未来协同分歧另开 issue/CR。

## 4. 决策链位置

```text
2026-12-22 推进路线裁决
  → CR-0001 15 项细部语义确认
  → 本文：CR-0002 边界确认 + push/PR/接口冻结/开发启动授权
  → 接口冻结 slice
  → CR-0001 核心实现与测试
```
