#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Isolated synthetic tests for author-drift-guard.

Run with: python tests/test_author_drift_guard.py
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "hooks" / "author_drift_guard.py"
HOOK = ROOT / "hooks" / "pre-push"
MECHANISM = ROOT / "mechanism.json"

spec = importlib.util.spec_from_file_location("author_drift_guard", str(CORE))
adg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adg)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


class GuardTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="adg-test-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.empty_gitconfig = self.tmp / "empty-gitconfig"
        self.empty_gitconfig.write_text("", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def env(self, extra=None):
        env = os.environ.copy()
        env.update(
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": str(self.empty_gitconfig),
                "HOME": str(self.home),
                "USERPROFILE": str(self.home),
                "GIT_AUTHOR_NAME": "",
                "GIT_AUTHOR_EMAIL": "",
                "GIT_COMMITTER_NAME": "",
                "GIT_COMMITTER_EMAIL": "",
            }
        )
        # Empty values are intentional in a few commit helpers, but they must not
        # leak into ordinary git commands as authoritative identity.
        if extra is None:
            for key in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
                env.pop(key, None)
        else:
            env.update(extra)
            for key, value in list(env.items()):
                if key.startswith("GIT_") and value == "":
                    env.pop(key, None)
        return env

    def run_cmd(self, args, cwd=None, input_text=None, check=True, extra_env=None, detached=False):
        process_kwargs = {}
        if detached:
            if os.name == "nt":
                process_kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
            else:
                process_kwargs["start_new_session"] = True
        proc = subprocess.run(
            [str(a) for a in args],
            cwd=str(cwd) if cwd else None,
            input=input_text.encode("utf-8") if isinstance(input_text, str) else input_text,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env(extra_env),
            **process_kwargs
        )
        proc.stdout = proc.stdout.decode("utf-8", "replace") if proc.stdout is not None else ""
        proc.stderr = proc.stderr.decode("utf-8", "replace") if proc.stderr is not None else ""
        if check and proc.returncode != 0:
            raise AssertionError(
                "command failed: %s\nrc=%s\nstdout=%s\nstderr=%s" % (args, proc.returncode, proc.stdout, proc.stderr)
            )
        return proc

    def git(self, repo, *args, **kwargs):
        return self.run_cmd(["git"] + list(args), cwd=repo, **kwargs)

    def init_repo(self, name="repo", configure=True):
        repo = self.tmp / name
        self.run_cmd(["git", "init", "--initial-branch=main", str(repo)])
        if configure:
            self.git(repo, "config", "user.name", "Laptop User")
            self.git(repo, "config", "user.email", "laptop@example.com")
            self.git(repo, "config", "commit.gpgsign", "false")
        return repo

    def init_remote(self, name="remote.git"):
        remote = self.tmp / name
        self.run_cmd(["git", "init", "--bare", "--initial-branch=main", str(remote)])
        return remote

    def commit_file(self, repo, filename, content, message, author=None, committer=None):
        write(repo / filename, content)
        self.git(repo, "add", filename)
        extra = {}
        if author:
            extra["GIT_AUTHOR_NAME"], extra["GIT_AUTHOR_EMAIL"] = author
        if committer:
            extra["GIT_COMMITTER_NAME"], extra["GIT_COMMITTER_EMAIL"] = committer
        self.git(repo, "commit", "-m", message, extra_env=extra)
        return self.git(repo, "rev-parse", "HEAD").stdout.strip()

    def install_hook(self, repo):
        hooks = repo / ".git" / "hooks"
        shutil.copyfile(str(HOOK), str(hooks / "pre-push"))
        shutil.copyfile(str(CORE), str(hooks / "author_drift_guard.py"))
        shutil.copyfile(str(MECHANISM), str(hooks / "mechanism.json"))
        os.chmod(str(hooks / "pre-push"), 0o755)

    def repo_with_remote(self):
        remote = self.init_remote()
        repo = self.init_repo()
        self.install_hook(repo)
        self.git(repo, "remote", "add", "origin", remote.as_posix())
        return repo, remote

    def scan_input(self, local_sha, remote_sha=None, local_ref="refs/heads/main", remote_ref="refs/heads/main"):
        remote_sha = remote_sha or "0" * 40
        return "%s %s %s %s\n" % (local_ref, local_sha, remote_ref, remote_sha)

    def run_core_scan(self, repo, input_text, remote="origin", url=""):
        return self.run_cmd(
            [sys.executable, str(CORE), "scan", remote, url],
            cwd=repo,
            input_text=input_text,
            check=False,
        )

    def run_core_check(self, repo, input_text, remote="origin", url=""):
        return self.run_cmd(
            [sys.executable, str(CORE), "check", remote, url],
            cwd=repo,
            input_text=input_text,
            check=False,
        )

    def run_core_confirm(self, repo, input_text, disposition, reason, remote="origin", url=""):
        return self.run_cmd(
            [sys.executable, str(CORE), "confirm", remote, url, disposition, reason],
            cwd=repo,
            input_text=input_text,
            check=False,
        )

    def scan_json(self, proc):
        self.assertEqual("", proc.stderr, "scan stderr should be empty")
        return json.loads(proc.stdout)

    def valid_config(self, policy="ask_each_time", mechanism="repo-local-config", transition=False):
        return {
            "version": 1,
            "identity_mechanism": mechanism,
            "transition_state": transition,
            "policy": policy,
            "roster": {"format": "identity-roster-jsonl-v1", "path": "governance/identity-roster.jsonl"},
            "decision_log": {"path": "docs/GIT_GOVERNANCE.md", "section": "变更日志"},
        }

    def valid_roster(self, entries=None):
        entries = entries or [("Laptop User", "laptop@example.com")]
        lines = [
            json.dumps(
                {
                    "_meta": {
                        "format": "identity-roster",
                        "version": 1,
                        "authority": "fixture authority",
                        "mutation_policy": "fixture mutation policy",
                    }
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        ]
        for name, email in entries:
            lines.append(json.dumps({"name": name, "email": email}, ensure_ascii=False, separators=(",", ":")))
        return "\n".join(lines) + "\n"

    def write_config_mode(self, repo, policy="ask_each_time", entries=None, mechanism="repo-local-config", transition=False):
        write(repo / "author-drift-guard.json", json.dumps(self.valid_config(policy, mechanism, transition), ensure_ascii=False, indent=2) + "\n")
        write(repo / "governance" / "identity-roster.jsonl", self.valid_roster(entries))


class InterfaceUnitTests(GuardTestCase):
    def test_valid_config_and_jsonl_roster_load(self):
        repo = self.init_repo()
        self.write_config_mode(repo)
        cfg = adg.load_config_file(repo)
        roster, notices = adg.load_roster_and_validate(repo, cfg)
        self.assertEqual("config", cfg.mode)
        self.assertEqual("ask_each_time", cfg.policy)
        self.assertIn("Laptop User <laptop@example.com>", roster.full_identities)
        self.assertEqual([], notices)

    def test_config_unknown_field_and_duplicate_key_are_structural_errors(self):
        repo = self.init_repo()
        data = self.valid_config()
        data["unexpected"] = True
        write(repo / "author-drift-guard.json", json.dumps(data) + "\n")
        write(repo / "governance" / "identity-roster.jsonl", self.valid_roster())
        with self.assertRaises(adg.StructuralError):
            adg.load_config_file(repo)

        write(
            repo / "author-drift-guard.json",
            '{"version":1,"version":1,"identity_mechanism":"repo-local-config","decision_log":{"path":"docs/GIT_GOVERNANCE.md","section":"变更日志"}}\n',
        )
        with self.assertRaises(adg.StructuralError):
            adg.load_config_file(repo)

    def test_jsonl_strict_blank_line_duplicate_entry_and_exact_matching(self):
        repo = self.init_repo()
        path = repo / "roster.jsonl"
        write(path, self.valid_roster() + "\n")
        with self.assertRaises(adg.StructuralError):
            adg.parse_jsonl_roster(path, "roster.jsonl")

        write(
            path,
            self.valid_roster([("Laptop User", "laptop@example.com"), ("Laptop User", "laptop@example.com")]),
        )
        with self.assertRaises(adg.StructuralError):
            adg.parse_jsonl_roster(path, "roster.jsonl")

        write(path, self.valid_roster())
        roster = adg.parse_jsonl_roster(path, "roster.jsonl")
        self.assertTrue(roster.contains("Laptop User <laptop@example.com>"))
        self.assertFalse(roster.contains("Laptop User <Laptop@example.com>"))
        self.assertFalse(roster.contains("Laptop  User <laptop@example.com>"))

    def test_event_privacy_and_blocked_tips_omission(self):
        result = adg.ScanResult(
            updates=[],
            refs=["refs/heads/main"],
            tips=["a" * 40],
            commit_count=2,
            authors={"Bad User <bad@example.com>": 1, "Laptop User <laptop@example.com>": 1},
            remote_name="origin",
            degraded_url_push=False,
            baseline_available=True,
            baseline_authors={"Laptop User <laptop@example.com>"},
            outside_roster=["Bad User <bad@example.com>"],
            baseline_mismatch=["Bad User <bad@example.com>"],
            legal_identity="Laptop User <laptop@example.com>",
            roster=adg.Roster(),
            config=adg.ToolConfig(mode="config"),
            notices=[],
            scan_warnings=[],
        )
        reason, changed = adg.sanitize_reason(
            "确认 Bad User <bad@example.com> 是误操作，邮箱 bad@example.com 不再使用",
            result.outside_roster,
        )
        self.assertTrue(changed)
        self.assertNotIn("bad@example.com", reason)
        self.assertNotIn("Bad User", reason)
        blocked = adg.make_event(
            result,
            adg.Mechanism("author-drift-guard", "0.1.0"),
            "本次不推",
            "确认 Laptop User <laptop@example.com> 与 Bad User <bad@example.com> 的来源",
            False,
        )
        self.assertTrue(blocked["reason_sanitized"])
        self.assertFalse(blocked["commit_scope"]["tips_included"])
        self.assertNotIn("tips", blocked["commit_scope"])
        encoded = json.dumps(blocked, ensure_ascii=False)
        self.assertNotIn("bad@example.com", encoded)
        self.assertNotIn("Bad User", encoded)
        self.assertNotIn("Laptop User", encoded)
        self.assertNotIn("laptop@example.com", encoded)
        allowed = adg.make_event(result, adg.Mechanism("author-drift-guard", "0.1.0"), "放行并留痕", "确认", False)
        self.assertTrue(allowed["commit_scope"]["tips_included"])
        self.assertEqual(["a" * 40], allowed["commit_scope"]["tips"])

        required = {
            "schema", "version", "mechanism", "occurred_at", "remote", "refs", "commit_scope",
            "finding_counts", "baseline_available", "baseline_ambiguous", "disposition", "reason", "reason_sanitized", "confirmation_source",
        }
        self.assertEqual(required, set(allowed))
        self.assertEqual({"id", "version"}, set(allowed["mechanism"]))
        self.assertEqual({"outside_roster", "baseline_mismatch"}, set(allowed["finding_counts"]))
        self.assertRegex(allowed["occurred_at"], r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
        self.assertEqual("interactive-tty", allowed["confirmation_source"])
        self.assertFalse(allowed["baseline_ambiguous"])
        self.assertEqual({"name": "origin"}, allowed["remote"])
        self.assertNotIn("url", json.dumps(allowed, ensure_ascii=False).lower())
        self.assertNotIn("example.com/", json.dumps(allowed, ensure_ascii=False).lower())


    def test_simulated_interactive_confirmation_sanitizes_reason(self):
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
            updates=[],
            refs=["refs/heads/main"],
            tips=["a" * 40],
            commit_count=1,
            authors={"Bad User <bad@example.com>": 1},
            remote_name="origin",
            degraded_url_push=False,
            baseline_available=True,
            baseline_authors={"Laptop User <laptop@example.com>"},
            outside_roster=["Bad User <bad@example.com>"],
            baseline_mismatch=[],
            legal_identity="Laptop User <laptop@example.com>",
            roster=adg.Roster(),
            config=adg.ToolConfig(mode="config"),
            notices=[],
            scan_warnings=[],
        )
        fake = FakeTTY("4\n确认 Bad User <bad@example.com> 是误提交\ny\n")
        old = adg.open_tty
        try:
            adg.open_tty = lambda: fake
            disposition, reason, changed = adg.confirm_interactively(result)
        finally:
            adg.open_tty = old
        self.assertEqual("本次不推", disposition)
        self.assertTrue(changed)
        self.assertNotIn("bad@example.com", reason)
        self.assertNotIn("Bad User", reason)
        self.assertTrue(any("将写入 event 的脱敏理由" in line for line in fake.output))
        panel = "".join(fake.output)
        self.assertIn("Bad User <bad@example.com>", panel)
        self.assertIn("不要原样复制进 decision_log", panel)
        event = adg.make_event(result, adg.Mechanism("author-drift-guard", "0.1.0"), disposition, reason, changed)
        encoded_event = json.dumps(event, ensure_ascii=False)
        self.assertNotIn("Bad User", encoded_event)
        self.assertNotIn("bad@example.com", encoded_event)

    def test_agent_mediated_confirm_command_emits_sanitized_event(self):
        repo = self.init_repo()
        self.git(repo, "remote", "add", "origin", (self.tmp / "agent-confirm-remote.git").as_posix())
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Bad User", "bad@example.com"),
        )
        proc = self.run_core_confirm(
            repo,
            self.scan_input(sha),
            "本次不推",
            "确认 Bad User <bad@example.com> 是误提交",
        )
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", proc.stderr)
        body = proc.stderr.split("-----BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----", 1)[1]
        body = body.split("-----END AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----", 1)[0]
        event = json.loads(body)
        self.assertEqual("agent-mediated", event["confirmation_source"])
        self.assertEqual("本次不推", event["disposition"])
        self.assertFalse(event["commit_scope"]["tips_included"])
        self.assertNotIn("tips", event["commit_scope"])
        encoded = json.dumps(event, ensure_ascii=False)
        self.assertNotIn("Bad User", encoded)
        self.assertNotIn("bad@example.com", encoded)
        self.assertTrue(event["reason_sanitized"])

        self.write_config_mode(repo, entries=[("Laptop User", "laptop@example.com")])
        configured = self.run_core_confirm(repo, self.scan_input(sha), "本次不推", "确认误操作")
        self.assertEqual(0, configured.returncode, configured.stdout + configured.stderr)
        self.assertIn("目标配置：docs/GIT_GOVERNANCE.md / 变更日志", configured.stderr)

        invalid = self.run_core_confirm(repo, self.scan_input(sha), "bad disposition", "确认")
        self.assertEqual(64, invalid.returncode)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", invalid.stderr)

        clean_repo = self.init_repo("repo-clean-confirm")
        self.git(clean_repo, "remote", "add", "origin", (self.tmp / "agent-clean-remote.git").as_posix())
        clean_sha = self.commit_file(clean_repo, "clean.txt", "clean\n", "clean")
        clean = self.run_core_confirm(clean_repo, self.scan_input(clean_sha), "本次不推", "确认")
        self.assertEqual(2, clean.returncode)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", clean.stderr)

    def test_production_core_has_no_env_answer_bypass(self):
        source = CORE.read_text(encoding="utf-8")
        self.assertNotIn("AUTHOR_DRIFT_GUARD_ANSWER", source)


class EndToEndScanTests(GuardTestCase):
    def test_first_push_notice_and_second_scan_scope_and_baseline(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        push = self.git(repo, "push", "-u", "origin", "main", check=False)
        self.assertEqual(0, push.returncode, push.stderr)
        self.assertIn("迁移提示", push.stderr)
        self.assertIn("无可用 last-push baseline", push.stderr)

        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(second, first), url="")
        self.assertEqual(2, proc.returncode, proc.stdout + proc.stderr)
        payload = self.scan_json(proc)
        self.assertEqual(1, payload["commit_count"])
        self.assertTrue(payload["baseline_available"])
        self.assertEqual(1, payload["finding_counts"]["outside_roster"])
        self.assertEqual(1, payload["finding_counts"]["baseline_mismatch"])

    def test_roster_internal_author_still_hits_baseline(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        push = self.git(repo, "push", "-u", "origin", "main")
        self.assertEqual(0, push.returncode)
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(second, first))
        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])
        self.assertEqual(1, payload["finding_counts"]["baseline_mismatch"])

    def test_committer_drift_is_not_reported(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            committer=("Other Committer", "committer@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(second, first))
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode)
        self.assertEqual("clean", payload["status"])
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])

    def test_force_push_rewritten_tip_scans_replacement_commit(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        write(repo / "f.txt", "rewritten\n")
        self.git(repo, "add", "f.txt")
        self.git(
            repo,
            "commit",
            "--amend",
            "--no-edit",
            "--author=Other User <other@example.com>",
        )
        rewritten = self.git(repo, "rev-parse", "HEAD").stdout.strip()

        proc = self.run_core_scan(repo, self.scan_input(rewritten, first))
        payload = self.scan_json(proc)

        self.assertEqual(2, proc.returncode)
        self.assertEqual(1, payload["commit_count"])
        self.assertEqual(
            [
                {
                    "author": "Other User <other@example.com>",
                    "commits": 1,
                    "outside_roster": True,
                    "baseline_mismatch": True,
                }
            ],
            payload["authors"],
        )

    def test_remote_tracking_view_excludes_commits_already_on_other_origin_ref(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        side = self.commit_file(
            repo,
            "side.txt",
            "side\n",
            "side",
            author=("Other User", "other@example.com"),
        )
        self.git(repo, "push", "--no-verify", "origin", "HEAD:refs/heads/side")

        proc = self.run_core_scan(repo, self.scan_input(side, first))
        payload = self.scan_json(proc)

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual("clean", payload["status"])
        self.assertEqual(0, payload["commit_count"])

    def test_outside_roster_author_still_requires_confirmation_without_baseline(self):
        repo = self.init_repo()
        self.git(repo, "remote", "add", "origin", (self.tmp / "never-pushed.git").as_posix())
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Other User", "other@example.com"),
        )

        proc = self.run_core_scan(repo, self.scan_input(sha))
        payload = self.scan_json(proc)

        self.assertEqual(2, proc.returncode)
        self.assertFalse(payload["baseline_available"])
        self.assertEqual(1, payload["finding_counts"]["outside_roster"])

    def test_no_tty_push_blocks_without_confirmation_event(self):
        repo, _ = self.repo_with_remote()
        self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Other User", "other@example.com"),
        )
        push = self.git(repo, "push", "origin", "main", check=False, detached=True)
        self.assertNotEqual(0, push.returncode)
        self.assertIn("无 tty", push.stderr)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", push.stderr)

    def test_deletion_only_bypasses_even_broken_config(self):
        repo = self.init_repo()
        write(repo / "author-drift-guard.json", "{bad json\n")
        proc = self.run_core_scan(
            repo,
            "refs/heads/main %s refs/heads/main %s\n" % ("0" * 40, "a" * 40),
        )
        self.assertEqual(0, proc.returncode)
        self.assertEqual("clean", json.loads(proc.stdout)["status"])

        empty = self.run_core_scan(repo, "")
        self.assertEqual(0, empty.returncode)
        self.assertEqual("clean", json.loads(empty.stdout)["status"])

    def test_push_by_url_degrades_to_confirmation_even_when_author_legal(self):
        repo = self.init_repo()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        proc = self.run_core_scan(repo, self.scan_input(sha), remote=(self.tmp / "remote.git").as_posix(), url=(self.tmp / "remote.git").as_posix())
        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertTrue(payload["degraded_url_push"])
        self.assertEqual("confirmation-required", payload["status"])
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])

    def test_clean_pass_and_structural_error_emit_no_confirmation_event(self):
        repo = self.init_repo()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "remote", "add", "origin", (self.tmp / "clean-remote.git").as_posix())
        clean = self.run_core_check(repo, self.scan_input(sha))
        self.assertEqual(0, clean.returncode, clean.stdout + clean.stderr)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", clean.stderr)

        write(repo / "author-drift-guard.json", "{bad json\n")
        structural = self.run_core_check(repo, self.scan_input(sha))
        self.assertEqual(1, structural.returncode)
        self.assertIn("结构硬错误", structural.stderr)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", structural.stderr)

    def test_require_unify_hard_blocks_without_event(self):
        repo = self.init_repo()
        self.write_config_mode(repo, policy="require_unify", entries=[("Laptop User", "laptop@example.com")])
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Other User", "other@example.com"),
        )
        proc = self.run_core_check(repo, self.scan_input(sha))
        self.assertEqual(1, proc.returncode)
        self.assertIn("require_unify", proc.stderr)
        self.assertNotIn("BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT", proc.stderr)

    def test_allow_any_still_enforces_baseline_and_structure(self):
        repo, _ = self.repo_with_remote()
        self.write_config_mode(repo, policy="allow_any", entries=[("Laptop User", "laptop@example.com")])
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        push = self.git(repo, "push", "-u", "origin", "main", check=False)
        self.assertEqual(0, push.returncode, push.stderr)
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Other User", "other@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(second, first))
        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])
        self.assertEqual(1, payload["finding_counts"]["baseline_mismatch"])

        write(
            repo / "AGENTS.md",
            "CONSTRAINTS:BEGIN\n联系 someone <someone@example.com>\nCONSTRAINTS:END\n",
        )
        proc2 = self.run_core_scan(repo, self.scan_input(second, first))
        self.assertEqual(1, proc2.returncode)
        self.assertIn("结构硬错误", proc2.stderr)

    def test_repo_local_missing_and_transition_state(self):
        repo = self.init_repo(configure=False)
        self.write_config_mode(repo, entries=[("Laptop User", "laptop@example.com")])
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Laptop User", "laptop@example.com"),
            committer=("Laptop User", "laptop@example.com"),
        )
        missing = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, missing.returncode)
        self.assertIn("缺少本地配置", missing.stderr)

        self.write_config_mode(repo, entries=[("Laptop User", "laptop@example.com")], transition=True)
        transitioned = self.run_core_scan(repo, self.scan_input(sha))
        payload = self.scan_json(transitioned)
        self.assertIn("transition_state=true", "\n".join(payload["notices"]))

    def test_worktree_snapshot_is_authoritative(self):
        repo = self.init_repo()
        self.write_config_mode(repo, entries=[("Laptop User", "laptop@example.com")])
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Other User", "other@example.com"),
        )
        before = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, self.scan_json(before)["finding_counts"]["outside_roster"])

        # Uncommitted worktree roster change must affect this evaluation (D15).
        self.write_config_mode(
            repo,
            entries=[("Laptop User", "laptop@example.com"), ("Other User", "other@example.com")],
        )
        after = self.run_core_scan(repo, self.scan_input(sha))
        payload = self.scan_json(after)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])


