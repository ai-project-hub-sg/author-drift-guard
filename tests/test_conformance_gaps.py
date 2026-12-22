#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Additional contract v2 conformance gap tests."""

import json
import os
import shutil
import subprocess
import sys
import unittest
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

    def test_all_four_dispositions_are_closed_set_and_interactive_reprompts(self):
        class FakeTTY:
            def __init__(self, text):
                import io
                self.input = io.StringIO(text)
                self.output = []
            def write(self, value):
                self.output.append(value)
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
                    fake = FakeTTY("invalid\n" + choice + "\n\nconfirmed\n")
                    adg.open_tty = lambda fake=fake: fake
                    import contextlib, io
                    with contextlib.redirect_stderr(io.StringIO()):
                        disposition, reason, _ = adg.confirm_interactively(result)
                    self.assertEqual(expected, disposition)
                    self.assertEqual("confirmed", reason)
        finally:
            adg.open_tty = old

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
        write(repo / "author-drift-guard.json", "{bad json\n")
        wrong_length = "refs/heads/main %s refs/heads/main %s\n" % ("0" * 64, "a" * 64)
        proc = self.run_core_scan(repo, wrong_length)
        self.assertEqual(1, proc.returncode)
        self.assertIn("结构硬错误", proc.stderr)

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
