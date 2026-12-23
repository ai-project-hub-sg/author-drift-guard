# 决策记录：CR-0002 Slice D 实施授权与决策点定案（2026-12-23）

| 字段 | 值 |
|---|---|
| 状态 | 已生效 / 实现已完成待用户复审 |
| 日期 | 2026-12-23 |
| 决策人 | 用户 |
| 关联 | [CR-0002](../changes/CR-0002-deployment-reliability.md)、[2026-12-22 开发启动授权](2026-12-22-development-authorization.md)、[2026-12-23 最终复审/merge 授权](2026-12-23-final-review-merge-authorization.md)、[CR-0001](../changes/CR-0001-contract-v2-conformance.md) |
| 授权边界 | 授权在 `feat/cr-0002-deployment-reliability` 分支上直接实现完整 Slice D;**不授权** push、开 PR、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook |

## 0. 一分钟速览

用户在 PR #5 squash merge 后指示“同步远端最新的 main，开分支完成 cr-0002”，并在结构化确认中选择：

1. **直接实现，按推荐决策定案**（不再先出详细设计文档暂停候审）;
2. **C2-D6(子 hook 失败策略)按 CR 建议先测试比较再定案**。

据此，CR-0002 的全部待实施决策点已定案，Slice D 已在分支上实现完毕：

| id | 决策点 | 定案 |
|---|---|---|
| C2-D2(链式布局) | dispatcher 是否采用 `pre-push.d` 目录 | **采用**,按 CR 推荐 |
| C2-D3(manifest 格式) | 清单格式 | **JSON、顶层字段闭集、含文件 sha256** |
| C2-D4(未知 hook 迁移) | 默认行为 | **默认拒绝**;只有显式 `--migrate-existing` / `-MigrateExisting` 才迁移 |
| C2-D5(跨平台一致性) | PowerShell/sh 对齐程度 | **单一 Python 部署引擎 `hooks/deploy.py`**,两个安装器共同委托,安全语义字面一致 |
| C2-D6(失败策略) | fail-fast 还是运行全部后聚合 | **运行全部后聚合首个非零退出码(aggregate)**,测试矩阵对比证据见 §4 |

C2-D1(hotfix 独立先行)已是历史事实：Slice H 随 PR #5 合入。

仍需用户决定：**复审本分支实现**。用户未明确复审通过前，agent 默认不做任何远端写操作；本分支不 push、不开 PR。

## 1. 用户指令原文

> 同步远端最新的mian,开分支完成cr-0002

结构化确认(用户选择):

> 推进方式:**直接实现,按推荐决策定案**——“我在分支上直接实现完整 Slice D,C2-D2~D6 全部采用 CR-0002 中的建议值……并写决策记录文档。完成后你复审。”

> C2-D6:**按 CR 建议先测试比较**——“实现时两种都原型化,用测试矩阵对比后定案并记录理由。”

## 2. 授权解释

| id | 授权/确认 | 范围 |
|---|---|---|
| S1 | 同步 main 并开分支 | 本地 fast-forward main 至 `839be43`,创建 `feat/cr-0002-deployment-reliability` |
| S2 | 直接实现完整 Slice D | dispatcher/chain、versioned payload、manifest、迁移、安全卸载、update/status、测试矩阵;C2-D2~D5 按 CR 推荐值 |
| S3 | C2-D6 先测试比较 | 两种策略都原型化,同一对比矩阵跑出证据后定案 |
| S4 | 未授权事项 | push、开 PR、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook、评论上游 |

## 3. 实现架构定案(第二层:实施细节)

### 3.1 布局

```text
<git-dir>/hooks/pre-push                            dispatcher(本工具所有,带标记)
<git-dir>/hooks/pre-push.d/10-author-drift-guard    本工具链入口转发器
<git-dir>/hooks/pre-push.d/99-existing              迁移的第三方 hook(可选)
<git-dir>/hooks/author-drift-guard/                 versioned payload 目录
    pre-push                                        入口 shim(自包含,Python 核心在旁)
    author_drift_guard.py                           Python 核心
    mechanism.json                                  机制描述符副本
    manifest.json                                   安装清单
```

