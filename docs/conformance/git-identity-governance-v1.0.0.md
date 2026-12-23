# `git-identity-governance` v1.0.0 conformance 证据报告（self-assessed conforming / 用户复审通过）

| 字段 | 值 |
|---|---|
| 状态 | self-assessed conforming implementation / 用户最终复审已通过；merge 已授权；不代表上游或第三方认证 |
| mechanism | `author-drift-guard` `0.1.0` |
| capability | `git-identity-governance:identity_drift_enforcement` |
| profile spec sha256 | `4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c` |
| 效力 | 记录条款到测试的映射、本地证据与用户最终复审结论；不授权 release、issue 回复或跨仓操作 |

## 0. 一分钟速览

本文件记录 author-drift-guard 作为 **mechanism implementation** 的 v2 独立 conformance 证据。评价范围由 [2026-12-22 v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 固定：consumer/self-opt-in、真实项目 dogfooding、跨平台 CI、第三方审计与上游认可都不是本轮 blocker。

当前实现包含 Python 核心、薄 shim、installer 安全 hotfix、严格接口 artifact 与隔离测试。关键语义已按独立裁决修正：

1. baseline 是 reflog 辅助过滤的 local-author baseline，不是 tip 作者集合，也不把 cherry-pick/搬运来的全部作者自动白名单化；
2. 只有 `ask_each_time` 是 conforming policy；`allow_any` / `require_unify` 是明确标注的 legacy/non-conforming migration modes；
3. CONSTRAINTS email hygiene 扫描所有 tracked worktree 文件中的标记块，普通文档正文不扫；
4. confirmation reason 采用机器脱敏 + 入库前用户预览确认；
5. CR-0002 Slice D deployment reliability 不阻塞本轮 mechanism conformance。

## 1. 被评机制

- descriptor：[`mechanism.json`](../../mechanism.json)（接口说明见 [mechanism descriptor v1](../interfaces/mechanism-descriptor-v1.md)）
- 配置接口：[`author-drift-guard.json` v1](../interfaces/author-drift-guard-config-v1.md)
- roster 接口：[`identity-roster-jsonl-v1`](../interfaces/identity-roster-jsonl-v1.md)
- confirmation event 接口：[`confirmation-event-v1`](../interfaces/confirmation-event-v1.md)
- coverage boundary：[`README.md#coverage-boundary`](../../README.md#coverage-boundary)
- 独立裁决记录：[2026-12-22 v2 independent conformance decisions](../decisions/2026-12-22-v2-independent-conformance-decisions.md)

## 2. 当前证据状态

| 类别 | 状态 | 说明 |
|---|---|---|
| mechanism descriptor | verified-local | `mechanism.json` 静态校验、carrier 路径和 `--version` 单一来源测试通过 |
| config schema | verified-local | v1 文档、JSON Schema、示例、闭集/重复键/非法常量/路径错误矩阵测试通过 |
| roster schema | verified-local | v1 文档、line schema、示例/fixture、JSONL 错误矩阵和精确匹配测试通过 |
| confirmation event schema | verified-local | v1 文档、JSON Schema、示例、生成事件闭集形状、tips 省略、`baseline_ambiguous` 必填字段、reason 预览与隐私测试通过 |
| §6 core behavior | verified-local | Python 核心与薄 shim 已实现；条款映射见 §3 |
| tests | verified-local | 113 个隔离合成测试通过；证据记录见 §5 |
| independent adjudication | decided | baseline、policy、constraint scope、reason preview、证据门槛与 CR-0002 边界均已由用户裁决 |
| final human review | passed | 用户已于 2026-12-23 明确最终复审通过，并授权更新状态与 squash merge PR #5 |

## 3. 条款到测试映射

状态取值：`implemented`（本地可运行）、`verified`（本地自动证据已记录）、`missing`（无覆盖）。这里的 `verified` 只表示本仓库本地测试证据，不表示协议侧或第三方审计已认可。

### 3.1 §6.1 触发与扫描范围

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| 多 remote/分支/tag/首发/强推/删除 ref 触发语义 | `ADG-S61-001` | verified | `test_first_push_notice_and_second_scan_scope_and_baseline`、`test_force_push_rewritten_tip_scans_replacement_commit`、`test_multi_ref_scan_union_counts_distinct_commits`、`test_multi_remote_baselines_are_isolated`、`test_tag_only_push_does_not_update_branch_baseline`、`test_annotated_tag_scans_target_commit_and_blob_tip_is_empty`、`test_deletion_only_bypasses_even_broken_config`、`test_mixed_update_and_delete_input_scans_update_without_delete_failure` |
| 新引入提交按目标 remote-tracking view 计算 | `ADG-S61-002` | verified | `test_remote_tracking_view_excludes_commits_already_on_other_origin_ref`；`test_first_push_notice_and_second_scan_scope_and_baseline` 复核第二次只扫新提交 |
| 只检查 author，不检查 committer | `ADG-S61-003` | verified | `test_committer_drift_is_not_reported` |
| deletion-only/空输入先退出，不做结构检查 | `ADG-S61-004` | verified | `test_deletion_only_bypasses_even_broken_config` 同测 deletion-only 与空 stdin；`test_zero_oid_length_must_match_repository_object_format` 防 wrong-length zero 被误判删除 |
| 多 ref 并集去重 | `ADG-S61-005` | verified | `test_multi_ref_scan_union_counts_distinct_commits` |
| push by URL/path 降级确认 | `ADG-S61-006` | verified | `test_push_by_url_degrades_to_confirmation_even_when_author_legal`、`test_push_by_url_full_scan_ignores_stdin_remote_sha_as_negative`、`test_url_matching_configured_remote_avoids_degradation` |
| stale/unsupported remote-tracking view 方向安全 | `ADG-S61-007` | verified | `test_stale_remote_sha_degrades_to_confirmation`、`test_tracking_ref_mismatch_degrades_to_confirmation`、`test_nonstandard_fetch_refspec_degrades_but_additional_refspec_does_not`、`test_pushurl_mismatch_degrades_even_when_author_matches_baseline`、`test_degraded_tracking_view_full_scans_instead_of_trusting_negative_refs`；`test_missing_tip_object_fails_closed` 覆盖对象缺失 fail-closed |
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
| baseline 重建上次 push 新引入作者，并只保留与 reflog writer 精确匹配的 local author | `ADG-S62-007` | verified | `test_baseline_uses_introduced_author_matching_writer_not_tip`、`test_non_push_reflog_entries_do_not_update_baseline` |
| foreign/cherry-picked author 不进入 baseline；无匹配或 writer 冲突时 ambiguous/confirmation | `ADG-S62-008` | verified | `test_foreign_only_introduced_push_is_ambiguous_not_baseline`、`test_same_timestamp_conflicting_writers_are_ambiguous`、`test_malformed_reflog_line_makes_baseline_ambiguous_instead_of_silent_rollback`、`test_missing_reflog_for_existing_remote_ref_makes_baseline_ambiguous`、`test_reflog_timestamp_regression_makes_baseline_ambiguous`、`test_same_timestamp_repeated_push_entries_for_same_ref_are_ambiguous` |
| 新分支不得把已在其他 remote ref 存在的历史当作新引入 | `ADG-S62-009` | verified | `test_new_branch_does_not_import_existing_main_history_into_baseline` |
| 多 ref 同一时间戳组按 writer 过滤 | `ADG-S62-010` | verified | `test_baseline_multi_ref_same_timestamp_group_keeps_only_writer_matching_author` |
| 删除/无效 tip 回退到更早有效 introducing push 组 | `ADG-S62-011` | verified | `test_baseline_invalid_or_deleted_tip_rolls_back_to_earlier_valid_group`、`test_noop_push_group_rolls_back_to_earlier_introducing_push` |
| 多 remote 隔离与 tag-only 不更新 baseline | `ADG-S62-012` | verified | `test_multi_remote_baselines_are_isolated`、`test_tag_only_push_does_not_update_branch_baseline` |

### 3.3 §6.3 结构硬错误、名单门与处置

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| CONSTRAINTS 标记块 email token 硬错误 | `ADG-S63-001` | verified | `test_constraint_email_even_when_equal_to_config_but_outside_block_is_ignored`、`test_constraint_marker_structure_errors`、`test_tracked_marked_constraint_blocks_outside_agents_are_scanned`、`test_malformed_constraint_marker_directive_line_fails_closed` |
| 扫描所有 tracked CONSTRAINTS 标记块；普通正文、untracked 文件和非 AGENTS 无标记 legacy 块不扫 | `ADG-S63-002` | verified | `test_untracked_or_unmarked_document_prose_is_not_scanned`、`test_unmarked_legacy_block_in_non_agents_document_is_ignored`、`test_config_mode_agents_roster_prose_outside_legacy_block_is_ignored`、`test_nested_tracked_agents_legacy_block_is_scanned`、`test_constraint_marker_mentions_in_prose_and_source_strings_are_not_directives`、`test_blockquoted_constraint_markers_are_directives` |
| 二进制/不可读标记文件 fail-closed | `ADG-S63-003` | verified | `test_binary_marked_file_fails_closed_instead_of_being_silent`、`test_nul_only_marked_file_is_binary_even_if_utf8_decodable`、`test_symlink_check_precedes_missing_file_check`、`test_tracked_agents_escape_through_parent_realpath_fails_closed` |
| roster 多权威或不可解析硬错误 | `ADG-S63-004` | verified | `test_config_undeclared_and_multiauthority_roster_lines_are_structural`、`test_invalid_legacy_roster_line_is_structural_error`、`test_jsonl_strict_blank_line_duplicate_entry_and_exact_matching` |
| repo-local mechanism 缺 local `user.*` 硬错误 | `ADG-S63-005` | verified | `test_repo_local_missing_and_transition_state` |
| `allow_any` 不绕过结构硬错误 | `ADG-S63-006` | verified | `test_allow_any_still_enforces_baseline_and_structure` |
| legacy/override policy 与 roster 作用域规则 | `ADG-S63-007` | verified | `test_override_policy_wins_and_multiple_policy_is_error`、`test_nested_tracked_agents_legacy_block_is_scanned`（nested 参与 roster/email hygiene 但不构成项目级 policy 权威）、`test_constraint_email_even_when_equal_to_config_but_outside_block_is_ignored` |
| 配置 schema/JSONL schema 全错误矩阵 | `ADG-S63-008` | verified | `test_config_unknown_field_and_duplicate_key_are_structural_errors`、`test_config_and_jsonl_error_matrix`、`test_strict_json_rejects_nonstandard_constants`、`test_equivalent_requires_decision_ref_and_paths_are_validated`、`test_decision_log_realpath_escape_is_structural_error` |
| 四条人工处置闭集 | `ADG-S63-009` | verified | `test_all_four_dispositions_are_closed_set_and_interactive_reprompts`；`test_open_tty_uses_split_console_streams` 覆盖 Windows/POSIX 控制台分别以读/写流打开、Windows stdio 无终端特征时保守判定无 tty，避免 `r+` 在非 seekable console 上失效或隐藏 console 造成挂起；`test_tty_eof_is_fail_closed_not_infinite_reprompt` 覆盖 EOF fail-closed |
| `require_unify` 政策硬阻断且无事件，且不作为 conforming policy 宣传 | `ADG-S63-010` | verified | `test_require_unify_hard_blocks_without_event`、`test_legacy_nonconforming_policies_are_labelled_in_scan_notices` |
| `allow_any`/`require_unify` 明确标注为 legacy/non-conforming migration modes | `ADG-S63-011` | verified | `test_legacy_nonconforming_policies_are_labelled_in_scan_notices` |
| 确认结果与理由可记录到事先声明的 decision_log 位置 | `ADG-S63-012` | verified | `test_agent_mediated_confirm_command_emits_sanitized_event` 断言配置模式输出 `decision_log.path` / `section` 目标提示；事件 JSON 字段闭集由 `test_event_privacy_and_blocked_tips_omission` 与 `test_config_and_event_examples_match_closed_shape` 验证 |

### 3.4 §6.4 防回泄与 confirmation event

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| human 面板与入库事件分离 | `ADG-S64-001` | verified | `test_simulated_interactive_confirmation_sanitizes_reason` 断言面板含终端细节而事件不含；`test_human_panel_can_write_to_tty_and_lists_degraded_scan_authors` 覆盖面板直接写 tty 且 degraded 全量扫描作者可见 |
| 事件 schema 可解析且闭集 | `ADG-S64-002` | verified | `test_config_and_event_examples_match_closed_shape`；`test_event_privacy_and_blocked_tips_omission` 校验生成事件顶层/嵌套闭集形状与时间格式；`test_agent_mediated_confirm_command_emits_sanitized_event` 覆盖 `agent-mediated` 生成路径；`test_duplicate_tip_across_refs_is_unique_for_event_schema` 覆盖 tips 唯一性前置条件 |
| 阻断路径省略 tips | `ADG-S64-003` | verified | `test_event_privacy_and_blocked_tips_omission` |
| reason 机器脱敏 + interactive 入库前预览确认 | `ADG-S64-004` | verified | `test_simulated_interactive_confirmation_sanitizes_reason`、`test_interactive_reason_preview_rejection_requires_rewrite`、`test_reason_redacts_url_and_local_path_tokens` |
| 事件不含 name/email/URL/path/commit subject | `ADG-S64-005` | verified | `test_event_privacy_and_blocked_tips_omission` 校验生成事件无身份/URL；事件字段闭集不含 path/subject/body；`test_reason_redacts_url_and_local_path_tokens` 覆盖自由文本 path/URL |
| clean pass/结构错误/`require_unify` 不输出事件 | `ADG-S64-006` | verified | `test_clean_pass_and_structural_error_emit_no_confirmation_event`、`test_require_unify_hard_blocks_without_event`、`test_no_tty_push_blocks_without_confirmation_event` |
| decision_log 可机器区分“无 baseline 证据”和“证据存在但 ambiguous” | `ADG-S64-007` | verified | `test_confirmation_event_marks_ambiguous_baseline` 覆盖 `baseline_available=false` + `baseline_ambiguous=true` 事件；`test_event_privacy_and_blocked_tips_omission` 覆盖非 ambiguous 必填 false；`test_config_and_event_examples_match_closed_shape` 校验示例/字段闭集 |

### 3.5 接口、部署边界与证据质量

| 要求 | 测试 ID | 状态 | 证据 |
|---|---|---|---|
| `mechanism.json` 静态校验、`--version` 一致、agent 按真实 git hooks 路径定位核心 | `ADG-INT-001` | verified | `test_mechanism_descriptor_static_contract`、`test_version_is_single_source_for_cli_and_event_example`、`test_skill_uses_git_path_to_locate_installed_core` |
| coverage boundary anchor 与固定小节存在，bare repository 不静默绕过 | `ADG-INT-002` | verified | `test_coverage_anchor_and_required_boundary_statements`、`test_bare_repository_fails_closed_instead_of_silent_bypass` |
| Python 缺失 fail-closed、解释器探测与中文输出 | `ADG-INT-003` | verified | `test_shim_missing_python_fails_closed`、`test_sh_missing_python_refuses_hook_install`；`test_first_push_notice_and_second_scan_scope_and_baseline` 在真实 hook push 中断言中文提示 |
| 核心 git 查询禁用 partial-clone lazy fetch，不隐式联网 | `ADG-INT-004` | verified | `test_git_subprocesses_disable_lazy_fetch` |
| 隔离 git config、固定初始分支、不吞 fixture push 错误 | `ADG-TEST-001` | verified | `test_harness_isolates_git_configuration_and_initial_branch` 机器验证隔离环境变量和 `main` 初始分支；集成 push 默认 `check=True`，失败会直接使测试失败 |
| 不继承 `AUTHOR_DRIFT_GUARD_ANSWER` 绕过 | `ADG-TEST-002` | verified | `test_production_core_has_no_env_answer_bypass` |
| worktree 权威快照语义固定测试 | `ADG-TEST-003` | verified | `test_worktree_snapshot_is_authoritative`；`test_linked_worktree_core_uses_linked_snapshot_and_common_git_dir` 覆盖 linked worktree 快照与共享 git metadata |

## 4. coverage boundary 固定声明

最终报告必须保留以下声明，不得夸大能力：

1. 只有安装了 hook 的仓库与机器才有 git 强制层；agent skill 层不是机器保证。当前实现以非 bare worktree 为部署模型；bare repository 没有 worktree 配置/roster/约束区快照，核心会 fail-closed。
2. `git push --no-verify`、修改 `core.hooksPath`、删除 hook、GitHub 网页端操作、其他机器 push、GUI/libgit2 不执行 hook 的客户端都不在覆盖范围内。
3. baseline 来自本机 reflog，不能表示其他机器或其他用户的 push 历史。
4. git config 与 author 字段都是自称；roster + baseline 只能检测有本机连续性证据的漂移，不能证明物理设备或认证作者。
5. baseline 只保留与上次 push 本地 reflog writer 精确匹配的新引入 commit author；foreign/cherry-picked author 不会因被搬运进入 baseline。无匹配或证据不可靠时会带来更多人工确认，这是有意的安全方向。
6. 笔记本误配为台式机 roster 内身份时，只有 baseline 仍指向笔记本身份才会触发确认；baseline 不可用、 ambiguous 后已被接受，或有效 baseline 已更新后无法可靠识别。
7. roster 合法性不等于 per-device authorization；严格设备绑定需要 commit signing、server-side pre-receive/CI 或平台权限机制。
8. reflog 过期/gc、`core.logAllRefUpdates=false` 或首次推送时 baseline 不可用；reflog 读取失败、存在不可解析行或时间戳倒退时按 ambiguous/confirmation 处理；reflog 无 push transaction id，同一秒内独立 push 可能被合并为一个 baseline 时间戳组，单个跨秒 push 也可能被拆组。
9. remote-tracking view 陈旧、目标 remote 缺少标准 branch tracking refspec，或 push/fetch URL 无法证明同一目标时，不再信任 remote-tracking negative refs；按全量扫描降级为一次人为确认，此时 commit count 是保守扫描集大小，不保证等于实际新引入数。
10. push by URL/path 无法映射 remote 时按无 baseline + 全量扫描降级为一次人为确认。
11. 删除 ref 不触发；tag-only push 不更新 baseline。
12. 配置/roster 权威快照来自 hook 执行时当前 worktree；未提交修改会影响判定，hook 不验证这些修改是否包含在待推 commit 中。
13. `AGENTS.md` 是稳定规则入口；contract v2 配置模式推荐机器可读 roster 文件，`agents-md-legacy-lines` 仅是迁移兼容格式。
14. CONSTRAINTS 标记行必须是独立指令行（可选 Markdown 引用前缀，裸指令或完整 HTML 注释）；行内提及和代码字符串转义示例不算标记，形态接近但无法完整解析的指令行 fail-closed。独立指令行即使出现在文档示例/fenced code 中也会被当作标记。
15. Python 3 是硬依赖；安装期应预检，运行时缺失会 fail-closed 并阻断 push。Windows native Python 只有在 stdout/stderr 呈现真实终端特征时才使用 `CONIN$/CONOUT$`；mintty、输出被捕获或无控制台环境可能被保守视为无 tty 并阻断。
16. 生产 hook 不提供 `AUTHOR_DRIFT_GUARD_ANSWER` 类环境变量自动应答面。
17. `allow_any` 只豁免名单门，不豁免 baseline 门与结构硬错误；`allow_any` 与 `require_unify` 都是 legacy/non-conforming migration modes，唯一 conforming policy 是 `ask_each_time`。
18. `require_unify` 硬阻断不是设备绑定，也不能冒充 §6.3 默认“暂停 + 人为确认”行为。
19. 本工具不是 server-side enforcement。

## 5. 2026-12-23 本地证据记录

```text
日期：2026-12-23
commit：本报告所在提交（测试在提交前工作区执行；提交后可用该提交 tree 离线复现）
平台 / Python / git 版本：MINGW64_NT-10.0-26300 x86_64；Python 3.14.7；git 2.56.1.windows.2；Windows PowerShell 5.1.26100.10248
命令：python -m unittest discover -s tests -v
结果：113 tests / OK / 78.885s
输出摘要：Python 核心、reflog-assisted baseline、constraint scan scope、worktree realpath escape、reason preview、Windows/POSIX tty 边界、pushurl/refspec 降级、degraded view 全量扫描防 under-scan、CONSTRAINTS 独立指令行词法边界、bare repository fail-closed、lazy-fetch 禁止、接口 artifact、installer hotfix 全部通过；sha256 测试实际执行且通过；PowerShell installer 测试实际执行且通过
未覆盖/失败项：无失败；限制见下方残余缺口
```

### 5.1 残余缺口与不得夸大事项

1. 当前状态是本项目独立判定的 self-assessed conforming implementation；它不代表上游协议侧认证、第三方审计或 stable release。
2. `confirmation_source` schema 允许 `interactive-tty` / `agent-mediated` / `test-env`；当前核心可生成前两者，`test-env` 仍只是测试隔离预留，不是生产确认路径。
3. dispatcher、versioned payload、manifest update/status、第三方 hook 迁移和完整 LF/CRLF 规范化属于 CR-0002 Slice D，不是本轮 mechanism conformance blocker。
4. 当前证据来自单机 Windows + Git Bash + PowerShell 5.1；Linux/macOS CI matrix 是后续 hardening，不是本轮 blocker。
5. 尚无 `ai-project-discovery` 固定 fixture/pin commit 的端到端 dogfooding；consumer integration 后续另开 issue/CR。
6. 尚无第三方独立审计或上游 protocol-side 认可；按 V2-E1，它们不是本项目独立判定的前置条件。
7. reflog 工程限制无法完全消除：无 transaction id、可能 gc/缺失、linked worktree 共享 metadata；同一秒独立 push 可能合并、跨秒单 push 可能拆组；已删除 ref 的历史状态可能不再可见，重建只能是尽力而为。不可靠时只能增加确认，不能假装精确。
8. 事件 schema 按已批准 D16 记录 refs，且 `放行并留痕` 路径记录 tips；本报告把这些字段视为范围元数据而不是 author identity details。ref 名仍可能含人名或私有上下文，若未来上游/consumer 对 §6.4 采用更严格解释，需要通过接口 revision 收敛字段。
9. scan JSON 与 confirmation event 均能区分 `baseline_ambiguous`；事件只记录机器可读 boolean，不记录 reflog writer、作者身份、malformed 行内容或具体 ambiguity 原因。具体原因仍只呈现在 human panel/scan 输出，供本地判断，不进入 decision_log。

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

按 V2-S1/V2-E1 的独立演进边界，本地 mechanism implementation 已具备条款级证据并经用户最终复审通过：接口 artifact、Python 核心、薄 shim、installer 安全 hotfix 和 113 个隔离测试均可离线复现。上游澄清不再是 blocker；若未来上游或 consumer 协同语义与本地裁决冲突，另开 issue/CR 处理。

因此，本项目将 author-drift-guard `0.1.0` 记录为 `git-identity-governance:identity_drift_enforcement` 的 **self-assessed conforming implementation**。这不是上游协议侧认证、第三方审计或 stable release；release、issue 评论和跨仓 dogfooding 仍需单独授权。
