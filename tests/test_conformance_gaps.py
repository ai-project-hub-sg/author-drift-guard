#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Additional contract v2 conformance gap tests."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_author_drift_guard import CORE, HOOK, MECHANISM, GuardTestCase, adg, write


class ConformanceGapTests(GuardTestCase):
    def test_push_by_url_full_scan_ignores_stdin_remote_sha_as_negative(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        second = self.commit_file(repo, "f.txt", "one\ntwo\n", "two")
        url = (self.tmp / "unconfigured-remote.git").as_posix()

        proc = self.run_core_scan(repo, self.scan_input(second, first), remote=url, url=url)

        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertTrue(payload["degraded_url_push"])
        self.assertEqual(2, payload["commit_count"])

    def test_git_subprocesses_disable_lazy_fetch(self):
        completed = subprocess.CompletedProcess(["git", "--version"], 0, stdout=b"git version\n", stderr=b"")
        with mock.patch.object(adg.subprocess, "run", return_value=completed) as run:
            adg.run_git(self.tmp, ["--version"])

        env = run.call_args[1]["env"]
        self.assertEqual("1", env["GIT_NO_LAZY_FETCH"])

    def test_strict_json_rejects_nonstandard_constants(self):
        for raw in ['{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}']:
            with self.subTest(raw=raw):
                with self.assertRaises(adg.StructuralError):
                    adg.strict_json_loads(raw, "fixture")

    def test_harness_isolates_git_configuration_and_initial_branch(self):
        env = self.env()
        self.assertEqual("1", env["GIT_CONFIG_NOSYSTEM"])
        self.assertEqual(str(self.empty_gitconfig), env["GIT_CONFIG_GLOBAL"])
        self.assertEqual(str(self.home), env["HOME"])
        repo = self.init_repo("harness-meta-repo")
        branch = self.git(repo, "symbolic-ref", "--short", "HEAD").stdout.strip()
        self.assertEqual("main", branch)

    def test_reason_redacts_url_and_local_path_tokens(self):
        reason, changed = adg.sanitize_reason(
            r"see https://internal.example/x and C:\Users\bad\repo and /home/bad/repo",
            [],
        )
        self.assertTrue(changed)
        self.assertNotIn("https://internal.example/x", reason)
        self.assertNotIn(r"C:\Users\bad\repo", reason)
        self.assertNotIn("/home/bad/repo", reason)
        self.assertIn("[path-or-url-redacted]", reason)

    def test_tracking_ref_mismatch_degrades_to_confirmation(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        second = self.commit_file(repo, "f.txt", "one\ntwo\n", "two")

        correct = self.run_core_scan(repo, self.scan_input(second, first))
        correct_payload = self.scan_json(correct)
        self.assertEqual(0, correct.returncode, correct.stdout + correct.stderr)
        self.assertFalse(correct_payload["degraded_stale_view"])

        mismatched = self.run_core_scan(repo, self.scan_input(second, second))
        mismatched_payload = self.scan_json(mismatched)
        self.assertEqual(2, mismatched.returncode)
        self.assertTrue(mismatched_payload["degraded_stale_view"])

    def test_degraded_tracking_view_full_scans_instead_of_trusting_negative_refs(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        second = self.commit_file(repo, "f.txt", "one\ntwo\n", "two")
        self.git(repo, "update-ref", "refs/remotes/origin/main", second)

        proc = self.run_core_scan(repo, self.scan_input(second, first))

        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertTrue(payload["degraded_stale_view"])
        self.assertEqual(2, payload["commit_count"])

    def test_nonstandard_fetch_refspec_degrades_but_additional_refspec_does_not(self):
        repo = self.init_repo()
        self.git(repo, "remote", "add", "origin", (self.tmp / "refspec-remote.git").as_posix())
        sha = self.commit_file(repo, "f.txt", "one\n", "one")

        self.git(repo, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/custom/*")
        custom = self.run_core_scan(repo, self.scan_input(sha))
        custom_payload = self.scan_json(custom)
        self.assertEqual(2, custom.returncode)
        self.assertTrue(custom_payload["degraded_stale_view"])
        self.assertIn("refspec", "\n".join(custom_payload["notices"]))

        self.git(repo, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        self.git(repo, "config", "--add", "remote.origin.fetch", "+refs/pull/*/head:refs/remotes/origin/pr/*")
        additional = self.run_core_scan(repo, self.scan_input(sha))
        additional_payload = self.scan_json(additional)
        self.assertEqual(0, additional.returncode, additional.stdout + additional.stderr)
        self.assertFalse(additional_payload["degraded_stale_view"])

    def test_per_commit_c_and_equivalent_skip_repo_local_hard_check(self):
        for mechanism in ("per-commit-c", "equivalent"):
            with self.subTest(mechanism=mechanism):
                repo = self.init_repo("repo-" + mechanism, configure=False)
                data = self.valid_config(mechanism=mechanism)
                if mechanism == "equivalent":
                    data["decision_ref"] = "docs/GIT_GOVERNANCE.md#identity-mechanism"
                write(repo / "author-drift-guard.json", json.dumps(data, ensure_ascii=False) + "\n")
                write(repo / "governance" / "identity-roster.jsonl", self.valid_roster())
                sha = self.commit_file(
                    repo,
                    "f.txt",
                    "one\n",
                    "one",
                    author=("Laptop User", "laptop@example.com"),
                    committer=("Laptop User", "laptop@example.com"),
                )
                self.git(repo, "remote", "add", "origin", (self.tmp / ("remote-" + mechanism + ".git")).as_posix())
                proc = self.run_core_scan(repo, self.scan_input(sha))
                payload = self.scan_json(proc)
                self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
                self.assertEqual("clean", payload["status"])

    def test_constraint_email_even_when_equal_to_config_but_outside_block_is_ignored(self):
        repo = self.init_repo()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        write(
            repo / "AGENTS.md",
            "CONSTRAINTS:BEGIN\ncontact Laptop User <laptop@example.com>\nCONSTRAINTS:END\n",
        )
        blocked = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, blocked.returncode)
        self.assertIn("email", blocked.stderr)

        write(repo / "AGENTS.md", "contact Laptop User <laptop@example.com>\n")
        self.git(repo, "remote", "add", "origin", (self.tmp / "constraint-remote.git").as_posix())
        clean = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(0, clean.returncode, clean.stdout + clean.stderr)

    def test_tracked_marked_constraint_blocks_outside_agents_are_scanned(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        write(
            repo / "docs" / "GIT_GOVERNANCE.md",
            "<!-- CONSTRAINTS:BEGIN -->\ncontact Someone <someone@example.com>\n<!-- CONSTRAINTS:END -->\n",
        )
        self.git(repo, "add", "docs/GIT_GOVERNANCE.md")

        with self.assertRaises(adg.StructuralError):
            adg.load_roster_and_validate(repo, adg.ToolConfig(mode="legacy"))

    def test_untracked_or_unmarked_document_prose_is_not_scanned(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        write(
            repo / "docs" / "untracked.md",
            "<!-- CONSTRAINTS:BEGIN -->\ncontact Someone <someone@example.com>\n<!-- CONSTRAINTS:END -->\n",
        )
        write(
            repo / "docs" / "guide.md",
            "<!-- CONSTRAINTS:BEGIN -->\n<!-- CONSTRAINTS:END -->\n"
            " ordinary prose mentions someone <someone@example.com> and 允许身份：Other <other@example.com>\n",
        )
        self.git(repo, "add", "docs/guide.md")

        roster, _ = adg.load_roster_and_validate(repo, adg.ToolConfig(mode="legacy"))

        self.assertEqual(set(), roster.full_identities)
        self.assertEqual(set(), roster.email_only)

    def test_unmarked_legacy_block_in_non_agents_document_is_ignored(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        write(
            repo / "docs" / "guide.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )
        self.git(repo, "add", "docs/guide.md")

        roster, _ = adg.load_roster_and_validate(repo, adg.ToolConfig(mode="legacy"))

        self.assertEqual(set(), roster.full_identities)
        self.assertEqual(set(), roster.email_only)

    def test_legacy_nonconforming_policies_are_labelled_in_scan_notices(self):
        for policy in ("allow_any", "require_unify"):
            with self.subTest(policy=policy):
                repo = self.init_repo("repo-policy-" + policy)
                self.write_config_mode(repo, policy=policy)
                sha = self.commit_file(repo, "f.txt", "one\n", "one")
                self.git(repo, "remote", "add", "origin", (self.tmp / ("remote-policy-" + policy + ".git")).as_posix())

                proc = self.run_core_scan(repo, self.scan_input(sha))
                payload = self.scan_json(proc)

                self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
                self.assertTrue(any("legacy/non-conforming migration mode" in notice for notice in payload["notices"]))

    def test_binary_marked_file_fails_closed_instead_of_being_silent(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        (repo / "docs").mkdir(exist_ok=True)
        (repo / "docs" / "marked.bin").write_bytes(b"\xff\x00CONSTRAINTS:BEGIN\n")
        self.git(repo, "add", "docs/marked.bin")

        with self.assertRaises(adg.StructuralError):
            adg.load_roster_and_validate(repo, adg.ToolConfig(mode="legacy"))

    def test_nul_only_marked_file_is_binary_even_if_utf8_decodable(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        (repo / "docs").mkdir(exist_ok=True)
        (repo / "docs" / "marked.bin").write_bytes(
            b"CONSTRAINTS:BEGIN\n\x00safe-looking-text\nCONSTRAINTS:END\n"
        )
        self.git(repo, "add", "docs/marked.bin")

        with self.assertRaisesRegex(adg.StructuralError, "NUL"):
            adg.load_roster_and_validate(repo, adg.ToolConfig(mode="legacy"))

    def test_symlink_check_precedes_missing_file_check(self):
        repo = self.init_repo()
        original = Path.is_symlink
        try:
            Path.is_symlink = lambda path_self: path_self == repo / "AGENTS.md"
            scan = adg.scan_identity_file(repo, "AGENTS.md")
        finally:
            Path.is_symlink = original

        self.assertTrue(scan.exists)
        self.assertTrue(any("symlink" in error for error in scan.marker_errors))

    def test_tracked_agents_escape_through_parent_realpath_fails_closed(self):
        repo = self.init_repo()
        write(repo / "docs" / "AGENTS.md", "# nested agents\n")
        target = repo / "docs" / "AGENTS.md"
        original_realpath = os.path.realpath

        def fake_realpath(value):
            if os.path.normcase(str(value)) == os.path.normcase(str(target)):
                return str(self.tmp / "outside-docs" / "AGENTS.md")
            return original_realpath(value)

        with mock.patch.object(adg.os.path, "realpath", side_effect=fake_realpath):
            scan = adg.scan_identity_file(repo, "docs/AGENTS.md")

        self.assertTrue(any("跳出仓库根" in error for error in scan.marker_errors))

    def test_tty_eof_is_fail_closed_not_infinite_reprompt(self):
        class EofTTY:
            def readline(self):
                return ""

        class LineTTY:
            def readline(self):
                return "  answer  " + chr(10)

        with self.assertRaisesRegex(adg.RuntimeFailure, "tty 输入结束"):
            adg.read_tty_line(EofTTY(), "tty 输入结束，测试")
        self.assertEqual("answer", adg.read_tty_line(LineTTY(), "tty 输入结束，测试"))

    def test_open_tty_uses_split_console_streams(self):
        import io

        calls = []

        def fake_open(path, mode="r", **kwargs):
            calls.append((path, mode))
            return io.StringIO()

        with mock.patch.object(adg.os, "name", "nt"), mock.patch.object(adg, "windows_stdio_isatty", return_value=True), mock.patch("builtins.open", side_effect=fake_open):
            tty = adg.open_tty()
        self.assertEqual([("CONIN$", "r"), ("CONOUT$", "w")], calls)
        self.assertIsInstance(tty, adg.SplitTTY)
        tty.close()

        calls = []
        with mock.patch.object(adg.os, "name", "nt"), mock.patch.object(adg, "windows_stdio_isatty", return_value=False), mock.patch("builtins.open", side_effect=fake_open):
            self.assertIsNone(adg.open_tty())
        self.assertEqual([], calls)

        calls = []
        with mock.patch.object(adg.os, "name", "posix"), mock.patch("builtins.open", side_effect=fake_open):
            tty = adg.open_tty()
        self.assertEqual([("/dev/tty", "r"), ("/dev/tty", "w")], calls)
        self.assertIsInstance(tty, adg.SplitTTY)
        tty.close()

    def test_bare_repository_fails_closed_instead_of_silent_bypass(self):
        bare = self.init_remote("bare-target.git")
        sha = "a" * 40

        proc = self.run_core_scan(bare, self.scan_input(sha), remote="origin")

        self.assertEqual(1, proc.returncode)
        self.assertIn("无法定位仓库根目录", proc.stderr)
        self.assertEqual("", proc.stdout)

    def test_cli_scan_check_and_confirm_require_exact_argument_counts(self):
        import contextlib
        import io

        cases = [
            ["prog", "scan"],
            ["prog", "scan", "origin"],
            ["prog", "scan", "origin", "url", "extra"],
            ["prog", "check"],
            ["prog", "confirm", "origin", "url", "放行并留痕"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(64, adg.main(argv))

    def test_nested_tracked_agents_legacy_block_is_scanned(self):
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "one\n", "one")
        write(
            repo / "sub" / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：push 前必须统一作者\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )
        self.git(repo, "add", "sub/AGENTS.md")

        config = adg.ToolConfig(mode="legacy")
        roster, _ = adg.load_roster_and_validate(repo, config)

        self.assertIn("Desktop User <desktop@example.com>", roster.full_identities)
        self.assertEqual("sub/AGENTS.md", roster.source)
        self.assertEqual("ask_each_time", config.policy)

    def test_constraint_marker_structure_errors(self):
        repo = self.init_repo()
        cases = {
            "end without begin": "CONSTRAINTS:END\n",
            "unclosed begin": "CONSTRAINTS:BEGIN\n",
            "nested begin": "CONSTRAINTS:BEGIN\nCONSTRAINTS:BEGIN\nCONSTRAINTS:END\n",
        }
        for label, text in cases.items():
            with self.subTest(marker_error=label):
                write(repo / "AGENTS.md", text)
                scan = adg.scan_identity_file(repo, "AGENTS.md")
                self.assertTrue(scan.marker_errors, label)

    def test_constraint_marker_mentions_in_prose_and_source_strings_are_not_directives(self):
        repo = self.init_repo()
        literal_nl = chr(92) + "n"
        sample_lines = [
            "说明：`CONSTRAINTS:BEGIN/END` 只是行内示例。",
            "code = " + chr(34) + "CONSTRAINTS:BEGIN" + literal_nl + "contact Someone <someone@example.com>" + literal_nl + "CONSTRAINTS:END" + literal_nl + chr(34),
            "data = b" + chr(34) + "CONSTRAINTS:BEGIN" + literal_nl + chr(34),
        ]
        write(repo / "spec.md", chr(10).join(sample_lines) + chr(10))

        scan = adg.scan_identity_file(repo, "spec.md")

        self.assertEqual([], scan.marker_errors)
        self.assertEqual([], scan.email_violations)
        self.assertEqual(0, scan.roster_line_count)

    def test_malformed_constraint_marker_directive_line_fails_closed(self):
        repo = self.init_repo()
        cases = {
            "bare with suffix": "CONSTRAINTS:BEGIN extra" + chr(10),
            "html missing close": "<!-- CONSTRAINTS:BEGIN" + chr(10),
            "html with suffix": "<!-- CONSTRAINTS:END --> trailing" + chr(10),
        }
        for label, text in cases.items():
            with self.subTest(marker_error=label):
                write(repo / "AGENTS.md", text)
                scan = adg.scan_identity_file(repo, "AGENTS.md")
                self.assertTrue(scan.marker_errors, label)

    def test_blockquoted_constraint_markers_are_directives(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            chr(10).join([
                "> <!-- CONSTRAINTS:BEGIN -->",
                "> contact Someone <someone@example.com>",
                "> <!-- CONSTRAINTS:END -->",
            ]) + chr(10),
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual([], scan.marker_errors)
        self.assertTrue(scan.email_violations)

    def test_config_mode_agents_roster_prose_outside_legacy_block_is_ignored(self):
        repo = self.init_repo()
        self.write_config_mode(repo)
        self.git(repo, "remote", "add", "origin", (self.tmp / "ordinary-prose-remote.git").as_posix())
        write(repo / "AGENTS.md", "示例说明：允许身份：Other User <other@example.com>\n")
        sha = self.commit_file(repo, "f.txt", "one\n", "one")

        proc = self.run_core_scan(repo, self.scan_input(sha))

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        payload = self.scan_json(proc)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])

    def test_legacy_identity_block_outside_constraints_is_still_scanned(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "<!-- CONSTRAINTS:BEGIN -->\n"
            "<!-- CONSTRAINTS:END -->\n\n"
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )
        scan = adg.scan_identity_file(repo, "AGENTS.md")
        self.assertEqual(["ask_each_time"], scan.policies)
        self.assertEqual(1, scan.roster_line_count)
        self.assertIn("Desktop User <desktop@example.com>", scan.roster_full)
        self.assertEqual([], scan.email_violations)

        write(
            repo / "AGENTS.md",
            "<!-- CONSTRAINTS:BEGIN -->\n"
            "<!-- CONSTRAINTS:END -->\n\n"
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 本地提交使用 someone <someone@example.com>\n",
        )
        scan = adg.scan_identity_file(repo, "AGENTS.md")
        self.assertTrue(scan.email_violations)

    def test_legacy_identity_block_does_not_include_next_policy_after_modify_line(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 修改约定请直接编辑本行。\n"
            ">\n"
            "> ⚠️ **远端传输约定**（Remote Transport Policy）\n"
            "> 示例联系 someone <someone@example.com>\n",
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual(["ask_each_time"], scan.policies)
        self.assertEqual([], scan.email_violations)

    def test_legacy_identity_block_scope_stops_at_next_policy_heading(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            ">\n"
            "> ⚠️ **AI 署名约定**（AI Signature Policy）\n"
            "> 示例署名 someone <someone@example.com>\n",
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual(["ask_each_time"], scan.policies)
        self.assertEqual([], scan.email_violations)

    def test_marked_constraints_ai_signature_policy_is_not_identity_policy(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "<!-- CONSTRAINTS:BEGIN -->\n"
            "> ⚠️ **AI 署名约定**（AI Signature Policy）\n"
            "> 约定：每次单独询问\n"
            "> 修改约定请直接编辑本行。\n"
            ">\n"
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 修改约定请直接编辑本行。\n"
            "<!-- CONSTRAINTS:END -->\n",
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual(["ask_each_time"], scan.policies)
        self.assertEqual([], scan.policy_warnings)

    def test_marked_constraints_other_policy_exact_enum_does_not_mask_bad_identity_policy(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "<!-- CONSTRAINTS:BEGIN -->\n"
            "> ⚠️ **AI 署名约定**（AI Signature Policy）\n"
            "> 约定：每次单独询问\n"
            "> 修改约定请直接编辑本行。\n"
            ">\n"
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：本地提交身份机制为 repo-local git config\n"
            "> 修改约定请直接编辑本行。\n"
            "<!-- CONSTRAINTS:END -->\n",
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual([], scan.policies)
        self.assertEqual(1, len(scan.policy_warnings))
        self.assertIn("legacy policy 行无法精确解析", scan.policy_warnings[0])

    def test_legacy_roster_line_after_modify_line_remains_in_identity_block(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 修改约定请直接编辑本行。\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )

        scan = adg.scan_identity_file(repo, "AGENTS.md")

        self.assertEqual(["ask_each_time"], scan.policies)
        self.assertIn("Desktop User <desktop@example.com>", scan.roster_full)

    def test_unparsed_legacy_policy_line_produces_explicit_warning(self):
        repo = self.init_repo()
        self.git(repo, "remote", "add", "origin", (self.tmp / "legacy-policy-warning-remote.git").as_posix())
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问（旧写法）\n",
        )
        self.git(repo, "add", "AGENTS.md")
        sha = self.commit_file(repo, "f.txt", "one\n", "one")

        proc = self.run_core_scan(repo, self.scan_input(sha))

        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        notices = "\n".join(payload["notices"])
        self.assertIn("legacy policy 行无法精确解析", notices)
        self.assertIn("AGENTS.md", notices)

    def test_config_and_jsonl_error_matrix(self):
        repo = self.init_repo()

        def load_with(data):
            write(repo / "author-drift-guard.json", json.dumps(data, ensure_ascii=False) + "\n")
            write(repo / "governance" / "identity-roster.jsonl", self.valid_roster())
            return adg.load_config_file(repo)

        bad_configs = []
        data = self.valid_config(); data["version"] = "1"; bad_configs.append(("version string", data))
        data = self.valid_config(); data["transition_state"] = "yes"; bad_configs.append(("transition string", data))
        data = self.valid_config(); data["policy"] = "sometimes"; bad_configs.append(("bad policy", data))
        data = self.valid_config(); data["roster"]["extra"] = True; bad_configs.append(("roster unknown key", data))
        data = self.valid_config(); del data["decision_log"]["section"]; bad_configs.append(("decision missing section", data))
        data = self.valid_config(); data["roster"]["path"] = "../outside.jsonl"; bad_configs.append(("dotdot roster path", data))
        data = self.valid_config(); data["roster"]["path"] = "C:/outside.jsonl"; bad_configs.append(("drive roster path", data))
        data = self.valid_config(); data["identity_mechanism"] = "per-commit-c"; data["transition_state"] = True; bad_configs.append(("bad transition combination", data))
        for label, data in bad_configs:
            with self.subTest(config_error=label):
                with self.assertRaises(adg.StructuralError):
                    load_with(data)

        roster_path = repo / "bad.jsonl"
        meta = '{"_meta":{"format":"identity-roster","version":1,"authority":"a","mutation_policy":"m"}}\n'
        bad_rosters = {
            "missing meta": '{"name":"A","email":"a@example.com"}\n',
            "meta unknown field": '{"_meta":{"format":"identity-roster","version":1,"authority":"a","mutation_policy":"m","x":1}}\n{"name":"A","email":"a@example.com"}\n',
            "entry unknown field": meta + '{"name":"A","email":"a@example.com","x":1}\n',
            "invalid email": meta + '{"name":"A","email":"not-an-email"}\n',
            "duplicate key": meta + '{"name":"A","name":"A","email":"a@example.com"}\n',
            "non object": meta + '[]\n',
        }
        for label, text in bad_rosters.items():
            with self.subTest(jsonl_error=label):
                write(roster_path, text)
                with self.assertRaises(adg.StructuralError):
                    adg.parse_jsonl_roster(roster_path, "bad.jsonl")

    def test_decision_log_realpath_escape_is_structural_error(self):
        repo = self.init_repo()
        write(repo / "author-drift-guard.json", json.dumps(self.valid_config(), ensure_ascii=False) + chr(10))
        write(repo / "governance" / "identity-roster.jsonl", self.valid_roster())
        target = repo / "docs" / "GIT_GOVERNANCE.md"
        original_realpath = os.path.realpath

        def fake_realpath(value):
            if os.path.normcase(str(value)) == os.path.normcase(str(target)):
                return str(self.tmp / "outside-docs" / "GIT_GOVERNANCE.md")
            return original_realpath(value)

        with mock.patch.object(adg.os.path, "realpath", side_effect=fake_realpath):
            with self.assertRaisesRegex(adg.StructuralError, "跳出仓库根"):
                adg.load_config_file(repo)

    def test_all_four_dispositions_are_closed_set_and_interactive_reprompts(self):
        class FakeTTY:
            def __init__(self, text):
                import io
                self.input = io.StringIO(text)
                self.output = []
            def write(self, value):
                self.output.append(value)
            def flush(self):
                pass
            def readline(self):
                return self.input.readline()
            def close(self):
                pass

        result = adg.ScanResult(
            updates=[], refs=["refs/heads/main"], tips=["a" * 40], commit_count=1,
            authors={"Bad User <bad@example.com>": 1}, remote_name="origin", degraded_url_push=False,
            baseline_available=True, baseline_authors={"Laptop User <laptop@example.com>"},
            outside_roster=["Bad User <bad@example.com>"], baseline_mismatch=[],
            legal_identity="Laptop User <laptop@example.com>", roster=adg.Roster(),
            config=adg.ToolConfig(mode="config"), notices=[], scan_warnings=[],
        )
        old = adg.open_tty
        try:
            for choice, expected in sorted(adg.DISPOSITIONS.items()):
                with self.subTest(disposition=expected):
                    fake = FakeTTY("invalid\n" + choice + "\n\nconfirmed\ny\n")
                    adg.open_tty = lambda fake=fake: fake
                    import contextlib, io
                    with contextlib.redirect_stderr(io.StringIO()):
                        disposition, reason, _ = adg.confirm_interactively(result)
                    self.assertEqual(expected, disposition)
                    self.assertEqual("confirmed", reason)
        finally:
            adg.open_tty = old

    def test_human_panel_can_write_to_tty_and_lists_degraded_scan_authors(self):
        import io
        from collections import Counter

        result = adg.ScanResult(
            updates=[],
            refs=["refs/heads/main"],
            tips=["a" * 40],
            commit_count=1,
            authors=Counter({"Bad User <bad@example.com>": 1}),
            remote_name=None,
            degraded_url_push=True,
            baseline_available=False,
            baseline_authors=set(),
            outside_roster=[],
            baseline_mismatch=[],
            legal_identity="Laptop User <laptop@example.com>",
            roster=adg.Roster(),
            config=adg.ToolConfig(mode="config"),
            notices=[],
            scan_warnings=["push 目标无法映射到 configured remote；已降级为无 baseline + 全量扫描。"],
        )
        writer = io.StringIO()

        adg.print_human_panel(result, writer)

        panel = writer.getvalue()
        self.assertIn("Bad User <bad@example.com>", panel)
        self.assertIn("本次扫描作者", panel)

    def test_interactive_reason_preview_rejection_requires_rewrite(self):
        class FakeTTY:
            def __init__(self, text):
                import io
                self.input = io.StringIO(text)
                self.output = []
            def write(self, value):
                self.output.append(value)
            def flush(self):
                pass
            def readline(self):
                return self.input.readline()
            def close(self):
                pass

        result = adg.ScanResult(
            updates=[], refs=["refs/heads/main"], tips=["a" * 40], commit_count=1,
            authors={"Bad User <bad@example.com>": 1}, remote_name="origin", degraded_url_push=False,
            baseline_available=True, baseline_authors={"Laptop User <laptop@example.com>"},
            outside_roster=["Bad User <bad@example.com>"], baseline_mismatch=[],
            legal_identity="Laptop User <laptop@example.com>", roster=adg.Roster(),
            config=adg.ToolConfig(mode="config"), notices=[], scan_warnings=[],
        )
        fake = FakeTTY("4\nBad User 的误提交\nn\n误操作，已修正 config\ny\n")
        old = adg.open_tty
        try:
            adg.open_tty = lambda: fake
            import contextlib, io
            with contextlib.redirect_stderr(io.StringIO()):
                disposition, reason, _ = adg.confirm_interactively(result)
        finally:
            adg.open_tty = old

        self.assertEqual("本次不推", disposition)
        self.assertEqual("误操作，已修正 config", reason)
        self.assertTrue(any("已放弃该理由" in line for line in fake.output))

    def test_shim_missing_python_fails_closed(self):
        sh = shutil.which("sh") or shutil.which("bash")
        if not sh:
            self.skipTest("sh unavailable")
        payload = self.tmp / "payload"
        payload.mkdir()
        shutil.copyfile(str(HOOK), str(payload / "pre-push"))
        shutil.copyfile(str(CORE), str(payload / "author_drift_guard.py"))
        shutil.copyfile(str(MECHANISM), str(payload / "mechanism.json"))
        fakebin = self.tmp / "fakebin"
        fakebin.mkdir()
        for name in ["python3", "python", "py"]:
            script = fakebin / name
            script.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            script.chmod(0o755)
        fakepath = str(fakebin).replace("\\", "/")
        if os.name == "nt" and len(fakepath) >= 3 and fakepath[1] == ":":
            fakepath = "/" + fakepath[0].lower() + fakepath[2:]
        env = self.env()
        env["PATH"] = fakepath + ":" + env.get("PATH", "")
        proc = subprocess.run(
            [sh, str(payload / "pre-push"), "origin", "dummy"],
            input=b"",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        self.assertEqual(1, proc.returncode)
        self.assertIn("fail-closed", proc.stderr.decode("utf-8", "replace"))

    def test_sha256_zero_values_and_scan(self):
        repo = self.tmp / "repo-sha256"
        init = self.run_cmd(["git", "init", "--object-format=sha256", "--initial-branch=main", str(repo)], check=False)
        if init.returncode != 0:
            self.skipTest("git sha256 object format unavailable")
        self.git(repo, "config", "user.name", "Laptop User")
        self.git(repo, "config", "user.email", "laptop@example.com")
        self.git(repo, "config", "commit.gpgsign", "false")
        zero = "0" * 64
        write(repo / "author-drift-guard.json", "{bad json\n")
        deletion = self.run_core_scan(repo, "refs/heads/main %s refs/heads/main %s\n" % (zero, "a" * 64))
        self.assertEqual(0, deletion.returncode, deletion.stdout + deletion.stderr)
        wrong_zero = self.run_core_scan(repo, "refs/heads/main %s refs/heads/main %s\n" % ("0" * 40, "a" * 64))
        self.assertEqual(1, wrong_zero.returncode)
        self.assertIn("object id", wrong_zero.stderr)
        (repo / "author-drift-guard.json").unlink()

        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        self.assertEqual(64, len(sha))
        self.git(repo, "remote", "add", "origin", (self.tmp / "sha256-remote.git").as_posix())
        proc = self.run_core_scan(repo, self.scan_input(sha, zero))
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual(1, payload["commit_count"])

    def test_malformed_pre_push_object_id_fails_closed(self):
        repo = self.init_repo()
        bad_ids = ("z" * 40, "a" * 39, "a" * 41, ("a" * 40).upper())
        for bad in bad_ids:
            with self.subTest(bad=bad):
                proc = self.run_core_scan(repo, "refs/heads/main %s refs/heads/main %s\n" % (bad, "0" * 40))
                self.assertEqual(1, proc.returncode)
                self.assertIn("object id", proc.stderr)

    def test_zero_oid_length_must_match_repository_object_format(self):
        repo = self.init_repo()
        wrong_length = "refs/heads/main %s refs/heads/main %s\n" % ("0" * 64, "a" * 64)
        proc = self.run_core_scan(repo, wrong_length)
        self.assertEqual(1, proc.returncode)
        self.assertIn("object id", proc.stderr)
        self.assertIn("长度", proc.stderr)
        self.assertNotIn("结构硬错误", proc.stderr)

    def test_linked_worktree_core_uses_linked_snapshot_and_common_git_dir(self):
        base = self.init_repo("worktree-base")
        remote = self.init_remote("linked-remote.git")
        self.git(base, "remote", "add", "origin", remote.as_posix())
        first = self.commit_file(base, "base.txt", "base\n", "base")
        self.git(base, "push", "-u", "origin", "main")
        linked = self.tmp / "linked-worktree"
        self.git(base, "worktree", "add", "-q", "-b", "linked-check", str(linked))
        self.write_config_mode(linked, entries=[("Laptop User", "laptop@example.com")])
        sha = self.commit_file(linked, "linked.txt", "linked\n", "linked")

        proc = self.run_core_scan(linked, self.scan_input(sha, first))
        payload = self.scan_json(proc)

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual("clean", payload["status"])
        self.assertEqual(1, payload["commit_count"])
        self.assertTrue(payload["baseline_available"])

    def test_duplicate_tip_across_refs_is_unique_for_event_schema(self):
        repo = self.init_repo()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        main_input = self.scan_input(sha, local_ref="refs/heads/main", remote_ref="refs/heads/main")
        updates = adg.parse_push_updates(
            main_input
            + main_input
            + self.scan_input(sha, local_ref="refs/heads/same", remote_ref="refs/heads/same")
        )
        _, refs, event_tips = adg.collect_commit_tips(repo, updates)
        self.assertEqual([sha], event_tips)
        self.assertEqual(2, len(refs))
        self.assertEqual(len(refs), len(set(refs)))

    def test_mixed_update_and_delete_input_scans_update_without_delete_failure(self):
        repo = self.init_repo()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "remote", "add", "origin", (self.tmp / "mixed-remote.git").as_posix())
        input_text = self.scan_input(sha)
        input_text += "refs/heads/old %s refs/heads/old %s\n" % (zero, "a" * 40)
        proc = self.run_core_scan(repo, input_text)
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual(1, payload["commit_count"])
        self.assertIn("refs/heads/old", payload["refs"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