### 3.2 dispatcher(dispatcher:把 git 调用分发给多个子 hook 的 shim)

- 首两行所有权标记 `author-drift-guard:dispatcher:v1` 与策略标记 `author-drift-guard:dispatcher-strategy:aggregate`,供安全卸载/更新识别;
- stdin 是一次性流,dispatcher 先缓冲到 `mktemp` 临时文件(umask 077),再逐个子 hook 重放,保证每个子 hook 拿到**完整原始输入**;`"$@"`(remote 名与 URL)原样转发;
- 子 hook 按 `LC_ALL=C` 字节序执行;跳过 `.sample`、非文件、不可执行条目并向 stderr 输出可见提示;
- 空链目录或链目录不存在直接退出 0;
- 任一子 hook 失败:**全部运行完毕后聚合首个非零退出码**(C2-D6 定案,证据见 §4),绝不吞退出码;
- 自身机械故障(无法创建缓冲、无法解析目录)fail-closed 退出 1。

### 3.3 versioned payload 与 manifest(C2-D3)

- payload 文件安装时 **LF 规范化**(`\r\n` → `\n`);shell 文件检出含孤立 CR 或缺 shebang 时拒绝安装;
- manifest 顶层字段闭集:`manifest_type/manifest_version/tool/version/installed_at/source/payload_files/entry/migrated_hooks`,schema 固化在 `schemas/install-manifest-v1.schema.json`;
- `source` 只记录机制版本与源仓库 commit hash;**不记录本机隐私路径**;
- 卸载只删除 manifest 记录且校验和匹配的条目;手工修改过的组件拒绝静默删除,显式 force 也是先备份再移除。

### 3.4 迁移(C2-D4)

- 未知第三方 `pre-push`:**默认拒绝**并给出人工指引;`--force` 也**不**能绕过(否则第三方 hook 会静默失效);
- 显式 `--migrate-existing` 才迁移:先复制备份到 hooks 目录,再移动为 `pre-push.d/99-existing`,manifest 记录内容哈希、备份文件名与可执行位;
- 迁移后、dispatcher 落位前的任何失败**回滚迁移**,避免第三方 hook 被移进链目录却无人执行;
- 卸载时若链目录只剩 `99-existing` 一个可执行条目,恢复为常规 `pre-push`(迁移回滚);若还有其他可执行条目,dispatcher 保留并明确警告,绝不致使其余 hook 失效;
- Slice H 时代的扁平安装(shim+core+mechanism.json 直接放 hooks 目录)通过 shim 标记识别为本工具所有,备份后自动让位新布局。

### 3.5 update / status

- `--status`:报告安装状态、版本、逐文件完整性、链条目、迁移记录,以及源与安装内容是否一致(`UPDATE AVAILABLE`);健康安装退出 0,破损/未安装退出非零;
- `--update`:staging 目录完整写入并校验后,同目录 rename 原子交换;第二步失败自动回滚;旧 payload 保留为 `author-drift-guard.pre-update-backup-<时间戳>`;被手工修改的组件无 force 拒绝替换;
- 幂等性靠**内容哈希**而非版本号:源与安装内容一致即 already current,与开发迭代/版本号是否递增解耦。

### 3.6 跨平台一致性(C2-D5)

两个安装器只保留平台原生事项(技能库 junction/symlink 挂载、Python 探测、参数翻译),仓库 hook 的全部生命周期(install/update/uninstall/status)统一委托 `hooks/deploy.py`。安全语义不存在平台分叉的可能——字面是同一份实现。

## 4. C2-D6 定案证据:aggregate 对 fail-fast

按用户选择,两种策略都原型化(dispatcher 内 `strategy=` 一行切换),同一对比矩阵实跑(`tests/test_deploy.py::StrategyComparisonTests`):

| 场景 | aggregate 结果 | fail-fast 结果 |
|---|---|---|
| 中间子 hook 失败(exit 7) | 退出码 7;`[p1, f, p2]` 全部执行 | 退出码 7;`[p1, f]`,p2 未执行 |
| 首个即失败(exit 3,后续还有 exit 5) | 退出码 3(首个非零);`[f1, f2, p]` 全部执行 | 退出码 3;`[f1]`,其余未执行 |

