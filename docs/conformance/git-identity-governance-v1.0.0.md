# `git-identity-governance` v1.0.0 conformance 证据报告（pre-conformance）

| 字段 | 值 |
|---|---|
| 状态 | pre-conformance 候选证据 / 本地自动测试证据已记录，待独立复审与上游澄清 |
| mechanism | `author-drift-guard` `0.1.0` |
| capability | `git-identity-governance:identity_drift_enforcement` |
| profile spec sha256 | `4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c` |
| 效力 | 记录条款到测试的映射和本地证据；当前不宣称 conforming，不授权 merge 或远端回复 |

## 0. 一分钟速览

本文件现在记录的是 **pre-conformance 本地证据**，不是合规声明。接口 artifact 已冻结为候选，Python 核心、薄 shim、installer 安全 hotfix 和隔离测试已在本地实现；79 个自动测试在当前 Windows/Git Bash/PowerShell 环境中通过。

即便如此，当前仍不能宣称 conforming 或 stable candidate conformance：上游 baseline 精确粒度与 legacy policy 扩展边界尚未澄清；本报告尚未经过独立复审；dispatcher/versioned installer、真实项目 dogfooding 和跨平台 CI 证据仍缺。

## 1. 被评机制

- descriptor：[`mechanism.json`](../../mechanism.json)（接口说明见 [mechanism descriptor v1](../interfaces/mechanism-descriptor-v1.md)）
- 配置接口：[`author-drift-guard.json` v1](../interfaces/author-drift-guard-config-v1.md)
- roster 接口：[`identity-roster-jsonl-v1`](../interfaces/identity-roster-jsonl-v1.md)
- confirmation event 接口：[`confirmation-event-v1`](../interfaces/confirmation-event-v1.md)
- coverage boundary：[`README.md#coverage-boundary`](../../README.md#coverage-boundary)

## 2. 当前证据状态

| 类别 | 状态 | 说明 |
|---|---|---|
| mechanism descriptor | verified-local | `mechanism.json` 静态校验、carrier 路径和 `--version` 单一来源测试通过 |
| config schema | verified-local | v1 文档、JSON Schema、示例、闭集/重复键/非法常量/路径错误矩阵测试通过 |
| roster schema | verified-local | v1 文档、line schema、示例/fixture、JSONL 错误矩阵和精确匹配测试通过 |
| confirmation event schema | verified-local | v1 文档、JSON Schema、示例、生成事件闭集形状、tips 省略与隐私测试通过 |
| §6 core behavior | implemented-local | Python 核心与薄 shim 已实现；条款映射见 §3，仍待独立复审 |
| tests | verified-local | 79 个隔离合成测试通过；证据记录见 §5 |
| upstream clarifications | open | baseline 精确粒度、`allow_any`/`require_unify` 合法边界仍待上游澄清 |

## 3. 条款到测试映射

状态取值：`implemented`（本地可运行）、`verified`（本地自动证据已记录）、`missing`（无覆盖）。这里的 `verified` 只表示本仓库本地测试证据，不表示协议侧或独立审计已认可。

### 3.1 §6.1 触发与扫描范围

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 多 remote/分支/tag/首发/强推/删除 ref 触发语义 | `ADG-S61-001` | verified | `test_first_push_notice_and_second_scan_scope_and_baseline`、`test_force_push_rewritten_tip_scans_replacement_commit`、`test_multi_ref_scan_union_counts_distinct_commits`、`test_multi_remote_baselines_are_isolated`、`test_tag_only_push_does_not_update_branch_baseline`、`test_annotated_tag_scans_target_commit_and_blob_tip_is_empty`、`test_deletion_only_bypasses_even_broken_config`、`test_mixed_update_and_delete_input_scans_update_without_delete_failure` |
| 新引入提交按目标 remote-tracking view 计算 | `ADG-S61-002` | verified | `test_remote_tracking_view_excludes_commits_already_on_other_origin_ref`；`test_first_push_notice_and_second_scan_scope_and_baseline` 复核第二次只扫新提交 |
| 只检查 author，不检查 committer | `ADG-S61-003` | verified | `test_committer_drift_is_not_reported` |
| deletion-only/空输入先退出，不做结构检查 | `ADG-S61-004` | verified | `test_deletion_only_bypasses_even_broken_config` 同测 deletion-only 与空 stdin；`test_zero_oid_length_must_match_repository_object_format` 防 wrong-length zero 被误判删除 |
| 多 ref 并集去重 | `ADG-S61-005` | verified | `test_multi_ref_scan_union_counts_distinct_commits` |
| push by URL/path 降级确认 | `ADG-S61-006` | verified | `test_push_by_url_degrades_to_confirmation_even_when_author_legal`、`test_push_by_url_full_scan_ignores_stdin_remote_sha_as_negative`、`test_url_matching_configured_remote_avoids_degradation` |
| stale view 方向安全 | `ADG-S61-007` | verified | `test_stale_remote_sha_degrades_to_confirmation`、`test_tracking_ref_mismatch_degrades_to_confirmation`；`test_missing_tip_object_fails_closed` 覆盖对象缺失 fail-closed |
| sha256 零值与 tag-of-blob/tree/坏对象处理 | `ADG-S61-008` | verified | `test_sha256_zero_values_and_scan`、`test_zero_oid_length_must_match_repository_object_format`、`test_malformed_pre_push_object_id_fails_closed`、`test_annotated_tag_scans_target_commit_and_blob_tip_is_empty`、`test_missing_tip_object_fails_closed` |

### 3.2 §6.2 合法集合与 baseline

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 合法集合 = 当前完整 git config 身份 ∪ roster | `ADG-S62-001` | verified | `test_first_push_notice_and_second_scan_scope_and_baseline` 证明完整当前 config 身份合法；`test_valid_config_and_jsonl_roster_load` 与 `test_legacy_email_only_roster_matches_any_name` 覆盖 roster 侧 |
| JSONL 完整身份精确匹配；legacy email-only 兼容 | `ADG-S62-002` | verified | `test_jsonl_strict_blank_line_duplicate_entry_and_exact_matching`、`test_legacy_email_only_roster_matches_any_name` |
| roster 内身份不免 baseline | `ADG-S62-003` | verified | `test_roster_internal_author_still_hits_baseline` |
| `allow_any` 不免 baseline | `ADG-S62-004` | verified | `test_allow_any_still_enforces_baseline_and_structure` |
| 无 baseline informational notice 后放行 | `ADG-S62-005` | verified | `test_first_push_notice_and_second_scan_scope_and_baseline` 断言首次 push 提示且放行 |
| 无 baseline + 名单外作者仍确认 | `ADG-S62-006` | verified | `test_outside_roster_author_still_requires_confirmation_without_baseline` |
| baseline 取最近有效 push tip 作者集合而非 reflog 身份行 | `ADG-S62-007` | verified | `test_baseline_uses_tip_author_not_reflog_identity_line`、`test_non_push_reflog_entries_do_not_update_baseline` |
| 多 ref 同一时间戳组形成作者集合 | `ADG-S62-008` | verified | `test_baseline_multi_ref_same_timestamp_group_forms_author_set` |
| 删除/无效 tip 回退到更早有效 push 组 | `ADG-S62-009` | verified | `test_baseline_invalid_or_deleted_tip_rolls_back_to_earlier_valid_group` |
| 多 remote 隔离与 tag-only 不更新 baseline | `ADG-S62-010` | verified | `test_multi_remote_baselines_are_isolated`、`test_tag_only_push_does_not_update_branch_baseline` |

### 3.3 §6.3 结构硬错误、名单门与处置

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 约束区/legacy 块 email token 硬错误 | `ADG-S63-001` | verified | `test_constraint_email_even_when_equal_to_config_but_outside_block_is_ignored`、`test_constraint_marker_structure_errors`、`test_legacy_identity_block_outside_constraints_is_still_scanned` |
| roster 多权威或不可解析硬错误 | `ADG-S63-002` | verified | `test_config_undeclared_and_multiauthority_roster_lines_are_structural`、`test_invalid_legacy_roster_line_is_structural_error`、`test_jsonl_strict_blank_line_duplicate_entry_and_exact_matching` |
| repo-local mechanism 缺 local `user.*` 硬错误 | `ADG-S63-003` | verified | `test_repo_local_missing_and_transition_state` |
| `allow_any` 不绕过结构硬错误 | `ADG-S63-004` | verified | `test_allow_any_still_enforces_baseline_and_structure` |
| legacy/override policy 与 roster 作用域规则 | `ADG-S63-005` | verified | `test_override_policy_wins_and_multiple_policy_is_error`、`test_constraint_email_even_when_equal_to_config_but_outside_block_is_ignored` |
| 配置 schema/JSONL schema 全错误矩阵 | `ADG-S63-006` | verified | `test_config_unknown_field_and_duplicate_key_are_structural_errors`、`test_config_and_jsonl_error_matrix`、`test_strict_json_rejects_nonstandard_constants`、`test_equivalent_requires_decision_ref_and_paths_are_validated` |
| 四条人工处置闭集 | `ADG-S63-007` | verified | `test_all_four_dispositions_are_closed_set_and_interactive_reprompts` |
| `require_unify` 政策硬阻断且无事件 | `ADG-S63-008` | verified | `test_require_unify_hard_blocks_without_event` |

### 3.4 §6.4 防回泄与 confirmation event

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| human 面板与入库事件分离 | `ADG-S64-001` | verified | `test_simulated_interactive_confirmation_sanitizes_reason` 断言面板含终端细节而事件不含 |
| 事件 schema 可解析且闭集 | `ADG-S64-002` | verified | `test_config_and_event_examples_match_closed_shape`；`test_event_privacy_and_blocked_tips_omission` 校验生成事件顶层/嵌套闭集形状与时间格式；`test_agent_mediated_confirm_command_emits_sanitized_event` 覆盖 `agent-mediated` 生成路径；`test_duplicate_tip_across_refs_is_unique_for_event_schema` 覆盖 tips 唯一性前置条件 |
| 阻断路径省略 tips | `ADG-S64-003` | verified | `test_event_privacy_and_blocked_tips_omission` |
| reason 脱敏或拒绝 | `ADG-S64-004` | verified | `test_simulated_interactive_confirmation_sanitizes_reason`、`test_reason_redacts_url_and_local_path_tokens` |
| 事件不含 name/email/URL/path/commit subject | `ADG-S64-005` | verified | `test_event_privacy_and_blocked_tips_omission` 校验生成事件无身份/URL；事件字段闭集不含 path/subject/body；`test_reason_redacts_url_and_local_path_tokens` 覆盖自由文本 path/URL |
| clean pass/结构错误/`require_unify` 不输出事件 | `ADG-S64-006` | verified | `test_clean_pass_and_structural_error_emit_no_confirmation_event`、`test_require_unify_hard_blocks_without_event`、`test_no_tty_push_blocks_without_confirmation_event` |

### 3.5 接口、部署边界与证据质量

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| `mechanism.json` 静态校验与 `--version` 一致 | `ADG-INT-001` | verified | `test_mechanism_descriptor_static_contract`、`test_version_is_single_source_for_cli_and_event_example` |
| coverage boundary anchor 与固定小节存在 | `ADG-INT-002` | verified | `test_coverage_anchor_and_required_boundary_statements` |
| Python 缺失 fail-closed、解释器探测与中文输出 | `ADG-INT-003` | verified | `test_shim_missing_python_fails_closed`、`test_sh_missing_python_refuses_hook_install`；`test_first_push_notice_and_second_scan_scope_and_baseline` 在真实 hook push 中断言中文提示 |
| 隔离 git config、固定初始分支、不吞 fixture push 错误 | `ADG-TEST-001` | verified | `test_harness_isolates_git_configuration_and_initial_branch` 机器验证隔离环境变量和 `main` 初始分支；集成 push 默认 `check=True`，失败会直接使测试失败 |
| 不继承 `AUTHOR_DRIFT_GUARD_ANSWER` 绕过 | `ADG-TEST-002` | verified | `test_production_core_has_no_env_answer_bypass` |
| worktree 权威快照语义固定测试 | `ADG-TEST-003` | verified | `test_worktree_snapshot_is_authoritative`；`test_linked_worktree_core_uses_linked_snapshot_and_common_git_dir` 覆盖 linked worktree 快照与共享 git metadata |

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

## 5. 2026-12-22 本地证据记录

```text
日期：2026-12-22
commit：a0f1f70 fix: close conformance gaps in core scanning；10c4868 test: cover empty pre-push input（本报告随后单独提交）
平台 / Python / git 版本：MINGW64_NT-10.0-26300 x86_64；Python 3.14.7；git 2.56.1.windows.2；Windows PowerShell 5.1.26100.10248
命令：python -m unittest discover -s tests -v
结果：79 tests / OK / 约 69.0 秒
输出摘要：Python 核心、baseline、conformance gaps、接口 artifact、installer hotfix 全部通过；sha256 测试实际执行且通过；PowerShell installer 测试实际执行且通过
未覆盖/失败项：无失败；限制见下方残余缺口
```

### 5.1 残余缺口与不得夸大事项

1. baseline 精确粒度仍待上游澄清：当前按用户裁决实现“最近有效 push tip 作者集合”，不是协议措辞可能的“上次 push 引入的全部提交作者集合”。
2. `allow_any` / `require_unify` 作为 legacy policy 扩展仍待上游评审；实现已确保它们不跳过 baseline 或结构硬错误。
3. `confirmation_source` schema 允许 `interactive-tty` / `agent-mediated` / `test-env`；当前核心可生成前两者，`test-env` 仍只是测试隔离预留，不是生产确认路径。
4. dispatcher、versioned payload、manifest update/status、第三方 hook 迁移和完整 LF/CRLF 规范化属于 CR-0002 Slice D，不在本证据范围内。
5. 当前证据来自单机 Windows + Git Bash + PowerShell 5.1；尚无 Linux/macOS CI 矩阵。
6. 尚无 `ai-project-discovery` 固定 fixture/pin commit 的端到端 dogfooding 证据。
7. 尚无独立复审或上游 protocol-side conformance 认可。

## 6. 证据记录模板

后续每次证据回报追加一节：

```text
日期：
commit：
平台 / Python / git 版本：
命令：
结果：
输出摘要：
未覆盖/失败项：
```

## 7. 当前结论

本地实现证据已经足够进入复审：接口 artifact、Python 核心、薄 shim、installer 安全 hotfix 和 79 个隔离测试均可离线复现。但当前不能宣称 candidate conformance。下一步应先进行独立代码/证据复审与上游澄清，再决定是否把状态升级为 candidate；merge、release、issue 评论和跨仓 dogfooding 仍需单独授权。