class ExtendedEdgeTests(GuardTestCase):
    def test_stale_remote_sha_degrades_to_confirmation(self):
        repo, _ = self.repo_with_remote()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        proc = self.run_core_scan(repo, self.scan_input(sha, "b" * 40))
        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertTrue(payload["degraded_stale_view"])
        self.assertEqual("confirmation-required", payload["status"])

    def test_url_matching_configured_remote_avoids_degradation(self):
        repo, remote = self.repo_with_remote()
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        proc = self.run_core_scan(repo, self.scan_input(sha), remote=remote.as_posix(), url=remote.as_posix())
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode)
        self.assertFalse(payload["degraded_url_push"])
        self.assertEqual("origin", payload["remote"]["name"])

    def test_annotated_tag_scans_target_commit_and_blob_tip_is_empty(self):
        repo, _ = self.repo_with_remote()
        commit = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "tag", "-a", "v1", "-m", "v1")
        tag_sha = self.git(repo, "rev-parse", "v1").stdout.strip()
        proc = self.run_core_scan(repo, self.scan_input(tag_sha, local_ref="refs/tags/v1", remote_ref="refs/tags/v1"))
        payload = self.scan_json(proc)
        self.assertEqual(1, payload["commit_count"])

        write(repo / "blob.txt", "blob only\n")
        blob = self.git(repo, "hash-object", "-w", "blob.txt").stdout.strip()
        proc_blob = self.run_core_scan(repo, self.scan_input(blob, local_ref="refs/tags/blob", remote_ref="refs/tags/blob"))
        payload_blob = self.scan_json(proc_blob)
        self.assertEqual(0, proc_blob.returncode)
        self.assertEqual(0, payload_blob["commit_count"])

    def test_missing_tip_object_fails_closed(self):
        repo = self.init_repo()
        proc = self.run_core_scan(repo, self.scan_input("c" * 40))
        self.assertEqual(1, proc.returncode)
        self.assertIn("缺失或损坏", proc.stderr)

    def test_legacy_email_only_roster_matches_any_name(self):
        repo, _ = self.repo_with_remote()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：other@example.com\n",
        )
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Any Name", "other@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(sha))
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])

    def test_invalid_legacy_roster_line_is_structural_error(self):
        repo, _ = self.repo_with_remote()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：not-an-email\n",
        )
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        proc = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, proc.returncode)
        self.assertIn("非法 roster 行", proc.stderr)

    def test_override_policy_wins_and_multiple_policy_is_error(self):
        repo = self.init_repo()
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n> 约定：push 前必须统一作者\n",
        )
        write(
            repo / "AGENTS.override.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n> 约定：每次单独询问\n",
        )
        cfg = adg.load_config_file(repo)
        adg.load_roster_and_validate(repo, cfg)
        self.assertEqual("ask_each_time", cfg.policy)

        write(
            repo / "AGENTS.override.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n> 约定：每次单独询问\n> 约定：push 前必须统一作者\n",
        )
        cfg = adg.load_config_file(repo)
        with self.assertRaises(adg.StructuralError):
            adg.load_roster_and_validate(repo, cfg)

    def test_config_undeclared_and_multiauthority_roster_lines_are_structural(self):
        repo, _ = self.repo_with_remote()
        data = self.valid_config()
        del data["roster"]
        write(repo / "author-drift-guard.json", json.dumps(data, ensure_ascii=False) + "\n")
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Other User <other@example.com>\n",
        )
        sha = self.commit_file(repo, "f.txt", "one\n", "one")
        proc = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, proc.returncode)
        self.assertIn("未声明 roster", proc.stderr)

        self.write_config_mode(repo)
        proc2 = self.run_core_scan(repo, self.scan_input(sha))
        self.assertEqual(1, proc2.returncode)
        self.assertIn("多权威", proc2.stderr)

    def test_equivalent_requires_decision_ref_and_paths_are_validated(self):
        repo = self.init_repo()
        data = self.valid_config()
        data["identity_mechanism"] = "equivalent"
        write(repo / "author-drift-guard.json", json.dumps(data) + "\n")
        write(repo / "governance" / "identity-roster.jsonl", self.valid_roster())
        with self.assertRaises(adg.StructuralError):
            adg.load_config_file(repo)

        data["decision_ref"] = "docs/GIT_GOVERNANCE.md#identity-mechanism"
        data["roster"]["path"] = "../outside.jsonl"
        write(repo / "author-drift-guard.json", json.dumps(data) + "\n")
        with self.assertRaises(adg.StructuralError):
            adg.load_config_file(repo)

    def test_multi_ref_scan_union_counts_distinct_commits(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.git(repo, "checkout", "-b", "feature")
        feature_sha = self.commit_file(
            repo,
            "feature.txt",
            "feature\n",
            "feature",
            author=("Other One", "one@example.com"),
        )
        self.git(repo, "checkout", "main")
        main_sha = self.commit_file(
            repo,
            "main.txt",
            "main\n",
            "main",
            author=("Other Two", "two@example.com"),
        )
        input_text = self.scan_input(feature_sha, local_ref="refs/heads/feature", remote_ref="refs/heads/feature")
        input_text += self.scan_input(main_sha, first)
        proc = self.run_core_scan(repo, input_text)
        payload = self.scan_json(proc)
        self.assertEqual(2, proc.returncode)
        self.assertEqual(2, payload["commit_count"])
        self.assertEqual(2, len(payload["authors"]))

    def test_agents_legacy_lines_config_format(self):
        repo, _ = self.repo_with_remote()
        data = self.valid_config()
        data["roster"] = {"format": "agents-md-legacy-lines", "path": "AGENTS.md"}
        write(repo / "author-drift-guard.json", json.dumps(data, ensure_ascii=False) + "\n")
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Other User <other@example.com>\n",
        )
        sha = self.commit_file(
            repo,
            "f.txt",
            "one\n",
            "one",
            author=("Other User", "other@example.com"),
        )
        proc = self.run_core_scan(repo, self.scan_input(sha))
        payload = self.scan_json(proc)
        self.assertEqual(0, proc.returncode)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