硬要求两者都满足:首个非零退出码都正确传播,无吞码。差异在三点:

1. **信息完整性**【已核实】aggregate 下用户一次 push 看到**所有**守卫的全部反馈,一次修完;fail-fast 把反馈串行化——修好第一个再推才暴露第二个。
2. **审计无缺口**【已核实】链尾若有日志/审计类 hook,aggregate 下被阻断的 push 也能被记录;fail-fast 下它们看不到这次 push。
3. **守卫独立性**【已核实】author-drift-guard 与 ai-signature-guard 这类相互独立的安全守卫,在 aggregate 下各自评估每一次 push;fail-fast 下前一个守卫失败(甚至只是 fail-closed)会让后一个守卫完全静默,其保护对象在没有任何提示的情况下失去检查。

fail-fast 的优势只有提前终止省下的执行时间;pre-push 守卫都是只读检查,成本可忽略,且链式语义假设子 hook 相互独立,不存在“必须等前一个成功才能跑”的正当依赖。

**定案:aggregate(运行全部后聚合首个非零退出码)**,已写入 dispatcher 模板与 manifest 的 `dispatcher_strategy` 字段。

## 5. 测试证据

`tests/test_deploy.py`(Slice D 新增)+ `tests/test_installer_hotfix.py`(更新)覆盖 CR-0002 §6 测试矩阵:

| 矩阵项 | 覆盖 |
|---|---|
| 安装 → 更新 → 卸载 → 回滚完整往返 | `test_update_applies_source_changes_atomically`、`test_uninstall_restores_migrated_hook_roundtrip` 等 |
| worktree `.git` 文件场景 | `test_linked_worktree_installation`、`test_sh_uses_git_resolved_hooks_path_for_linked_worktree` |
| 未知真实目录含 SKILL.md 不被删除 | hotfix 技能挂载测试组(原有) |
| 未知第三方 pre-push 不被覆盖 | `test_install_refuses_unknown_hook_even_with_force` 等(force 也不绕过) |
| 第三方 hook 迁移、参数/stdin/退出码转发 | `test_e2e_migrated_third_party_hook_receives_args_and_stdin`、`test_dispatcher_forwards_args_and_full_stdin_to_each_child` |
| 任一子 hook 失败阻断 push | `test_e2e_failing_child_hook_blocks_push`、`test_dispatcher_aggregate_runs_all_and_returns_first_nonzero` |
| 多子 hook 顺序稳定 | `test_dispatcher_order_stable_byte_sorted` |
| 空目录、`.sample`、不可执行 | `test_dispatcher_empty_chain_exits_zero`、`test_dispatcher_skips_sample_nonexec_and_dirs_with_notice` |
| LF/CRLF 规范化 | `test_crlf_source_normalized_to_lf` |
| 空格/中文路径 | `test_space_and_cjk_paths` |
| PowerShell 5.1 与 Git Bash | hotfix 套件双安装器用例 + 两者共同委托同一 deploy.py |
| Python 缺失 fail-closed 叠加 | `test_e2e_python_missing_chain_fail_closed_blocks_push`、`test_sh_missing_python_refuses_hook_install` |
| 卸载后第三方 hook 恢复 | `test_uninstall_restores_migrated_hook_roundtrip` |
| manifest 校验和不匹配拒绝静默删除 | `test_uninstall_refuses_modified_payload_without_force`、`test_uninstall_tampered_manifest_refuses_everything` |

## 6. 顺带修复(main 上预存问题)

PR #5 squash merge 的状态同步把 conformance 文档推进为“用户最终复审已通过”,但 `tests/test_interface_artifacts.py` 仍断言 merge 前文案(“待用户最终逐项复审”/“不得宣称最终 conforming”),导致 main 上 113 个测试中 1 个预存失败。本分支已把断言更新为当前口径(self-assessed conforming / 不代表上游或第三方认证)。【已核实】该修复不改任何运行时行为,仅让测试锁定事实状态。

## 7. 授权边界与后续

本记录授权范围内的全部工作已在本地分支完成。仍未授权:push、开 PR、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook。CR-0002 状态能否升级为“Slice D 已完成”以用户复审为准;复审通过前,文档一律记为“已实现待用户复审”。
